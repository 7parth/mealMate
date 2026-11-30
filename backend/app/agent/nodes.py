"""LangGraph node functions for the MealMate conversation agent.

Each node receives the full ConversationState, may mutate a copy, and returns
the updated fields.  No node does price arithmetic — it delegates to
app.pricing.engine.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.agent.llm import ConversationContext, extract_intent
from app.agent.state import CartItemState, ConversationState, GroupMemberState
from app.db.models import DietType, Platform, SpiceLevel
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


def _spice_label(val: Optional[str]) -> str:
    labels = {"mild": "mild", "medium": "medium", "hot": "hot", "very_hot": "very hot"}
    return labels.get(val or "", "medium")


def _platform_label(val: str) -> str:
    return "Swiggy (demo)" if val == "swiggy" else "Zomato (demo)"


def _breakdown_summary(bd: dict) -> str:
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
    lines.append(f"  ⏱  ETA: {bd['delivery_time_minutes']} min  ⭐ {bd['rating']}")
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

    # Merge slots into state
    if intent.is_cancellation:
        return updates

    if intent.dish_name:
        updates["current_dish"] = intent.dish_name
        # Any dish change invalidates confirmation
        updates["pending_confirmation"] = False
        updates["confirmation_read_back"] = False

    if intent.quantity is not None:
        updates["current_quantity"] = intent.quantity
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

    return updates


# ── Node: search ───────────────────────────────────────────────────────────────

def node_search(state: ConversationState, db: Session) -> dict:
    """Run the price engine and return ranked results."""
    down = [Platform(p) for p in state.get("down_platforms", [])]
    available = [p for p in [Platform.swiggy, Platform.zomato] if p not in down]

    spice_val = state.get("max_spice")
    req = SearchRequest(
        dish_query=state["current_dish"] or "",
        quantity=state.get("current_quantity", 1),
        address=state.get("current_address"),
        budget_paise=state.get("budget_paise"),
        prefer_veg=state.get("prefer_veg"),
        max_spice=SpiceLevel(spice_val) if spice_val else None,
        excluded_platforms=down,
    )

    try:
        within, over = search_and_rank(req, db, available_platforms=available)
    except ValueError as e:
        return {"response_text": str(e), "search_results": []}

    if within:
        results = [bp.to_rupees() for bp in within]
        # Store listing_id for cart use
        for bp_obj, rd in zip(within, results):
            rd["listing_id"] = bp_obj.listing_id
        response = _format_results(results, state)
    elif over:
        results = [bp.to_rupees() for bp in over]
        for bp_obj, rd in zip(over, results):
            rd["listing_id"] = bp_obj.listing_id
        closest = results[0]
        response = (
            f"Nothing within your budget of {_rupees(state['budget_paise'])}. "
            f"The closest option is {closest['restaurant']} on "
            f"{_platform_label(closest['platform'])} at "
            f"{_rupees(round(closest['grand_total'] * 100))}. "
            f"Would you like to add it anyway?"
        )
    else:
        results = []
        dish = state['current_dish']
        response = (
            f"I couldn't find \"{dish}\" right now. "
            "Could you try a different dish name?"
        )

    return {"search_results": results, "response_text": response}


def _format_results(results: list[dict], state: ConversationState) -> str:
    down = state.get("down_platforms", [])
    partial_note = ""
    if down:
        down_names = " and ".join(_platform_label(p) for p in down)
        partial_note = (
            f"\n\n⚠️  {down_names} is currently unavailable — "
            "I can't confirm an overall cheapest option."
        )

    lines = [f"Here are the best options for {state['current_dish']}:\n"]
    labels = ["1️⃣", "2️⃣", "3️⃣"]
    for i, r in enumerate(results):
        lines.append(f"{labels[i]} {r['restaurant']} via {_platform_label(r['platform'])}")
        lines.append(_breakdown_summary(r))
        lines.append("")

    lines.append('Say "first one", "second one", or "third one" to add to cart.')
    if partial_note:
        lines.append(partial_note)
    return "\n".join(lines)


# ── Node: add to cart ──────────────────────────────────────────────────────────

def node_add_to_cart(
    state: ConversationState,
    db: Session,
    result_index: int = 0,
    person_name: Optional[str] = None,
) -> dict:
    """Add a search result to the cart."""
    results = state.get("search_results", [])
    if not results or result_index >= len(results):
        return {"response_text": "I didn't catch which option you meant. Say first, second or third."}

    chosen = results[result_index]
    listing_id = chosen.get("listing_id")

    # Confirm listing is still available
    from app.db.models import PlatformListing
    listing = db.get(PlatformListing, listing_id)
    if not listing or not listing.is_available:
        return {"response_text": "That option is no longer available. Let me search again."}

    bp = calculate_total(listing, state.get("current_quantity", 1))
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

    new_cart = list(state.get("cart", [])) + [item]

    # Any cart change resets confirmation
    response = (
        f"Added {bp.quantity} \u00d7 {bp.dish_name} from {bp.restaurant_name} "
        f"({_platform_label(bp.platform.value)}) \u2014 {_rupees(bp.grand_total_paise)}.\n"
        'Say "confirm order" to review and place, or keep adding items.'
    )

    return {
        "cart": new_cart,
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "response_text": response,
    }


# ── Node: read back cart ───────────────────────────────────────────────────────

def node_readback_cart(state: ConversationState, db: Session) -> dict:
    """Read back the full cart and ask for a yes/no confirmation."""
    cart = state.get("cart", [])
    if not cart:
        return {"response_text": "Your cart is empty. What would you like to order?"}

    # Group by platform — all items must be from the same platform for a real order
    platforms_in_cart = {item["platform"] for item in cart}

    lines = ["Here's your order:\n"]
    grand_total = 0
    for item in cart:
        prefix = f"  👤 {item['person_name']}: " if item.get("person_name") else "  "
        lines.append(
            f"{prefix}{item['quantity']} × {item['dish_name']} "
            f"from {item['restaurant_name']} "
            f"({_platform_label(item['platform'])}) "
            f"— {_rupees(item['grand_total_paise'])}"
        )
        grand_total += item["grand_total_paise"]

    lines.append(f"\n💰 Grand total: {_rupees(grand_total)}")
    lines.append(f"📍 Deliver to: {state.get('current_address', '(no address set)')}")

    if len(platforms_in_cart) > 1:
        lines.append(
            "\n⚠️  Your cart has items from multiple platforms. "
            "Please keep items to one platform per order."
        )

    lines.append('\nSay "yes" or "haan, order karo" to confirm, or "cancel" to stop.')

    return {
        "pending_confirmation": True,
        "confirmation_read_back": True,
        "response_text": "\n".join(lines),
    }


# ── Node: confirm order ────────────────────────────────────────────────────────

def node_confirm_order(state: ConversationState, db: Session) -> dict:
    """Persist a DemoOrder and clear the cart."""
    if not state.get("pending_confirmation") or not state.get("confirmation_read_back"):
        return {
            "response_text": (
                'I need to read back your order first. '
                'Say "confirm order" to review it.'
            )
        }

    cart = state.get("cart", [])
    if not cart:
        return {"response_text": "Your cart is empty. Nothing to confirm."}

    if not state.get("current_address"):
        return {"response_text": "I still need a delivery address before I can confirm."}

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
    items_total = sum(
        item["breakdown"]["items_total"] * 100 for item in cart
    )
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

    return {
        "cart": [],
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "order_placed": True,
        "order_id": order.id,
        "response_text": (
            f"✅ Order #{order.id} confirmed (demo — no real order placed)!\n"
            f"Platform: {_platform_label(platform.value)}\n"
            f"Total: {_rupees(grand_total)}\n"
            f"Delivering to: {state['current_address']}\n\n"
            "Thank you for using MealMate AI! 🎉"
        ),
    }


# ── Node: cancel ───────────────────────────────────────────────────────────────

def node_cancel(state: ConversationState, db: Session) -> dict:
    return {
        "pending_confirmation": False,
        "confirmation_read_back": False,
        "order_placed": False,
        "response_text": (
            'Order cancelled. Your cart is saved — say a dish name to start again, '
            'or "clear cart" to start fresh.'
        ),
    }


# ── Node: ask for missing info ─────────────────────────────────────────────────

def node_ask_missing(state: ConversationState, db: Session, missing: str) -> dict:
    prompts = {
        "dish": "What would you like to order?",
        "address": "What's your delivery address?",
        "quantity": f"How many {state.get('current_dish', 'items')} would you like? (I'll assume 1 if you don't say.)",
        "confirmation": 'Please say "yes" or "haan, order karo" to confirm, or "cancel" to stop.',
    }
    return {"response_text": prompts.get(missing, "Could you say that again?")}


# ── Node: allergy disclaimer ───────────────────────────────────────────────────

def node_allergy_disclaimer(state: ConversationState, db: Session) -> dict:
    return {
        "response_text": (
            "⚠️  Please check with the restaurant directly about allergens — "
            "I can't guarantee any dish is safe for your allergy. "
            "Shall I continue searching?"
        )
    }


# ── Node: unclear / ask to repeat ─────────────────────────────────────────────

def node_unclear(state: ConversationState, db: Session) -> dict:
    count = state.get("unclear_count", 0) + 1
    if count >= 2:
        return {
            "unclear_count": count,
            "response_text": (
                "I'm having trouble understanding. "
                "You can type your order below, or tap one of the options shown."
            ),
        }
    return {
        "unclear_count": count,
        "response_text": "Sorry, I didn't catch that. Could you say it again?",
    }


# ── Node: greeting ─────────────────────────────────────────────────────────────

def node_greeting(state: ConversationState, db: Session) -> dict:
    return {
        "unclear_count": 0,
        "response_text": (
            "Namaste! 👋 I'm MealMate AI. Tell me what you'd like to eat "
            "and I'll compare prices across Swiggy (demo) and Zomato (demo). "
            "What are you hungry for?"
        ),
    }


# ── Node: group order ──────────────────────────────────────────────────────────

def node_start_group_order(state: ConversationState, db: Session, intent=None) -> dict:
    """
    Kick off a group order.

    If the LLM or rule-based extractor already parsed inline members
    (e.g. "Alice wants butter chicken, Bob wants dosa"), seed them directly.
    Otherwise, ask how many people are ordering and collect names.
    """
    # Gather any pre-parsed members from the intent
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
        # We already have all members — check whether any dish is missing
        missing = [m for m in parsed_members if not m.get("dish_name")]
        if not missing:
            # All dishes known — go straight to building the cart if address set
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
            # At least one member's dish is missing — start collecting
            first_missing = missing[0]["person_name"]
            return {
                "is_group_order": True,
                "group_members": parsed_members,
                "current_group_member_index": 0,
                "response_text": f"What would {first_missing} like to order?",
            }

    # No members pre-parsed — ask how many people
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
        # All members collected — trigger search + group calculation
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
    from app.db.models import PlatformListing
    from app.pricing.engine import PriceBreakdown

    members = state.get("group_members", [])
    group_items: list[GroupMemberOrder] = []
    errors: list[str] = []

    address = state.get("current_address")
    if not address:
        return {"response_text": "What's the delivery address for the group order?"}

    # For group orders, everyone goes on the same platform (cheapest overall)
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

    # Pick the platform that gives the cheapest group total
    # Try building the group on each platform separately
    best_summary = None
    best_total = float("inf")

    for platform in [Platform.swiggy, Platform.zomato]:
        platform_items = [gi for gi in group_items if gi.breakdown.platform == platform]
        if len(platform_items) != len(group_items):
            continue   # not all dishes available on this platform
        try:
            summary = calculate_group_order(platform_items)
            if summary.grand_total_paise < best_total:
                best_total = summary.grand_total_paise
                best_summary = summary
        except ValueError:
            continue

    if best_summary is None:
        # Fall back: use whatever platform has most items, mixed platform not allowed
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
