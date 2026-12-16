"""LangGraph node functions for the MealMate conversation agent.

Each node receives the full ConversationState, may mutate a copy, and returns
the updated fields.  No node does price arithmetic — it delegates to
app.pricing.engine.
"""

from __future__ import annotations

import re
import time
from typing import Optional

from sqlalchemy.orm import Session

from app.agent.llm import ConversationContext, extract_intent
from app.agent.state import CartItemState, ConversationState, GroupMemberState
from app.db.models import DietType, Platform, SpiceLevel
from app.lang import reply_text
from app.pricing.engine import (
    GroupMemberOrder,
    SearchRequest,
    calculate_group_order,
    calculate_total,
    search_and_rank,
)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _rupees(paise: int) -> str:
    return f"₹{paise / 100:.0f}"


def _lang(state: ConversationState) -> str:
    lang = state.get("language") or "en-IN"
    return lang if lang in ("en-IN", "hi-IN", "mr-IN") else "en-IN"


def assert_no_fee_language(text: str, mode: str) -> None:
    """Enforce zero fee-amount leakage in Dabba NLG while preserving fee disclaimers."""
    if mode != "dabba":
        return
    forbidden_patterns = [
        r"₹\s*\d+[\.\d]*\s*(platform|delivery|packaging|convenience|surge|rain)\s*fee",
        r"\d+%\s*GST",
        r"GST\s*(extra|additional|\+)",
        r"taxes?\s*(extra|additional|\+)",
    ]
    for pat in forbidden_patterns:
        if re.search(pat, text, re.IGNORECASE):
            raise AssertionError(f"Fee amount leaked into Dabba NLG: {pat!r} in {text!r}")


def _platform_label(val: str) -> str:
    return "Swiggy (demo)"


def _breakdown_summary(bd: dict) -> str:
    dist_line = (
        f"  📍  Distance: {bd['distance_km']:.1f} km away\n"
        if bd.get("distance_km") is not None
        else ""
    )
    lines = [
        f"  🍽  {bd['dish']} × {bd['quantity']} — {_rupees(round(bd['items_total'] * 100))}",
        f"  🛵  Delivery: {_rupees(round(bd['delivery_fee'] * 100))}",
        f"  📦  Platform fee: {_rupees(round(bd['platform_fee'] * 100))}  "
        f"Packaging: {_rupees(round(bd['packaging_fee'] * 100))}",
        f"  🧾  Tax: {_rupees(round(bd['tax'] * 100))}",
    ]
    if bd["coupon_discount"] > 0:
        lines.append(f"  🎟  Coupon: −{_rupees(round(bd['coupon_discount'] * 100))}")
    lines.append(f"  💰  Total: {_rupees(round(bd['grand_total'] * 100))}")
    lines.append(f"{dist_line}  ⏱  ETA: {bd['delivery_time_minutes']} min  ⭐ {bd['rating']}")
    return "\n".join(lines)


# ── Node: extract intent ───────────────────────────────────────────────────────

def node_extract_intent(state: ConversationState, db: Session) -> dict:
    """Parse the latest user message into a structured IntentResult."""
    last_user = next(
        (m["content"] for m in reversed(state["messages"]) if m["role"] == "user"),
        "",
    )
    ctx = ConversationContext(
        session_id=state["session_id"],
        turn_history=state["messages"][:-1],
        current_dish=state.get("current_dish"),
        current_quantity=state.get("current_quantity"),
        current_address=state.get("current_address"),
        pending_confirmation=state.get("pending_confirmation", False),
    )
    intent = extract_intent(last_user, ctx)

    updates: dict = {"_intent": intent}   # stash for router

    # If user is in default en-IN and sends Devanagari Hindi/Marathi, switch reply language
    if (state.get("language") or "en-IN") == "en-IN" and intent.detected_language in ("hi-IN", "mr-IN"):
        updates["language"] = intent.detected_language

    # Merge slots into state
    if intent.is_cancellation:
        return updates

    if intent.dish_name:
        prev_dish = (state.get("current_dish") or "").strip().lower()
        new_dish = intent.dish_name.strip().lower()
        updates["current_dish"] = intent.dish_name
        # Any dish change invalidates confirmation (but LLM echoing same dish does not)
        if prev_dish and new_dish != prev_dish:
            updates["pending_confirmation"] = False
            updates["confirmation_read_back"] = False

    if intent.quantity is not None:
        prev_qty = state.get("current_quantity")
        updates["current_quantity"] = intent.quantity
        if prev_qty is not None and intent.quantity != prev_qty:
            updates["pending_confirmation"] = False
            updates["confirmation_read_back"] = False

    if intent.address:
        updates["current_address"] = intent.address

    if intent.prefer_veg is not None:
        updates["prefer_veg"] = intent.prefer_veg

    if intent.max_spice is not None:
        updates["max_spice"] = intent.max_spice.value

    if intent.budget_rupees is not None:
        updates["budget_paise"] = round(intent.budget_rupees * 100)

    if intent.allergy_mentioned:
        updates["_allergy"] = True

    if getattr(intent, "sort_by", None):
        updates["sort_by"] = intent.sort_by

    return updates


# ── Node: search ───────────────────────────────────────────────────────────────

