"""LangGraph conversation graph for MealMate AI.

Graph topology
──────────────
  START
    │
    ▼
  extract_intent          ← parse user message
    │
    ▼  (router)
  ┌──────────────────────────────────────────┐
  │  cancel  greeting  allergy  unclear      │
  │  search  add_cart  readback  confirm     │
  │  group_collect                           │
  └──────────────────────────────────────────┘
    │
    ▼
  END

The graph is stateless between requests; the caller passes in the full
ConversationState and receives the updated state.
"""

from __future__ import annotations

import re
import uuid
from typing import Optional

from sqlalchemy.orm import Session

from app.agent.nodes import (
    node_add_more,
    node_add_to_cart,
    node_allergy_disclaimer,
    node_ask_missing,
    node_cancel,
    node_confirm_order,
    node_extract_intent,
    node_greeting,
    node_group_build_cart,
    node_group_collect,
    node_order_status,
    node_readback_cart,
    node_remove_from_cart,
    node_remove_one,
    node_search,
    node_start_group_order,
    node_unclear,
    node_undo,
    node_update_cart_quantity,
)
from app.agent.state import ConversationState


# ── Default state factory ──────────────────────────────────────────────────────

def default_state(session_id: Optional[str] = None, language: str = "en-IN") -> ConversationState:
    return ConversationState(
        session_id=session_id or str(uuid.uuid4()),
        language=language,
        messages=[],
        current_dish=None,
        current_quantity=1,
        current_address=None,
        current_platform=None,
        prefer_veg=None,
        max_spice=None,
        budget_paise=None,
        search_results=[],
        down_platforms=[],
        cart=[],
        cart_history=[],
        sort_by="cheapest",
        pending_confirmation=False,
        confirmation_read_back=False,
        is_group_order=False,
        group_members=[],
        current_group_member_index=0,
        unclear_count=0,
        pending_question=None,
        response_text="",
        order_placed=False,
        order_id=None,
        last_order_at=None,
    )


# ── Main turn function ─────────────────────────────────────────────────────────