def node_search(
    state: ConversationState,
    db: Session,
    user_coords: Optional[tuple[float, float]] = None,
) -> dict:
    """Run the price engine and return ranked results.

    user_coords: (lat, lng) from browser geolocation. Used for distance tie-breaking.
    Coordinates are never stored in state or DB.
    """
    lang = _lang(state)
    down = [Platform(p) for p in state.get("down_platforms", [])]
    available = [p for p in [Platform.swiggy] if p not in down]

    if not available:
        unavail_msg = {
            "hi-IN": "Swiggy डेमो अभी उपलब्ध नहीं है। कृपया कुछ देर बाद प्रयास करें या इसे रिस्टोर करें।",
            "mr-IN": "Swiggy डेमो सध्या उपलब्ध नाही. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा किंवा ते रिस्टोअर करा.",
            "en-IN": "Swiggy (demo) is currently unavailable — please restore it or try again shortly.",
        }[lang]
        return {"search_results": [], "response_text": unavail_msg}

    effective_address = state.get("current_address")
    address_update: dict = {}
    if not effective_address and user_coords is not None:
        # Store only a text label, never coordinates
        effective_address = "Current area (Pune)"
        address_update["current_address"] = effective_address

    spice_val = state.get("max_spice")
    # Fix 2: Option cards ALWAYS show unit price (quantity=1); cart applies user's quantity
    req = SearchRequest(
        dish_query=state["current_dish"] or "",
        quantity=1,
        address=effective_address,
        budget_paise=state.get("budget_paise"),
        prefer_veg=state.get("prefer_veg"),
        max_spice=SpiceLevel(spice_val) if spice_val else None,
        excluded_platforms=down,
    )

    try:
        within, over = search_and_rank(
            req, db, available_platforms=available, user_coords=user_coords
        )
    except ValueError as e:
        return {"response_text": str(e), "search_results": []}

    if within:
        results = [bp.to_rupees() for bp in within]
        for bp_obj, rd in zip(within, results):
            rd["listing_id"] = bp_obj.listing_id
        sort_by = state.get("sort_by", "cheapest")
        if sort_by == "fastest":
            results.sort(key=lambda r: (r["delivery_time_minutes"], r["grand_total"], -r["rating"]))
        elif sort_by == "rating":
            results.sort(key=lambda r: (-r["rating"], r["grand_total"], r["delivery_time_minutes"]))
        response = _format_results(results, state)
    elif over:
        results = [bp.to_rupees() for bp in over]
        for bp_obj, rd in zip(over, results):
            rd["listing_id"] = bp_obj.listing_id
        closest = results[0]
        budget_str = _rupees(state["budget_paise"])
        total_str = _rupees(round(closest["grand_total"] * 100))
        dist_note_en = (
            f" ({closest['distance_km']:.1f} km away)"
            if closest.get("distance_km") is not None
            else ""
        )
        dist_note_hi = (
            f" ({closest['distance_km']:.1f} किमी दूर)"
            if closest.get("distance_km") is not None
            else ""
        )
        response = {
            "hi-IN": (
                f"{budget_str} के बजट में कोई विकल्प नहीं मिला। "
                f"सबसे पास का विकल्प {closest['restaurant']}{dist_note_hi} से "
                f"Swiggy डेमो पर {total_str} का है। क्या इसे कार्ट में जोड़ें?"
            ),
            "mr-IN": (
                f"{budget_str} च्या आत कोणताही पर्याय मिळाला नाही. "
                f"सर्वात जवळचा पर्याय {closest['restaurant']}{dist_note_hi} कडून "
                f"Swiggy डेमोवर {total_str} चा आहे. हा कार्टमध्ये जोडू का?"
            ),
            "en-IN": (
                f"Nothing within your budget of {budget_str}. "
                f"The closest option is {closest['restaurant']}{dist_note_en} on "
                f"{_platform_label(closest['platform'])} at {total_str}. "
                "Would you like to add it anyway?"
            ),
        }[lang]
    else:
        results = []
        dish = state["current_dish"]
        response = reply_text(lang, "not_found", query=dish)

    return {"search_results": results, "response_text": response, **address_update}


def _selection_hint(lang: str, count: int) -> str:
    if count <= 1:
        return reply_text(lang, "select_one")
    if count == 2:
        return reply_text(lang, "select_two")
    return reply_text(lang, "select_three")


def _format_results(results: list[dict], state: ConversationState) -> str:
    from app.agent.llm import verbalize_search_reply

    lang = _lang(state)
    down = state.get("down_platforms", [])
    partial_note = ""
    if down:
        down_names = " and ".join(_platform_label(p) for p in down)
        partial_note = (
            f" Note: {down_names} is currently unavailable, so I can't confirm an overall cheapest option."
        )

    top = results[0]
    total = round(top["grand_total"])
    eta = top["delivery_time_minutes"]
    rest = top["restaurant"]
    dish = top["dish"]
    more_count = len(results) - 1

    if lang == "hi-IN":
        more_hi = f" या स्क्रीन पर बाकी {more_count} विकल्प देखें।" if more_count > 0 else "।"
        fallback = (
            f"{rest} से {dish} (Swiggy डेमो) डिलीवरी और सभी शुल्कों सहित कुल ₹{total} में मिलेगा, "
            f"अनुमानित समय करीब {eta} मिनट है। बताइए क्या मैं इसे जोड़ दूँ{more_hi}"
        )
    elif lang == "mr-IN":
        more_mr = f" किंवा स्क्रीनवरचे इतर {more_count} पर्याय पहा." if more_count > 0 else "."
        fallback = (
            f"{rest} कडून {dish} (Swiggy डेमो) डिलिव्हरी आणि सर्व शुल्कांसह एकूण ₹{total} ला आहे, "
            f"सुमारे {eta} मिनिटांत येईल. मी हा जोडू का{more_mr}"
        )
    else:
        more_en = (
            f" or pick from the other {more_count} option{'s' if more_count > 1 else ''} on your screen."
            if more_count > 0
            else "."
        )
        tradeoff = ""
        if len(results) >= 2:
            fastest = min(results, key=lambda r: r["delivery_time_minutes"])
            best_rated = max(results, key=lambda r: r["rating"])
            if fastest is not top and (eta - fastest["delivery_time_minutes"]) >= 5:
                diff = round(fastest["grand_total"] - top["grand_total"])
                if diff > 0:
                    tradeoff = (
                        f" {fastest['restaurant']} is ₹{diff} more if you want it "
                        f"{eta - fastest['delivery_time_minutes']} minutes faster."
                    )
            elif best_rated is not top and (best_rated["rating"] - top["rating"]) >= 0.3:
                diff = round(best_rated["grand_total"] - top["grand_total"])
                tradeoff = (
                    f" {best_rated['restaurant']} is rated {best_rated['rating']} stars "
                    f"for ₹{max(0, diff)} more."
                )
        fallback = (
            f"{rest} via {_platform_label(top['platform'])} has {dish} for ₹{total} total "
            f"including delivery and all fees, with an estimated delivery time of {eta} minutes. "
            f"Tell me if you want to add it{more_en}{tradeoff}{partial_note}"
        )

    return verbalize_search_reply(state["current_dish"], results, lang, fallback)


# ── Node: add to cart ──────────────────────────────────────────────────────────

def node_add_to_cart(
    state: ConversationState,
    db: Session,
    result_index: int = 0,
    person_name: Optional[str] = None,
) -> dict:
    """Add a search result to the cart."""
    lang = _lang(state)
    results = state.get("search_results", [])
    if not results or result_index >= len(results):
        return {
            "response_text": {
                "hi-IN": "समझ नहीं आया कौन सा विकल्प चुनना है। पहला, दूसरा या तीसरा बोलें।",
                "mr-IN": "कोणता पर्याय निवडायचा ते समजले नाही. पहिला, दुसरा किंवा तिसरा म्हणा.",
                "en-IN": "I didn't catch which option you meant. Say first, second or third.",
            }[lang]
        }

    chosen = results[result_index]
    listing_id = chosen.get("listing_id")

    from app.db.models import PlatformListing
    listing = db.get(PlatformListing, listing_id)
    if not listing or not listing.is_available:
        return {
            "response_text": {
                "hi-IN": "यह विकल्प अभी उपलब्ध नहीं है। कृपया दोबारा खोजें।",
                "mr-IN": "हा पर्याय सध्या उपलब्ध नाही. कृपया पुन्हा शोधा.",
                "en-IN": "That option is no longer available. Let me search again.",
            }[lang]
        }

    prev_cart = list(state.get("cart", []))
    add_qty = max(1, state.get("current_quantity", 1))

    # Fix 6: One restaurant per cart — ask before replacing instead of silently wiping
    if prev_cart and prev_cart[0]["restaurant_name"] != listing.dish.restaurant.name:
        summary = ", ".join(f"{c['quantity']} {c['dish_name']} ({c['restaurant_name']})" for c in prev_cart)
        return {
            "pending_question": {
                "type": "replace_cart",
                "listing_id": listing_id,
                "quantity": add_qty,
                "person_name": person_name,
                "new_item": listing.dish.name,
                "new_restaurant": listing.dish.restaurant.name,
            },
            "response_text": reply_text(
                lang,
                "replace_cart",
                summary=summary,
                new_item=listing.dish.name,
                new_restaurant=listing.dish.restaurant.name,
            ),
        }

    existing_idx = next(
        (
            i
            for i, c in enumerate(prev_cart)
            if c["listing_id"] == listing_id and c.get("person_name") == person_name
        ),
        None,
    )

    if existing_idx is not None:
        old_qty = prev_cart[existing_idx]["quantity"]
        new_qty = min(10, old_qty + add_qty)
        cap_note = (
            " (capped at 10 per item)"
            if old_qty + add_qty > 10
            else ""
        )
        bp = calculate_total(listing, new_qty)
        merged_item: CartItemState = {
            **prev_cart[existing_idx],
            "quantity": bp.quantity,
            "grand_total_paise": bp.grand_total_paise,
            "breakdown": bp.to_rupees(),
        }
        new_cart = prev_cart[:existing_idx] + [merged_item] + prev_cart[existing_idx + 1:]
    else:
        capped_qty = min(10, add_qty)
        cap_note = " (capped at 10 per item)" if add_qty > 10 else ""
        bp = calculate_total(listing, capped_qty)
        item: CartItemState = {
            "listing_id": listing_id,
            "platform": bp.platform.value,
            "dish_name": bp.dish_name,
            "restaurant_name": bp.restaurant_name,
            "quantity": bp.quantity,
            "grand_total_paise": bp.grand_total_paise,
            "breakdown": bp.to_rupees(),
            "person_name": person_name,
        }
        new_cart = prev_cart + [item]

    new_history = (list(state.get("cart_history", [])) + [prev_cart])[-10:]
    try:
        from datetime import datetime, timedelta, timezone
        from app.db.food_intelligence import ist_meal_slot
        from app.db.recommender_repo import recommender_repo

        recommender_repo.log_event(
            session_id=state["session_id"],
            event_type="add_to_cart",
            listing_id=bp.listing_id,
            dish_name=bp.dish_name,
            diet_type=bp.diet_type.value,
            price_paise=bp.grand_total_paise,
            meal_slot=ist_meal_slot(datetime.now(timezone(timedelta(hours=5, minutes=30))).hour),
        )
    except Exception:
        pass
    cart_total_paise = sum(c["grand_total_paise"] for c in new_cart)
    total_str = _rupees(bp.grand_total_paise)

    budget_paise = state.get("budget_paise")
    guardrail_note = ""
    if budget_paise and cart_total_paise > budget_paise:
        over_str = _rupees(cart_total_paise - budget_paise)
        budget_str = _rupees(budget_paise)
        guardrail_note = (
            f"\n⚠️ Budget guardrail: your cart ({_rupees(cart_total_paise)}) is {over_str} "
            f"over your {budget_str} budget. Say \"undo\" or \"remove {bp.dish_name}\" to adjust."
        )

    response = {
        "hi-IN": (
            f"{bp.quantity} {bp.dish_name}, {bp.restaurant_name} से कार्ट में अपडेट कर दिया है{cap_note}। "
            f"कुल {total_str}। ऑर्डर पक्का करने के लिए confirm order बोलें।{guardrail_note}"
        ),
        "mr-IN": (
            f"{bp.quantity} {bp.dish_name}, {bp.restaurant_name} मधून कार्टमध्ये अपडेट केले आहे{cap_note}. "
            f"एकूण {total_str}. ऑर्डर तपासण्यासाठी confirm order म्हणा.{guardrail_note}"
        ),
        "en-IN": (
            f"Added {bp.quantity} × {bp.dish_name} from {bp.restaurant_name} "
            f"({_platform_label(bp.platform.value)}) — {total_str}{cap_note}.{guardrail_note}\n"
            'Say "confirm order" to review and place, or keep adding items.'
        ),
    }[lang]

    return {
        "cart": new_cart,
        "cart_history": new_history,
        "search_results": [],
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "response_text": response,
    }