def run_turn(
    state: ConversationState,
    user_message: str,
    db: Session,
    user_coords: Optional[tuple[float, float]] = None,
) -> ConversationState:
    """
    Process one user turn and return the updated ConversationState.

    This is intentionally a simple function graph rather than a compiled
    LangGraph StateGraph — it gives us full control over the routing logic
    while still being replaceable with a compiled graph later.

    user_coords: (lat, lng) from browser geolocation. Used only for distance
    ranking in node_search; never persisted in state or orders.
    """
    # Append user message to history
    state = dict(state)   # shallow copy so we don't mutate the caller's dict
    state["messages"] = list(state["messages"]) + [
        {"role": "user", "content": user_message}
    ]
    state["order_placed"] = False
    state["order_id"] = None

    # Repair state: clear any stored address that is not in the known saved list/aliases
    if state.get("current_address"):
        from app.agent.llm import _extract_address as _chk_addr, _extract_dish as _chk_dish
        cur_addr = state["current_address"]
        if _chk_dish(cur_addr) or (
            cur_addr != "Current area (Pune)" and _chk_addr(cur_addr, current_address=cur_addr) is None
        ):
            state["current_address"] = None

    # ── Step 1: extract intent ────────────────────────────────────────────────
    intent_updates = node_extract_intent(state, db)
    intent = intent_updates.pop("_intent", None)
    allergy = intent_updates.pop("_allergy", False)
    state.update(intent_updates)

    # ── Step 2: route ─────────────────────────────────────────────────────────
    result_updates: dict = {}
    pq = state.get("pending_question")
    lang = state.get("language", "en-IN")

    # Deterministic address rescue when an address question is pending (guards LLM returning confirm_order/unknown without address)
    if (
        pq
        and pq.get("type") in ("address", "confirm_address")
        and intent is not None
        and not intent.dish_name
        and not intent.address
    ):
        from app.agent.llm import _extract_address as _det_addr
        det_addr = _det_addr(user_message, current_address=state.get("current_address"))
        if det_addr:
            intent.address = det_addr
            if intent.intent in ("confirm_order", "unknown", "chitchat", "greeting"):
                intent.intent = "set_address"
                intent.is_confirmation = False

    if allergy:
        result_updates = node_allergy_disclaimer(state, db)

    elif intent is not None and intent.is_cancellation:
        result_updates = node_cancel(state, db)
        result_updates["pending_question"] = None

    elif pq and pq.get("type") == "replace_cart" and intent is not None:
        # Fix 6: explicit Yes/Keep for cross-restaurant cart replacement
        if intent.is_confirmation:
            from app.db.models import PlatformListing
            from app.pricing.engine import calculate_total
            listing = db.get(PlatformListing, pq.get("listing_id"))
            if listing and listing.is_available:
                bp = calculate_total(listing, max(1, min(10, pq.get("quantity", 1))))
                new_item = {
                    "listing_id": pq["listing_id"],
                    "platform": bp.platform.value,
                    "dish_name": bp.dish_name,
                    "restaurant_name": bp.restaurant_name,
                    "quantity": bp.quantity,
                    "grand_total_paise": bp.grand_total_paise,
                    "breakdown": bp.to_rupees(),
                    "person_name": pq.get("person_name"),
                }
                result_updates = {
                    "cart": [new_item],
                    "cart_history": (list(state.get("cart_history", [])) + [list(state.get("cart", []))])[-10:],
                    "pending_question": None,
                    "pending_confirmation": False,
                    "confirmation_read_back": False,
                    "response_text": f"Replaced cart with {bp.quantity} × {bp.dish_name} from {bp.restaurant_name} — ₹{bp.grand_total_paise / 100:.0f}.",
                }
            else:
                result_updates = {"pending_question": None, "response_text": "That item is no longer available."}
        elif intent.is_cancellation or re.search(r'\b(no|keep)\b|रखो|ठेवा|नको|नाही|नहीं', state["messages"][-1]["content"], re.IGNORECASE):
            from app.lang import reply_text as _rt
            result_updates = {
                "pending_question": None,
                "response_text": _rt(lang, "kept_cart"),
            }
        else:
            from app.lang import reply_text as _rt
            result_updates = {
                "response_text": _rt(
                    lang,
                    "replace_cart",
                    summary=", ".join(f"{c['quantity']} {c['dish_name']}" for c in state.get("cart", [])),
                    new_item=pq.get("new_item", "this item"),
                    new_restaurant=pq.get("new_restaurant", "another restaurant"),
                )
            }

    elif pq and pq.get("type") in ("address", "confirm_address") and intent is not None and (
        intent.address or intent.is_confirmation
    ) and not intent.dish_name and intent.intent not in ("search", "add_to_cart", "add_more", "remove_item", "remove_one"):
        # Fix 9: if user names a new/different address, ask "Deliver to <addr>? Yes/No" first
        if intent.address and (
            pq.get("type") == "address"
            or intent.address.lower() != (pq.get("address") or "").lower()
        ):
            from app.lang import reply_text as _rt
            new_addr = intent.address
            result_updates = {
                "pending_question": {
                    **pq,
                    "type": "confirm_address",
                    "address": new_addr,
                },
                "response_text": _rt(lang, "confirm_address", address=new_addr),
            }
        else:
            # Explicit yes -> confirm address and resume stored intent
            chosen_addr = pq.get("address") or intent.address or "Hostel"
            state["current_address"] = chosen_addr
            state["pending_question"] = None
            resume = pq.get("resume_intent")
            if resume == "add_to_cart":
                if pq.get("resume_quantity"):
                    state["current_quantity"] = pq["resume_quantity"]
                result_updates = node_add_to_cart(
                    state,
                    db,
                    result_index=pq.get("resume_index", 0),
                    person_name=pq.get("person_name"),
                )
                result_updates["current_address"] = chosen_addr
                result_updates["pending_question"] = None
            elif resume == "confirm_order":
                result_updates = node_readback_cart(state, db)
                result_updates["current_address"] = chosen_addr
                result_updates["pending_question"] = None
            else:
                from app.lang import reply_text as _rt
                result_updates = {
                    "current_address": chosen_addr,
                    "pending_question": None,
                    "response_text": _rt(lang, "address_saved", address=chosen_addr),
                }

    elif intent is not None and intent.intent in ("chitchat", "greeting") and (
        pq or state.get("search_results") or state.get("cart")
    ):
        # Fix H: chit-chat/greeting must not reset active state
        if pq and pq.get("type") == "address":
            result_updates = {
                "response_text": {
                    "hi-IN": "मैं अभी भी आपके डिलीवरी पते का इंतज़ार कर रहा हूँ: हॉस्टल, घर या ऑफिस?",
                    "mr-IN": "मी अजूनही तुमच्या डिलिव्हरी पत्त्याची वाट पाहत आहे: होस्टेल, घर की ऑफिस?",
                    "en-IN": "I'm still waiting for your delivery address: Hostel, Home or Office?",
                }.get(lang, "I'm still waiting for your delivery address: Hostel, Home or Office?")
            }
        elif state.get("pending_confirmation"):
            result_updates = {
                "response_text": {
                    "hi-IN": "ऑर्डर कन्फर्म करने के लिए हाँ बोलें, या रद्द करने के लिए नहीं बोलें।",
                    "mr-IN": "ऑर्डर कन्फर्म करण्यासाठी होय म्हणा किंवा रद्द करण्यासाठी नाही म्हणा.",
                    "en-IN": "Say yes to confirm your order, or cancel to stop.",
                }.get(lang, "Say yes to confirm your order, or cancel to stop.")
            }
        elif state.get("search_results"):
            result_updates = {
                "response_text": {
                    "hi-IN": "ये विकल्प अभी भी उपलब्ध हैं। पहला, दूसरा या तीसरा चुनें।",
                    "mr-IN": "हे पर्याय अजूनही उपलब्ध आहेत. पहिला, दुसरा किंवा तिसरा निवडा.",
                    "en-IN": "Still showing these options — say first, second, or third to pick one.",
                }.get(lang, "Still showing these options — say first, second, or third to pick one.")
            }
        else:
            result_updates = {
                "response_text": {
                    "hi-IN": "आपका कार्ट तैयार है। confirm order बोलें या और आइटम जोड़ें।",
                    "mr-IN": "तुमचे कार्ट तयार आहे. confirm order म्हणा किंवा आणखी काही जोडा.",
                    "en-IN": "Your cart is ready. Say confirm order to review, or add another item.",
                }.get(lang, "Your cart is ready. Say confirm order to review, or add another item.")
            }

    elif intent is None or intent.intent == "unknown":
        # Check for special demo/admin commands before giving up
        raw_msg = state["messages"][-1]["content"] if state["messages"] else ""
        msg_lower = raw_msg.strip().lower()
        results = state.get("search_results", [])
        if msg_lower in ("restore platforms", "_restore_"):
            state["down_platforms"] = []
            result_updates = {"response_text": "Both platforms restored.", "down_platforms": []}
        elif results:
            # Fix 6: match by restaurant or dish name from shown options
            matched_idx = next(
                (
                    i
                    for i, r in enumerate(results)
                    if (r.get("restaurant", "").lower() in msg_lower or msg_lower in r.get("restaurant", "").lower())
                    or (r.get("dish", "").lower() in msg_lower)
                ),
                None,
            )
            if matched_idx is not None and len(msg_lower) >= 3:
                result_updates = node_add_to_cart(state, db, result_index=matched_idx)
            else:
                # Fix 7: retain context & re-list briefly instead of wiping/resetting
                lang = state.get("language", "en-IN")
                header = {
                    "hi-IN": "अभी भी ये विकल्प दिखा रहा हूँ। इनमें से एक चुनें, या कुछ नया बताएं:\n",
                    "mr-IN": "अजूनही हेच पर्याय दाखवत आहे. यातील एक निवडा किंवा काहीतरी नवीन सांगा:\n",
                    "en-IN": "Still showing these options. Pick one, or tell me something new:\n",
                }.get(lang, "Still showing these options. Pick one, or tell me something new:\n")
                brief = "\n".join(
                    f"{i + 1}. {r['dish']} ({r['restaurant']}) — ₹{r['grand_total']:.0f}"
                    for i, r in enumerate(results[:3])
                )
                result_updates = {"response_text": header + brief}
        else:
            result_updates = node_unclear(state, db)

    elif intent.is_cancellation or intent.intent == "cancel":
        result_updates = node_cancel(state, db)

    elif intent.intent == "undo":
        result_updates = node_undo(state, db)

    elif intent.intent == "read_cart":
        result_updates = node_readback_cart(state, db)

    elif intent.intent == "order_status":
        result_updates = node_order_status(state, db)

    elif intent.intent == "remove_item" and getattr(intent, "remove_dish", None):
        result_updates = node_remove_from_cart(state, db, intent.remove_dish)

    elif intent.intent == "remove_one":
        result_updates = node_remove_one(state, db, getattr(intent, "remove_dish", "") or "")

    elif intent.intent == "add_more":
        result_updates = node_add_more(
            state,
            db,
            delta=getattr(intent, "delta_quantity", None) or 1,
            dish_query=intent.dish_name,
        )

    elif intent.intent == "double_qty":
        cart = state.get("cart", [])
        if cart:
            result_updates = node_update_cart_quantity(state, db, cart[-1]["quantity"] * 2)
        else:
            result_updates = node_ask_missing(state, db, "dish")

    elif intent.intent == "vague_query" and getattr(intent, "vague_suggestion", None):
        result_updates = {"response_text": intent.vague_suggestion}

    elif intent.intent == "list_options":
        results = state.get("search_results", [])
        if len(results) >= 2:
            others = [
                f"{r['restaurant']} for ₹{round(r['grand_total'])} ({r['delivery_time_minutes']} min)"
                for r in results[1:3]
            ]
            joined = " and ".join(others)
            result_updates = {
                "response_text": {
                    "hi-IN": f"अन्य विकल्प हैं: {joined}। चुनने के लिए पहला, दूसरा या तीसरा बोलें।",
                    "mr-IN": f"इतर पर्याय आहेत: {joined}. निवडण्यासाठी पहिला, दुसरा किंवा तिसरा म्हणा.",
                    "en-IN": f"Other options on your screen are {joined}. Say first, second, or third to pick one.",
                }.get(lang, f"Other options on your screen are {joined}. Say first, second, or third to pick one.")
            }
        elif len(results) == 1:
            result_updates = {
                "response_text": {
                    "hi-IN": "यही एकमात्र विकल्प मिला है। इसे जोड़ने के लिए हाँ बोलें, या कोई और डिश बताएं।",
                    "mr-IN": "हाच एकमेव पर्याय उपलब्ध आहे. जोडण्यासाठी होय म्हणा किंवा दुसरी डिश सांगा.",
                    "en-IN": "That's the only matching option right now. Say yes to add it, or ask for another dish.",
                }.get(lang, "That's the only matching option right now. Say yes to add it, or ask for another dish.")
            }
        else:
            result_updates = node_ask_missing(state, db, "dish")

    elif intent.intent == "greeting":
        result_updates = node_greeting(state, db)

    elif intent.intent == "group_order":
        result_updates = node_start_group_order(state, db, intent)

    elif intent.is_confirmation or intent.intent == "confirm_order":
        # Spec rule: must have read-back before confirmation is accepted
        if state.get("pending_confirmation") and state.get("confirmation_read_back"):
            result_updates = node_confirm_order(state, db)
        elif intent.is_confirmation and not state.get("cart"):
            # bare "yes" with empty cart — ask for a dish
            result_updates = node_ask_missing(state, db, "dish")
        elif state.get("cart") and not state.get("current_address"):
            # Fix B/C: ask for delivery address at checkout and store pending_question
            result_updates = {
                "pending_question": {"type": "address", "resume_intent": "confirm_order"},
                "response_text": {
                    "hi-IN": "क्या हॉस्टल पर डिलीवर करें? हाँ बोलें, या दूसरा पता चुनें (हॉस्टल, घर, ऑफिस)।",
                    "mr-IN": "होस्टेलवर डिलिव्हर करू का? होय म्हणा किंवा दुसरा पत्ता निवडा (होस्टेल, घर, ऑफिस).",
                    "en-IN": "Deliver to Hostel? Say yes, or choose another (Hostel, Home, Office).",
                }.get(lang, "Deliver to Hostel? Say yes, or choose another (Hostel, Home, Office)."),
            }
        elif state.get("cart"):
            # They asked to confirm or said yes without prior read-back — read back first
            result_updates = node_readback_cart(state, db)
        else:
            result_updates = node_ask_missing(state, db, "dish")

    elif intent.intent == "select_result" or (
        intent.result_index is not None and state.get("search_results")
    ) or (
        intent.intent == "add_to_cart" and state.get("search_results") and not intent.address and not intent.dish_name
    ):
        results = state.get("search_results", [])
        idx = intent.result_index if intent.result_index is not None else 0
        if idx == -1 and results:
            idx = len(results) - 1
        if not state.get("current_address"):
            # Fix B/C: ask for delivery address on selection and resume add_to_cart once answered
            result_updates = {
                "pending_question": {
                    "type": "address",
                    "resume_intent": "add_to_cart",
                    "resume_index": idx,
                    "resume_quantity": intent.quantity or state.get("current_quantity", 1),
                    "person_name": intent.person_name,
                },
                "response_text": {
                    "hi-IN": "क्या हॉस्टल पर डिलीवर करें? हाँ बोलें, या दूसरा पता चुनें (हॉस्टल, घर, ऑफिस)।",
                    "mr-IN": "होस्टेलवर डिलिव्हर करू का? होय म्हणा किंवा दुसरा पत्ता निवडा (होस्टेल, घर, ऑफिस).",
                    "en-IN": "Deliver to Hostel? Say yes, or choose another (Hostel, Home, Office).",
                }.get(lang, "Deliver to Hostel? Say yes, or choose another (Hostel, Home, Office)."),
            }
        elif state.get("is_group_order"):
            result_updates = node_add_to_cart(state, db, result_index=idx,
                                               person_name=intent.person_name)
        else:
            result_updates = node_add_to_cart(state, db, result_index=idx)

    elif intent.intent == "add_to_cart" and intent.dish_name:
        # Fix 1: "add 4 biryani" / "चार बिरयानी ऐड कीजिए"
        cart = state.get("cart", [])
        dish_q = intent.dish_name.lower().strip()
        qty_to_add = intent.quantity or 1
        in_cart_idx = next(
            (i for i, c in enumerate(cart) if dish_q in c["dish_name"].lower() or c["dish_name"].lower() in dish_q),
            None,
        )
        if in_cart_idx is not None:
            result_updates = node_add_more(state, db, delta=qty_to_add, dish_query=cart[in_cart_idx]["dish_name"])
        else:
            results = state.get("search_results", [])
            in_res_idx = next(
                (i for i, r in enumerate(results) if dish_q in r.get("dish", "").lower()),
                None,
            )
            if in_res_idx is not None:
                state["current_quantity"] = qty_to_add
                result_updates = node_add_to_cart(state, db, result_index=in_res_idx)
            else:
                result_updates = node_search(state, db, user_coords=user_coords)

    elif intent.intent == "set_quantity" and state.get("cart") and not intent.dish_name:
        result_updates = node_update_cart_quantity(state, db, intent.quantity or 1)

    elif intent.intent in ("search", "set_address", "set_quantity", "add_to_cart") or intent.dish_name:
        # Group order with all dishes already known — only need address
        if state.get("is_group_order") and state.get("group_members"):
            if not state.get("current_address"):
                result_updates = node_ask_missing(state, db, "address")
            else:
                result_updates = node_group_collect(state, db)

        # Regular single order — search and show options FIRST (address asked at selection/checkout)
        elif not state.get("current_dish"):
            result_updates = node_ask_missing(state, db, "dish")

        else:
            result_updates = node_search(state, db, user_coords=user_coords)

    elif intent.intent == "set_address":
        if state.get("current_dish") and not state.get("search_results"):
            result_updates = node_search(state, db, user_coords=user_coords)
        elif state.get("current_address"):
            lang = state.get("language", "en-IN")
            addr = state["current_address"]
            result_updates = {
                "response_text": {
                    "hi-IN": f"डिलीवरी पता {addr} सेट हो गया है।",
                    "mr-IN": f"डिलिव्हरी पत्ता {addr} सेट झाला आहे.",
                    "en-IN": f"Delivery address set to {addr}.",
                }.get(lang, f"Delivery address set to {addr}.")
            }
        else:
            result_updates = node_ask_missing(state, db, "dish")

    else:
        # Catch-all: group order with address just set
        if state.get("is_group_order") and state.get("group_members") and state.get("current_address"):
            result_updates = node_group_collect(state, db)
        # Regular: if we have a dish and address (or coords), search
        elif state.get("current_dish") and (state.get("current_address") or user_coords is not None):
            result_updates = node_search(state, db, user_coords=user_coords)
        elif state.get("current_dish"):
            result_updates = node_ask_missing(state, db, "address")
        else:
            result_updates = node_unclear(state, db)

    # ── Step 3: apply result updates ─────────────────────────────────────────
    state.update(result_updates)

    # Append assistant response to history
    if state.get("response_text"):
        state["messages"] = list(state["messages"]) + [
            {"role": "assistant", "content": state["response_text"]}
        ]

    # Reset unclear counter on a successful response
    if result_updates.get("response_text") and "say that again" not in result_updates["response_text"]:
        if not result_updates.get("unclear_count"):
            state["unclear_count"] = 0

    return ConversationState(**state)