# ── Node: read back cart ───────────────────────────────────────────────────────

def node_readback_cart(state: ConversationState, db: Session) -> dict:
    """Read back the full cart and ask for a yes/no confirmation."""
    lang = _lang(state)
    cart = state.get("cart", [])
    if not cart:
        return {
            "response_text": {
                "hi-IN": "आपका कार्ट खाली है। आप क्या ऑर्डर करना चाहेंगे?",
                "mr-IN": "तुमचा कार्ट रिकामा आहे. तुम्हाला काय ऑर्डर करायचे आहे?",
                "en-IN": "Your cart is empty. What would you like to order?",
            }[lang]
        }

    platforms_in_cart = {item["platform"] for item in cart}
    grand_total = sum(item["grand_total_paise"] for item in cart)
    address = state.get("current_address", "(no address set)")

    if lang == "hi-IN":
        item_desc = ", ".join(
            f"{i['quantity']} {i['dish_name']} ({i['restaurant_name']})" for i in cart
        )
        msg = (
            f"आपका ऑर्डर: {item_desc}। कुल राशि {_rupees(grand_total)}। "
            f"डिलीवरी पता: {address}। "
            "कन्फर्म करने के लिए हाँ या हो बोलें, या रद्द करने के लिए नहीं बोलें।"
        )
    elif lang == "mr-IN":
        item_desc = ", ".join(
            f"{i['quantity']} {i['dish_name']} ({i['restaurant_name']})" for i in cart
        )
        msg = (
            f"तुमची ऑर्डर: {item_desc}. एकूण रक्कम {_rupees(grand_total)}. "
            f"पत्ता: {address}. "
            "कन्फर्म करण्यासाठी होय किंवा हो म्हणा, किंवा रद्द करण्यासाठी नाही म्हणा."
        )
    else:
        lines = ["Here's your order:\n"]
        for item in cart:
            prefix = f"  👤 {item['person_name']}: " if item.get("person_name") else "  "
            lines.append(
                f"{prefix}{item['quantity']} × {item['dish_name']} "
                f"from {item['restaurant_name']} "
                f"({_platform_label(item['platform'])}) "
                f"— {_rupees(item['grand_total_paise'])}"
            )
        lines.append(f"\n💰 Grand total: {_rupees(grand_total)}")
        lines.append(f"📍 Deliver to: {address}")
        if len(platforms_in_cart) > 1:
            lines.append(
                "\n⚠️  Your cart has items from multiple platforms. "
                "Please keep items to one platform per order."
            )
        lines.append('\nSay "yes" or "haan, order karo" to confirm, or "cancel" to stop.')
        msg = "\n".join(lines)

    return {
        "pending_confirmation": True,
        "confirmation_read_back": True,
        "response_text": msg,
    }


# ── Node: confirm order ────────────────────────────────────────────────────────

def node_confirm_order(state: ConversationState, db: Session) -> dict:
    """Persist a DemoOrder and clear the cart."""
    lang = _lang(state)
    if not state.get("pending_confirmation") or not state.get("confirmation_read_back"):
        return {
            "response_text": {
                "hi-IN": 'पहले पूरा ऑर्डर पढ़ना ज़रूरी है। समीक्षा के लिए "confirm order" बोलें।',
                "mr-IN": 'आधी संपूर्ण ऑर्डर तपासणे आवश्यक आहे. तपासण्यासाठी "confirm order" म्हणा.',
                "en-IN": 'I need to read back your order first. Say "confirm order" to review it.',
            }[lang]
        }

    cart = state.get("cart", [])
    if not cart:
        return {
            "response_text": {
                "hi-IN": "आपका कार्ट खाली है।",
                "mr-IN": "तुमचा कार्ट रिकामा आहे.",
                "en-IN": "Your cart is empty. Nothing to confirm.",
            }[lang]
        }

    if not state.get("current_address"):
        return {
            "response_text": {
                "hi-IN": "कन्फर्म करने से पहले कृपया डिलीवरी का पता बताएं।",
                "mr-IN": "कन्फर्म करण्यापूर्वी कृपया डिलिव्हरीचा पत्ता सांगा.",
                "en-IN": "I still need a delivery address before I can confirm.",
            }[lang]
        }

    platforms_in_cart = {item["platform"] for item in cart}
    if len(platforms_in_cart) > 1:
        return {
            "response_text": (
                "Your cart has items from multiple platforms. "
                "Please keep it to one platform per order."
            )
        }

    platform = Platform(list(platforms_in_cart)[0])

    # Tally
    items_total = sum(item["breakdown"]["items_total"] * 100 for item in cart)
    delivery_fee = cart[0]["breakdown"]["delivery_fee"] * 100
    platform_fee = cart[0]["breakdown"]["platform_fee"] * 100
    packaging_fee = cart[0]["breakdown"]["packaging_fee"] * 100
    tax = sum(item["breakdown"]["tax"] * 100 for item in cart)
    discount = max(item["breakdown"]["coupon_discount"] * 100 for item in cart)
    grand_total = sum(item["grand_total_paise"] for item in cart)

    from app.db.models import DemoOrder, OrderStatus
    order = DemoOrder(
        session_id=state["session_id"],
        platform=platform,
        delivery_address=state["current_address"],
        items_total_paise=round(items_total),
        delivery_fee_paise=round(delivery_fee),
        platform_fee_paise=round(platform_fee),
        packaging_fee_paise=round(packaging_fee),
        tax_paise=round(tax),
        discount_paise=round(discount),
        grand_total_paise=grand_total,
        status=OrderStatus.confirmed,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    try:
        from datetime import datetime, timedelta, timezone
        from app.db.food_intelligence import ist_meal_slot
        from app.db.recommender_repo import recommender_repo

        _ist_slot = ist_meal_slot(datetime.now(timezone(timedelta(hours=5, minutes=30))).hour)
        for citem in cart:
            recommender_repo.log_event(
                session_id=state["session_id"],
                event_type="order_confirmed",
                listing_id=int(citem["listing_id"]),
                dish_name=str(citem["dish_name"]),
                price_paise=int(citem["grand_total_paise"]),
                meal_slot=_ist_slot,
            )
    except Exception:
        pass

    total_str = _rupees(grand_total)
    resp = {
        "hi-IN": (
            f"डेमो ऑर्डर नंबर {order.id} कन्फर्म हो गया है। कोई असली ऑर्डर या पेमेंट नहीं हुआ है। "
            f"कुल राशि {total_str}, पता {state['current_address']}। धन्यवाद।"
        ),
        "mr-IN": (
            f"डेमो ऑर्डर क्रमांक {order.id} कन्फर्म झाली आहे. कोणतीही खरी ऑर्डर किंवा पेमेंट झालेले नाही. "
            f"एकूण {total_str}, पत्ता {state['current_address']}. धन्यवाद."
        ),
        "en-IN": (
            f"✅ Order #{order.id} confirmed (demo — no real order placed)!\n"
            f"Platform: {_platform_label(platform.value)}\n"
            f"Total: {total_str}\n"
            f"Delivering to: {state['current_address']}\n\n"
            "Thank you for using MealMate AI! 🎉"
        ),
    }[lang]

    return {
        "cart": [],
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "order_placed": True,
        "order_id": order.id,
        "last_order_at": time.time(),
        "response_text": resp,
    }


# ── Node: undo / remove / quantity correction / order status ──────────────────

def node_undo(state: ConversationState, db: Session) -> dict:
    """Restore the previous cart snapshot from cart_history."""
    history = list(state.get("cart_history", []))
    if not history:
        return {"response_text": "Nothing to undo in your cart yet."}
    prev_cart = history.pop()
    return {
        "cart": prev_cart,
        "cart_history": history,
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "response_text": f"Undone! Your cart now has {len(prev_cart)} item(s).",
    }


def node_remove_from_cart(state: ConversationState, db: Session, dish_query: str) -> dict:
    """Remove a matching item from the cart by dish name."""
    cart = list(state.get("cart", []))
    if not cart:
        return {"response_text": "Your cart is already empty."}
    q = dish_query.lower().strip()
    idx = next((i for i, c in enumerate(cart) if q in c["dish_name"].lower()), None)
    if idx is None:
        return {"response_text": f'I couldn\'t find "{dish_query}" in your cart.'}
    removed = cart[idx]
    new_cart = cart[:idx] + cart[idx + 1:]
    new_history = (list(state.get("cart_history", [])) + [cart])[-10:]
    return {
        "cart": new_cart,
        "cart_history": new_history,
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "response_text": f"Removed {removed['dish_name']} from your cart.",
    }


def node_update_cart_quantity(
    state: ConversationState,
    db: Session,
    new_qty: int,
    item_index: int = -1,
) -> dict:
    """Update the quantity of a cart item (capped at 10) and recalculate totals."""
    cart = list(state.get("cart", []))
    if not cart:
        return {"response_text": "Your cart is empty."}
    from app.db.models import PlatformListing
    idx = item_index if 0 <= item_index < len(cart) else len(cart) - 1
    target = cart[idx]
    listing = db.get(PlatformListing, target["listing_id"])
    if not listing:
        return {"response_text": "Could not update that item right now."}

    capped = max(1, min(10, new_qty))
    cap_note = " (maximum 10 per item)" if new_qty > 10 else ""
    bp = calculate_total(listing, capped)
    updated_item: CartItemState = {
        **target,
        "quantity": bp.quantity,
        "grand_total_paise": bp.grand_total_paise,
        "breakdown": bp.to_rupees(),
    }
    new_cart = cart[:idx] + [updated_item] + cart[idx + 1:]
    new_history = (list(state.get("cart_history", [])) + [cart])[-10:]
    cart_total = sum(c["grand_total_paise"] for c in new_cart)
    budget_paise = state.get("budget_paise")
    guardrail = ""
    if budget_paise and cart_total > budget_paise:
        guardrail = (
            f"\n⚠️ Budget guardrail: cart total {_rupees(cart_total)} exceeds your "
            f"{_rupees(budget_paise)} budget."
        )
    return {
        "cart": new_cart,
        "cart_history": new_history,
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "response_text": (
            f"Updated {bp.dish_name} to {bp.quantity}× — {_rupees(bp.grand_total_paise)}"
            f"{cap_note}. Cart total: {_rupees(cart_total)}.{guardrail}"
        ),
    }


def node_add_more(
    state: ConversationState,
    db: Session,
    delta: int = 1,
    dish_query: Optional[str] = None,
) -> dict:
    """Increment quantity of matching or last cart item."""
    cart = list(state.get("cart", []))
    if not cart:
        return {"response_text": "Your cart is empty. What would you like to order?"}
    idx = len(cart) - 1
    if dish_query:
        q = dish_query.lower().strip()
        found = next((i for i, c in enumerate(cart) if q in c["dish_name"].lower()), None)
        if found is None:
            names = ", ".join(c["dish_name"] for c in cart)
            return {"response_text": f"Which item? In your cart: {names}"}
        idx = found
    new_qty = cart[idx]["quantity"] + delta
    return node_update_cart_quantity(state, db, new_qty, item_index=idx)


def node_remove_one(state: ConversationState, db: Session, dish_query: str) -> dict:
    """Decrease quantity of matching cart item by 1, or remove if at 1."""
    cart = list(state.get("cart", []))
    if not cart:
        return {"response_text": "Your cart is empty."}
    q = dish_query.lower().strip()
    idx = (
        next((i for i, c in enumerate(cart) if q in c["dish_name"].lower()), None)
        if q
        else len(cart) - 1
    )
    if idx is None:
        return {"response_text": f'I couldn\'t find "{dish_query}" in your cart.'}
    if cart[idx]["quantity"] <= 1:
        return node_remove_from_cart(state, db, cart[idx]["dish_name"])
    return node_update_cart_quantity(state, db, cart[idx]["quantity"] - 1, item_index=idx)


def node_order_status(state: ConversationState, db: Session) -> dict:
    """Simulated order status tracker based on elapsed time since confirmation."""
    last_at = state.get("last_order_at")
    if not last_at:
        return {"response_text": "You haven't placed a demo order in this session yet."}
    elapsed = time.time() - last_at
    if elapsed < 20:
        status_text = "Preparing your food at the restaurant (simulated)."
    elif elapsed < 45:
        status_text = "Out for delivery — rider is on the way (simulated)."
    else:
        status_text = "Arrived at your delivery address! Enjoy your meal (simulated)."
    return {"response_text": f"Demo Order Status: {status_text}"}


# ── Node: cancel ───────────────────────────────────────────────────────────────

def node_cancel(state: ConversationState, db: Session) -> dict:
    lang = _lang(state)
    return {
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "order_placed": False,
        "response_text": {
            "hi-IN": "ऑर्डर रद्द कर दिया गया है। आपका कार्ट सुरक्षित है। फिर से शुरू करने के लिए डिश का नाम बताएं।",
            "mr-IN": "ऑर्डर रद्द केली आहे. तुमचा कार्ट सुरक्षित आहे. पुन्हा सुरू करण्यासाठी डिशचे नाव सांगा.",
            "en-IN": (
                'Order cancelled. Your cart is saved — say a dish name to start again, '
                'or "clear cart" to start fresh.'
            ),
        }[lang],
    }


# ── Node: ask for missing info ─────────────────────────────────────────────────

def node_ask_missing(state: ConversationState, db: Session, missing: str) -> dict:
    lang = _lang(state)
    prompts = {
        "en-IN": {
            "dish": "What would you like to order?",
            "address": "What's your delivery address?",
            "quantity": f"How many {state.get('current_dish', 'items')} would you like? (I'll assume 1 if you don't say.)",
            "confirmation": 'Please say "yes" or "haan, order karo" to confirm, or "cancel" to stop.',
        },
        "hi-IN": {
            "dish": "आप क्या ऑर्डर करना चाहेंगे?",
            "address": "डिलीवरी का पता क्या है? जैसे हॉस्टल, घर या ऑफिस।",
            "quantity": f"आपको कितनी प्लेट {state.get('current_dish', 'डिश')} चाहिए?",
            "confirmation": "कन्फर्म करने के लिए हाँ या हो बोलें, या रद्द करने के लिए नहीं बोलें।",
        },
        "mr-IN": {
            "dish": "तुम्हाला काय ऑर्डर करायचे आहे?",
            "address": "डिलिव्हरीचा पत्ता काय आहे? जसे होस्टेल, घर किंवा ऑफिस.",
            "quantity": f"तुम्हाला {state.get('current_dish', 'डिश')} किती हवी आहे?",
            "confirmation": "कन्फर्म करण्यासाठी होय किंवा हो म्हणा, किंवा रद्द करण्यासाठी नाही म्हणा.",
        },
    }[lang]
    fallback = {
        "hi-IN": "कृपया फिर से बताएं।",
        "mr-IN": "कृपया पुन्हा सांगा.",
        "en-IN": "Could you say that again?",
    }[lang]
    return {"response_text": prompts.get(missing, fallback)}


# ── Node: allergy disclaimer ───────────────────────────────────────────────────

def node_allergy_disclaimer(state: ConversationState, db: Session) -> dict:
    lang = _lang(state)
    return {
        "response_text": {
            "hi-IN": "कृपया एलर्जी के बारे में सीधे रेस्टोरेंट से जांच लें। मैं किसी भी डिश की सुरक्षा की गारंटी नहीं दे सकता। क्या खोज जारी रखें?",
            "mr-IN": "कृपया अ‍ॅलर्जीबाबत थेट रेस्टॉरंटशी खात्री करा. मी कोणत्याही डिशच्या सुरक्षिततेची हमी देऊ शकत नाही. शोध पुढे सुरू ठेवू का?",
            "en-IN": (
                "⚠️  Please check with the restaurant directly about allergens — "
                "I can't guarantee any dish is safe for your allergy. "
                "Shall I continue searching?"
            ),
        }[lang]
    }


# ── Node: unclear / ask to repeat ─────────────────────────────────────────────

def node_unclear(state: ConversationState, db: Session) -> dict:
    lang = _lang(state)
    count = state.get("unclear_count", 0) + 1
    last_msg = next(
        (m["content"] for m in reversed(state.get("messages", [])) if m.get("role") == "user"),
        "",
    ).strip()
    heard_snippet = f'"{last_msg[:60]}"' if last_msg else ""

    if count >= 3:
        return {
            "unclear_count": 0,
            "pending_question": None,
            "response_text": {
                "hi-IN": "ठीक है, चलिए इस स्टेप को रीसेट करते हैं (आपका कार्ट सुरक्षित है)। अब बताइए आप क्या करना चाहेंगे?",
                "mr-IN": "ठीक आहे, हा टप्पा रीसेट करूया (तुमचे कार्ट सुरक्षित आहे). आता तुम्हाला काय करायचे आहे ते सांगा.",
                "en-IN": "Let's reset this step — your cart is saved. What would you like to do next?",
            }[lang],
        }
    if count == 2:
        return {
            "unclear_count": count,
            "response_text": {
                "hi-IN": "समझने में दिक्कत हो रही है। आप नीचे टाइप कर सकते हैं या दिए गए बटन/विकल्प चुन सकते हैं।",
                "mr-IN": "समजण्यात अडचण येत आहे. तुम्ही खाली टाइप करू शकता किंवा दिलेले बटण/पर्याय निवडू शकता.",
                "en-IN": (
                    "I'm having trouble understanding. "
                    "You can type below, or tap one of the buttons shown (address chips, option 1/2/3, or Yes/No)."
                ),
            }[lang],
        }
    return {
        "unclear_count": count,
        "response_text": {
            "hi-IN": f"मैंने {heard_snippet} सुना — कृपया दोबारा बोलें।".strip(),
            "mr-IN": f"मला {heard_snippet} ऐकू आले — कृपया पुन्हा सांगा.".strip(),
            "en-IN": f"I heard {heard_snippet} — could you say that again?".strip() if heard_snippet else "Sorry, I didn't catch that. Could you say it again?",
        }[lang],
    }


# ── Node: greeting ─────────────────────────────────────────────────────────────

def node_greeting(state: ConversationState, db: Session) -> dict:
    lang = _lang(state)
    return {
        "unclear_count": 0,
        "response_text": {
            "hi-IN": "नमस्ते। मैं MealMate AI हूँ। बताइए आप क्या खाना चाहेंगे और बजट क्या है?",
            "mr-IN": "नमस्कार. मी MealMate AI आहे. तुम्हाला काय खायचे आहे आणि बजेट किती आहे ते सांगा.",
            "en-IN": (
                "Namaste! 👋 I'm MealMate AI. Tell me what you'd like to eat "
                "and I'll find the best Swiggy (demo) options for you. "
                "What are you hungry for?"
            ),
        }[lang],
    }


# ── Node: group order ──────────────────────────────────────────────────────────

def node_start_group_order(state: ConversationState, db: Session, intent=None) -> dict:
    """
    Kick off a group order.

    If the LLM or rule-based extractor already parsed inline members
    (e.g. "Alice wants butter chicken, Bob wants dosa"), seed them directly.
    Otherwise, ask how many people are ordering and collect names.
    """
    parsed_members = []
    if intent is not None and getattr(intent, "group_members", None):
        for m in intent.group_members:
            parsed_members.append({
                "person_name": m.get("person_name", "Person"),
                "dish_name": m.get("dish_name"),
                "quantity": m.get("quantity") or 1,
                "budget_rupees": m.get("budget_rupees"),
            })

    if parsed_members:
        missing = [m for m in parsed_members if not m.get("dish_name")]
        if not missing:
            new_state = {
                "is_group_order": True,
                "group_members": parsed_members,
                "current_group_member_index": len(parsed_members),
            }
            if state.get("current_address"):
                temp_state = dict(state)
                temp_state.update(new_state)
                from app.agent.state import ConversationState as CS
                return node_group_build_cart(CS(**temp_state), db)
            else:
                new_state["response_text"] = (
                    f"Great — group order for {len(parsed_members)} people. "
                    "What's the delivery address?"
                )
                return new_state
        else:
            first_missing = missing[0]["person_name"]
            return {
                "is_group_order": True,
                "group_members": parsed_members,
                "current_group_member_index": 0,
                "response_text": f"What would {first_missing} like to order?",
            }

    return {
        "is_group_order": True,
        "group_members": [],
        "current_group_member_index": 0,
        "response_text": (
            "Sure, let's set up a group order! "
            "Tell me each person's name and what they'd like — "
            'e.g. "Alice wants masala dosa, Bob wants butter chicken".'
        ),
    }


def node_group_collect(state: ConversationState, db: Session) -> dict:
    """Collect each group member's details one at a time."""
    members = state.get("group_members", [])
    idx = state.get("current_group_member_index", 0)

    if idx >= len(members):
        return node_group_build_cart(state, db)

    member = members[idx]
    if not member.get("dish_name"):
        return {
            "response_text": f"What would {member['person_name']} like to order?"
        }
    return {
        "current_group_member_index": idx + 1,
        "response_text": (
            f"Got it — {member['person_name']} wants {member['dish_name']}. "
            + (
                f"What would {members[idx + 1]['person_name']} like?"
                if idx + 1 < len(members)
                else "Everyone's order is in. Let me build your cart."
            )
        ),
    }


def node_group_build_cart(state: ConversationState, db: Session) -> dict:
    """Search for each member's dish and build a combined cart."""
    members = state.get("group_members", [])
    group_items: list[GroupMemberOrder] = []
    errors: list[str] = []

    address = state.get("current_address")
    if not address:
        return {"response_text": "What's the delivery address for the group order?"}

    for member in members:
        if not member.get("dish_name"):
            errors.append(f"No dish set for {member['person_name']}")
            continue

        req = SearchRequest(
            dish_query=member["dish_name"],
            quantity=member.get("quantity", 1) or 1,
            address=address,
            budget_paise=round(member["budget_rupees"] * 100) if member.get("budget_rupees") else None,
        )
        try:
            within, over = search_and_rank(req, db)
            candidates = within or over
            if not candidates:
                errors.append(f"No results for {member['person_name']}'s {member['dish_name']}")
                continue
            best = candidates[0]
            group_items.append(GroupMemberOrder(person_name=member["person_name"], breakdown=best))
        except ValueError as e:
            errors.append(str(e))

    if errors:
        return {"response_text": "Issues with some items: " + "; ".join(errors)}

    if not group_items:
        return {"response_text": "Couldn't find any of the requested dishes."}

    best_summary = None
    best_total = float("inf")

    for platform in [Platform.swiggy]:
        platform_items = [gi for gi in group_items if gi.breakdown.platform == platform]
        if len(platform_items) != len(group_items):
            continue
        try:
            summary = calculate_group_order(platform_items)
            if summary.grand_total_paise < best_total:
                best_total = summary.grand_total_paise
                best_summary = summary
        except ValueError:
            continue

    if best_summary is None:
        return {
            "response_text": (
                "I couldn't build a single-platform group cart. "
                "Try ordering individually or choose dishes available on the same platform."
            )
        }

    cart: list[CartItemState] = []
    for m in best_summary.members:
        bd = m.breakdown
        cart.append({
            "listing_id": bd.listing_id,
            "platform": bd.platform.value,
            "dish_name": bd.dish_name,
            "restaurant_name": bd.restaurant_name,
            "quantity": bd.quantity,
            "grand_total_paise": bd.grand_total_paise,
            "breakdown": bd.to_rupees(),
            "person_name": m.person_name,
        })

    n = len(best_summary.members)
    per_person = best_summary.per_person_fee_share_paise

    response = (
        f"Group cart ({n} people) on {_platform_label(best_summary.platform.value)}:\n"
    )
    for item in cart:
        response += f"  👤 {item['person_name']}: {item['dish_name']} — {_rupees(item['grand_total_paise'])}\n"
    response += (
        f"\n💰 Grand total: {_rupees(best_summary.grand_total_paise)}\n"
        f"👥 Fee share per person: {_rupees(per_person)}\n"
        '\nSay "yes" to confirm or "cancel" to stop.'
    )

    return {
        "cart": cart,
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "response_text": response,
    }
