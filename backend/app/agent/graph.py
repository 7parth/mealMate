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

import logging
import os
import re
import time
import uuid
from typing import Optional

from sqlalchemy.orm import Session

from app.agent.llm import (
    extract_intent,
    ConversationContext,
    IntentResult,
    _extract_address,
    _extract_result_index,
    _is_cancel,
    _is_confirm,
    _is_weak_confirm,
    extract_slots,
)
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
        mode="food_order",
        dabba_state={
            "selected_plan_id": None,
            "subscription_id": None,
            "credits_balance_paise": 0,
            "drop_point_id": None,
            "squad_id": None,
            "pending_dabba_question": None,
            "pending_dabba_confirmation": None,
            "shown_plans": [],
        },
        asr_original_text=None,
        asr_corrected_text=None,
        asr_edits=[],
        turn_trace=None,
        pending_t2_confirmation=None,
    )

# ── Main turn function ─────────────────────────────────────────────────────────

_DEFAULT_ROUTER = None
_ROUTER_RETRY_AT = 0.0
_router_logger = logging.getLogger("mealmate.router")
_ADD_OFFERED_RE = re.compile(
    r"^\s*(?:(?:yes|ok|okay)[\s,]+)?(?:add\s+(?:it|this|that)(?:\s+to\s+(?:my\s+)?cart)?"
    r"|(?:(?:isko|ise|ye|yeh|ek|he)\s+)?add\s+(?:karo|kar\s+do|kara))\W*$",
    re.IGNORECASE,
)

_HUMANIZED_INTENTS: dict[str, dict[str, str]] = {
    "search": {"en-IN": "search for a dish", "hi-IN": "कोई डिश खोजना चाहते हैं", "mr-IN": "डिश शोधायची आहे"},
    "add_to_cart": {"en-IN": "add an item to your cart", "hi-IN": "कार्ट में आइटम जोड़ना चाहते हैं", "mr-IN": "कार्टमध्ये आयटम जोडायचा आहे"},
    "add_more": {"en-IN": "add one more", "hi-IN": "एक और जोड़ना चाहते हैं", "mr-IN": "आणखी एक जोडायचे आहे"},
    "double_qty": {"en-IN": "double the quantity", "hi-IN": "मात्रा दोगुनी करना चाहते हैं", "mr-IN": "प्रमाण दुप्पट करायचे आहे"},
    "remove_item": {"en-IN": "remove an item from your cart", "hi-IN": "कार्ट से आइटम हटाना चाहते हैं", "mr-IN": "कार्टमधून आयटम काढायचा आहे"},
    "remove_one": {"en-IN": "remove one from your cart", "hi-IN": "कार्ट से एक कम करना चाहते हैं", "mr-IN": "कार्टमधून एक कमी करायचे आहे"},
    "undo": {"en-IN": "undo your last change", "hi-IN": "पिछला बदलाव वापस लेना चाहते हैं", "mr-IN": "मागील बदल परत घ्यायचा आहे"},
    "read_cart": {"en-IN": "check your cart", "hi-IN": "अपना कार्ट देखना चाहते हैं", "mr-IN": "तुमचे कार्ट पाहायचे आहे"},
    "confirm_order": {"en-IN": "confirm your demo order", "hi-IN": "अपना डेमो ऑर्डर कन्फर्म करना चाहते हैं", "mr-IN": "डेमो ऑर्डर कन्फर्म करायची आहे"},
    "cancel": {"en-IN": "cancel your order", "hi-IN": "ऑर्डर रद्द करना चाहते हैं", "mr-IN": "ऑर्डर रद्द करायची आहे"},
    "set_address": {"en-IN": "set your delivery address", "hi-IN": "डिलीवरी पता सेट करना चाहते हैं", "mr-IN": "डिलिव्हरी पत्ता सेट करायचा आहे"},
    "select_result": {"en-IN": "pick one of the shown options", "hi-IN": "दिखाए गए विकल्पों में से चुनना चाहते हैं", "mr-IN": "दाखवलेल्या पर्यायांमधून निवडायचे आहे"},
    "list_options": {"en-IN": "see the other options", "hi-IN": "बाकी विकल्प देखना चाहते हैं", "mr-IN": "इतर पर्याय पाहायचे आहेत"},
    "order_status": {"en-IN": "check your order status", "hi-IN": "ऑर्डर का स्टेटस देखना चाहते हैं", "mr-IN": "ऑर्डरची स्थिती पाहायची आहे"},
    "vague_query": {"en-IN": "get food suggestions", "hi-IN": "खाने के सुझाव चाहते हैं", "mr-IN": "जेवणाच्या सूचना हव्या आहेत"},
}


def _humanize_intent(intent_name: str, lang: str = "en-IN") -> str:
    entry = _HUMANIZED_INTENTS.get(intent_name)
    if entry:
        return entry.get(lang, entry["en-IN"])
    return intent_name.replace("_", " ")


def get_semantic_router():
    """Lazy-init SemanticRouter. Raises if it cannot run; a failure is cached for 5 minutes."""
    global _DEFAULT_ROUTER, _ROUTER_RETRY_AT
    if os.getenv("DISABLE_ROUTER_WARMUP", "0") == "1" or os.getenv("DISABLE_EMBEDDINGS", "0") == "1":
        raise RuntimeError("semantic router disabled")
    if _DEFAULT_ROUTER is None:
        if time.monotonic() < _ROUTER_RETRY_AT:
            raise RuntimeError("semantic router unavailable")
        try:
            from app.agent.semantic_router import SemanticRouter
            from app.db.vector_store import NeonVectorStore, seed_exemplars

            store = NeonVectorStore()
            seed_exemplars(store=store)
            _DEFAULT_ROUTER = SemanticRouter(store=store)
        except Exception:
            _ROUTER_RETRY_AT = time.monotonic() + 300
            raise
    return _DEFAULT_ROUTER


def _get_dabba_repo(repo=None):
    if repo is not None:
        return repo
    from app.db import dabba_repo as _repo

    return _repo


def _campus_zone_from_state(state: ConversationState) -> str:
    addr = (state.get("current_address") or "").lower()
    if "bangalore" in addr or "iimb" in addr or "mess road" in addr:
        return "IIM Bangalore Mess Road"
    return "IIT Bombay Hostel Zone"


def node_dabba_plan_list(state: ConversationState, repo=None) -> dict:
    from app.agent.nodes import assert_no_fee_language

    r = _get_dabba_repo(repo)
    zone = _campus_zone_from_state(state)
    plans = r.list_plans(campus_zone=zone)[:3]
    if not plans:
        plans = r.list_plans()[:3]
    dabba = dict(state.get("dabba_state") or {})
    dabba["shown_plans"] = plans
    dabba["pending_dabba_question"] = "select_plan"
    dabba["pending_dabba_confirmation"] = None

    lang = state.get("language", "en-IN")
    top = plans[0]
    total_rs = top["total_paise"] // 100
    per_rs = top["price_per_meal_paise"] // 100
    if lang == "hi-IN":
        reply = (
            f"{zone} के लिए ऑल-इनक्लूसिव साप्ताहिक डब्बा प्लान उपलब्ध हैं। "
            f"पहला विकल्प {top['kitchen_name']} का {top['days_per_week']} {top['meal_type']} प्लान ₹{total_rs} "
            f"(₹{per_rs}/मील, कोई अतिरिक्त प्लेटफॉर्म शुल्क नहीं) है। पहला, दूसरा या तीसरा चुनें।"
        )
    elif lang == "mr-IN":
        reply = (
            f"{zone} साठी ऑल-इनक्लुझिव्ह साप्ताहिक डबा प्लॅन उपलब्ध आहेत. "
            f"पहिला पर्याय {top['kitchen_name']} चा {top['days_per_week']} {top['meal_type']} प्लॅन ₹{total_rs} "
            f"(₹{per_rs}/जेवण, कोणतेही अतिरिक्त शुल्क नाही) आहे. पहिला, दुसरा किंवा तिसरा निवडा."
        )
    else:
        reply = (
            f"All-inclusive weekly Campus Dabba plans for {zone} are ready on your screen. "
            f"Option 1 is {top['kitchen_name']} ({top['days_per_week']} {top['meal_type']}es) for ₹{total_rs} "
            f"(₹{per_rs}/meal, All-inclusive ✓, no platform fee). Say first, second, or third to pick one."
        )
    assert_no_fee_language(reply, "dabba")
    return {"mode": "dabba", "dabba_state": dabba, "response_text": reply}


def node_dabba_plan_select(state: ConversationState, index: int = 0, repo=None) -> dict:
    from app.agent.nodes import assert_no_fee_language

    dabba = dict(state.get("dabba_state") or {})
    plans = dabba.get("shown_plans") or _get_dabba_repo(repo).list_plans(campus_zone=_campus_zone_from_state(state))[:3]
    if not plans or index >= len(plans):
        return {"mode": "dabba", "response_text": "Please say first, second, or third to pick a Dabba plan."}

    chosen = plans[index]
    dabba["selected_plan_id"] = chosen["id"]
    dabba["pending_dabba_question"] = None
    dabba["pending_dabba_confirmation"] = "subscribe"
    total_rs = chosen["total_paise"] // 100
    reply = (
        f"Selected {chosen['kitchen_name']} ({chosen['days_per_week']} {chosen['meal_type']}es) "
        f"for ₹{total_rs} All-inclusive ✓ (no platform fee). Say yes to confirm your subscription."
    )
    assert_no_fee_language(reply, "dabba")
    return {"mode": "dabba", "dabba_state": dabba, "response_text": reply}


def node_dabba_subscribe_confirm(state: ConversationState, repo=None) -> dict:
    from app.agent.nodes import assert_no_fee_language

    r = _get_dabba_repo(repo)
    dabba = dict(state.get("dabba_state") or {})
    plan_id = dabba.get("selected_plan_id")
    if not plan_id:
        plans = dabba.get("shown_plans") or r.list_plans(campus_zone=_campus_zone_from_state(state))
        if not plans:
            return {"mode": "dabba", "response_text": "No Dabba plans available right now."}
        plan_id = plans[0]["id"]

    dp_id = dabba.get("drop_point_id")
    if not dp_id:
        dps = r.list_drop_points(campus_zone=_campus_zone_from_state(state)) or r.list_drop_points()
        dp_id = dps[0]["id"]

    sub = r.create_subscription(state["session_id"], plan_id, dp_id)
    dabba["subscription_id"] = sub["subscription_id"]
    dabba["drop_point_id"] = sub["drop_point"]["id"]
    dabba["credits_balance_paise"] = dabba.get("credits_balance_paise", 0) + sub["total_paise"]
    dabba["pending_dabba_confirmation"] = None
    dabba["pending_dabba_question"] = None

    total_rs = sub["total_paise"] // 100
    dp = sub["drop_point"]
    meals = sub["meals_remaining"]
    mtype = sub["plan"]["meal_type"]
    reply = (
        f"Subscription active! Total ₹{total_rs} All-inclusive ✓ (no platform fee). "
        f"Drop point: {dp['label']} ({dp['window_start']}–{dp['window_end']}). "
        f"You have {meals} {mtype} credits remaining."
    )
    assert_no_fee_language(reply, "dabba")
    return {"mode": "dabba", "dabba_state": dabba, "response_text": reply}


def node_dabba_menu_view(state: ConversationState, repo=None) -> dict:
    from app.agent.nodes import assert_no_fee_language

    r = _get_dabba_repo(repo)
    dabba = dict(state.get("dabba_state") or {})
    plan_id = dabba.get("selected_plan_id")
    if not plan_id:
        plans = r.list_plans(campus_zone=_campus_zone_from_state(state)) or r.list_plans()
        plan_id = plans[0]["id"]
    menu_data = r.get_menu(plan_id=plan_id)
    menu = menu_data["menu"]
    fri = ", ".join(menu.get("friday", []))
    mon = ", ".join(menu.get("monday", []))
    reply = (
        f"This week's Dabba menu includes Monday ({mon}) and Friday ({fri}). "
        "Say e.g. 'vote for rajma on friday' to cast your menu vote."
    )
    assert_no_fee_language(reply, "dabba")
    return {"mode": "dabba", "response_text": reply}


def node_dabba_vote(state: ConversationState, item_key: Optional[str] = None, repo=None) -> dict:
    from app.agent.nodes import assert_no_fee_language

    r = _get_dabba_repo(repo)
    dabba = dict(state.get("dabba_state") or {})
    plan_id = dabba.get("selected_plan_id")
    if not plan_id:
        plans = r.list_plans(campus_zone=_campus_zone_from_state(state)) or r.list_plans()
        plan_id = plans[0]["id"]
    key = item_key or "rajma_chawal"
    res = r.cast_vote(state["session_id"], plan_id, None, key)
    count = res["tallies"].get(key, 1)
    pretty = key.replace("_", " ").title()
    reply = f"Vote recorded for {pretty}! Current tally: {count} vote(s) this week."
    assert_no_fee_language(reply, "dabba")
    return {"mode": "dabba", "response_text": reply}


def node_dabba_credits(state: ConversationState, repo=None) -> dict:
    from app.agent.nodes import assert_no_fee_language

    r = _get_dabba_repo(repo)
    creds = r.get_credits(state["session_id"])
    sub = r.get_subscription(state["session_id"])
    meals = creds.get("meals_remaining", 0)
    mtype = sub["meal_type"] if sub else "lunch"
    bal_rs = creds.get("balance_paise", 0) // 100
    reply = f"You have {meals} {mtype} credits remaining (₹{bal_rs} All-inclusive ✓)."
    assert_no_fee_language(reply, "dabba")
    dabba = dict(state.get("dabba_state") or {})
    dabba["credits_balance_paise"] = creds.get("balance_paise", 0)
    return {"mode": "dabba", "dabba_state": dabba, "response_text": reply}


def node_dabba_drop_point(state: ConversationState, user_text: str, repo=None) -> dict:
    from app.agent.llm import match_drop_point
    from app.agent.nodes import assert_no_fee_language

    r = _get_dabba_repo(repo)
    zone = _campus_zone_from_state(state)
    dps = r.list_drop_points(campus_zone=zone) or r.list_drop_points()
    matched = match_drop_point(user_text, dps)
    dabba = dict(state.get("dabba_state") or {})
    if not matched:
        labels = ", ".join(f"{dp['label']} ({dp['window_start']}–{dp['window_end']})" for dp in dps)
        dabba["pending_dabba_question"] = "select_drop_point"
        reply = f"Please pick a valid campus drop point in {zone}: {labels}."
        assert_no_fee_language(reply, "dabba")
        return {"mode": "dabba", "dabba_state": dabba, "response_text": reply}

    r.select_drop_point(state["session_id"], matched["id"])
    dabba["drop_point_id"] = matched["id"]
    dabba["pending_dabba_question"] = None
    reply = (
        f"Drop point set to {matched['label']} "
        f"({matched['window_start']}–{matched['window_end']})."
    )
    assert_no_fee_language(reply, "dabba")
    return {"mode": "dabba", "dabba_state": dabba, "response_text": reply}


def node_dabba_squad(state: ConversationState, invite_code: Optional[str], repo=None) -> dict:
    from app.agent.nodes import assert_no_fee_language

    dabba = dict(state.get("dabba_state") or {})
    if not invite_code or len(invite_code) != 6 or not invite_code.isalnum():
        dabba["pending_dabba_question"] = "join_squad"
        reply = "Please provide a valid 6-character alphanumeric squad invite code (for example, ABC123)."
        assert_no_fee_language(reply, "dabba")
        return {"mode": "dabba", "dabba_state": dabba, "response_text": reply}

    r = _get_dabba_repo(repo)
    sq = r.join_squad(state["session_id"], invite_code)
    dabba["squad_id"] = sq["squad_id"]
    dabba["pending_dabba_question"] = None
    reply = f"Joined squad {sq['invite_code']}! Members in squad: {len(sq['members'])}."
    assert_no_fee_language(reply, "dabba")
    return {"mode": "dabba", "dabba_state": dabba, "response_text": reply}


def run_turn(
    state: ConversationState,
    user_message: str,
    db: Session,
    user_coords: Optional[tuple[float, float]] = None,
    router=None,
    dabba_repo=None,
    alternatives: Optional[list[str]] = None,
    alt_confidences: Optional[list[float]] = None,
    skip_asr_correction: bool = False,
) -> ConversationState:
    """
    Process one user turn and return the updated ConversationState.

    This is intentionally a simple function graph rather than a compiled
    LangGraph StateGraph — it gives us full control over the routing logic
    while still being replaceable with a compiled graph later.

    user_coords: (lat, lng) from browser geolocation. Used only for distance
    ranking in node_search; never persisted in state or orders.
    """
    from app.agent.asr_corrector import correct_asr_utterance_with_details
    from app.agent.planner.observability import new_trace_id, redact_pii

    trace_id = new_trace_id()
    original_text = user_message
    asr_edits: list[dict] = []
    if not skip_asr_correction:
        asr_ctx = {
            "mode": state.get("mode", "food_order"),
            "dabba_repo": dabba_repo,
            "active_restaurant_id": (
                str(state["cart"][0]["listing_id"])
                if state.get("cart")
                else None
            ),
            "dialogue_state": {
                "cart_open": bool(state.get("cart")),
                "pending_confirmation": bool(state.get("pending_confirmation")),
                "mode": state.get("mode", "food_order"),
            },
        }
        user_message, asr_edits = correct_asr_utterance_with_details(
            user_message,
            db=db,
            alternatives=alternatives,
            context=asr_ctx,
            alt_confidences=alt_confidences,
        )

    # Append user message to history
    state = dict(state)   # shallow copy so we don't mutate the caller's dict
    state["asr_original_text"] = original_text
    state["asr_corrected_text"] = user_message
    state["asr_edits"] = asr_edits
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

    # ── Step 1: Semantic Router entry point (replaces lexicon-first routing) ──
    pq = state.get("pending_question")
    lang = state.get("language", "en-IN")
    ctx = ConversationContext(
        session_id=state.get("session_id", "default"),
        turn_history=state.get("messages", [])[:-1],
        current_dish=state.get("current_dish"),
        current_quantity=state.get("current_quantity", 1),
        current_address=state.get("current_address"),
        pending_confirmation=state.get("pending_confirmation", False),
    )

    intent: Optional[IntentResult] = None
    allergy = False
    early_response: Optional[dict] = None

    # Deterministic safety bypasses for active pending questions / confirmations
    dabba_state = dict(state.get("dabba_state") or {})
    if dabba_state.get("pending_dabba_confirmation") == "subscribe" and _is_confirm(user_message):
        early_response = node_dabba_subscribe_confirm(state, repo=dabba_repo)
    elif dabba_state.get("pending_dabba_question") == "select_plan" and _extract_result_index(user_message) is not None:
        idx = _extract_result_index(user_message) or 0
        early_response = node_dabba_plan_select(state, index=idx, repo=dabba_repo)
    elif dabba_state.get("pending_dabba_question") == "select_drop_point":
        early_response = node_dabba_drop_point(state, user_message, repo=dabba_repo)
    elif dabba_state.get("pending_dabba_question") == "join_squad":
        from app.agent.llm import extract_invite_code
        early_response = node_dabba_squad(state, extract_invite_code(user_message), repo=dabba_repo)
    elif pq and pq.get("type") == "confirm_intent":
        if _is_confirm(user_message):
            intent = extract_slots(pq.get("original_query", user_message), pq["intent"], ctx)
            state["pending_question"] = None
            pq = None
        elif _is_cancel(user_message):
            state["pending_question"] = None
            pq = None
            early_response = node_cancel(state, db)
    elif _is_cancel(user_message):
        intent = extract_slots(user_message, "cancel", ctx)
    elif state.get("pending_confirmation") and _is_confirm(user_message):
        intent = extract_slots(user_message, "confirm_order", ctx)
    elif state.get("cart") and re.fullmatch(r"\s*(?:order|checkout|place\s+order|confirm|confirm\s+order)\s*", user_message.lower()):
        intent = extract_slots(user_message, "confirm_order", ctx)
    elif pq and pq.get("type") in ("address", "confirm_address") and (
        _extract_address(user_message, current_address=state.get("current_address")) or _is_confirm(user_message)
    ):
        intent = extract_slots(user_message, "set_address", ctx)
    elif pq and pq.get("type") == "replace_cart" and _is_confirm(user_message):
        intent = extract_slots(user_message, "confirm_order", ctx)
    elif state.get("search_results") and _extract_result_index(user_message) is not None:
        intent = extract_slots(user_message, "select_result", ctx)
    elif (
        state.get("search_results")
        and re.fullmatch(r"\s*(?:select|choose|pick)\s*(?:an?\s+|the\s+)?(?:option|result|one)?\s*", user_message.lower())
    ):
        opts = state.get("search_results") or []
        if len(opts) >= 2:
            early_response = {
                "response_text": {
                    "hi-IN": f"कृपया 1 से {len(opts)} के बीच एक विकल्प चुनें।",
                    "mr-IN": f"कृपया 1 ते {len(opts)} मधील एक पर्याय निवडा.",
                    "en-IN": f"Which option would you like? Say option 1 to {len(opts)}.",
                }.get(lang, f"Which option would you like? Say option 1 to {len(opts)}."),
            }
        else:
            intent = IntentResult(intent="select_result", result_index=0)

    # ── Optional Tiered-Autonomy LLM Planner (behind USE_LLM_PLANNER=1 + real key) ──
    planner_trace: dict = {
        "trace_id": trace_id,
        "heard_text": original_text,
        "corrected_text": user_message,
        "nbest": [
            {
                "text": h,
                "confidence": (
                    alt_confidences[i]
                    if alt_confidences and i < len(alt_confidences)
                    else None
                ),
            }
            for i, h in enumerate(alternatives or [original_text])
        ],
        "asr_edits": asr_edits,
        "path": "rule_based",
        "routed_intent": None,
        "plan": None,
        "tool_calls": [],
        "policy_decision": None,
        "confirmation": None,
        "fallback_reason": None,
    }
    has_llm_key = bool(
        (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or os.getenv("GROQ_API_KEY") or "").strip()
    )
    if intent is None and early_response is None and os.getenv("USE_LLM_PLANNER", "0") == "1":
        if not has_llm_key:
            planner_trace["fallback_reason"] = "no_llm_key_configured"
        else:
            from app.agent.asr_corrector import get_catalog_index
            from app.agent.planner.planner_node import run_planner_turn

            planner_idx = get_catalog_index(db, context={"mode": state.get("mode", "food_order"), "dabba_repo": dabba_repo})
            policy_eval, p_trace_id, _lat_ms = run_planner_turn(
                corrected_text=user_message,
                original_text=original_text,
                state=state,
                catalog_index=planner_idx,
                alternatives=alternatives,
                alt_confidences=alt_confidences,
            )
            planner_trace["trace_id"] = p_trace_id
            state["pending_t2_confirmation"] = None

            if policy_eval is not None and policy_eval.accepted:
                planner_trace["path"] = "planner"
                planner_trace["policy_decision"] = policy_eval.reason
                planner_trace["tool_calls"] = [
                    {"tool": d.tool, "tier": d.tier.value, "decision": d.decision}
                    for d in policy_eval.decisions
                ]
                if policy_eval.confirmation_card:
                    planner_trace["confirmation"] = policy_eval.confirmation_card
                    state["pending_t2_confirmation"] = policy_eval.confirmation_card
                    if policy_eval.confirmation_card.get("tool") == "place_order":
                        state["pending_confirmation"] = True
                        state["confirmation_read_back"] = True
                    early_response = {"response_text": policy_eval.clarifying_question or "Please confirm."}
                elif policy_eval.clarifying_question and not policy_eval.decisions:
                    early_response = {"response_text": policy_eval.clarifying_question}
                elif policy_eval.decisions:
                    d0 = policy_eval.decisions[0]
                    a0 = d0.validated_args
                    planner_trace["plan"] = {"tool": d0.tool, "args": a0}
                    tool_to_intent = {
                        "search_menu": ("search", {"dish_name": a0.get("query"), "prefer_veg": a0.get("prefer_veg"), "budget_rupees": a0.get("budget_rupees")}),
                        "show_cart": ("read_cart", {}),
                        "add_item": ("add_to_cart", {"dish_name": a0.get("dish_name"), "quantity": a0.get("quantity", 1)}),
                        "remove_item": ("remove_item", {"dish_name": a0.get("dish_name")}),
                        "update_quantity": ("add_to_cart", {"dish_name": a0.get("dish_name"), "quantity": a0.get("quantity", 1)}),
                        "undo_cart": ("undo", {}),
                        "order_status": ("order_status", {}),
                        "set_address": ("set_address", {"address": a0.get("address_label")}),
                        "place_order": ("confirm_order", {"is_confirmation": True}),
                        "cancel_order": ("cancel", {"is_cancellation": True}),
                        "view_dabba_menu": ("view_menu", {}),
                        "check_credits": ("check_credits", {}),
                        "vote_menu": ("vote_menu", {"dish_name": a0.get("dish_name")}),
                        "set_drop_point": ("set_drop_point", {"address": a0.get("drop_point")}),
                        "subscribe_plan": ("subscribe_plan", {}),
                    }
                    mapped_intent, mapped_fields = tool_to_intent.get(d0.tool, ("unknown", {}))
                    mapped_result_index: Optional[int] = None
                    if d0.tool == "add_item" and state.get("search_results"):
                        target_dish = str(a0.get("dish_name") or "").strip().lower()
                        target_rest = str(a0.get("restaurant_name") or "").strip().lower()
                        for r_idx, r_item in enumerate(state.get("search_results") or []):
                            r_dish = str(r_item.get("dish") or "").strip().lower()
                            r_rest = str(r_item.get("restaurant") or "").strip().lower()
                            if target_dish and r_dish == target_dish and (not target_rest or r_rest == target_rest):
                                mapped_intent = "select_result"
                                mapped_result_index = r_idx
                                break
                    elif d0.tool == "update_quantity":
                        target_dish = str(a0.get("dish_name") or "").strip().lower()
                        target_qty = int(a0.get("quantity") or 1)
                        cur_item = next(
                            (c for c in (state.get("cart") or []) if str(c.get("dish_name") or "").strip().lower() == target_dish),
                            None,
                        )
                        if cur_item:
                            cur_qty = int(cur_item.get("quantity") or 1)
                            if target_qty <= 0:
                                mapped_intent = "remove_item"
                            elif target_qty < cur_qty:
                                mapped_intent = "remove_one"
                            elif target_qty > cur_qty:
                                mapped_intent = "add_to_cart"
                                mapped_fields = {**mapped_fields, "quantity": target_qty - cur_qty}
                    if mapped_intent != "unknown":
                        intent = IntentResult(
                            intent=mapped_intent,
                            dish_name=mapped_fields.get("dish_name"),
                            quantity=mapped_fields.get("quantity", 1),
                            address=mapped_fields.get("address"),
                            result_index=mapped_result_index,
                            prefer_veg=mapped_fields.get("prefer_veg"),
                            budget_rupees=mapped_fields.get("budget_rupees"),
                            is_confirmation=bool(mapped_fields.get("is_confirmation", False)),
                            is_cancellation=bool(mapped_fields.get("is_cancellation", False)),
                        )
            elif policy_eval is not None and policy_eval.clarifying_question:
                planner_trace["path"] = "planner"
                planner_trace["policy_decision"] = policy_eval.reason
                early_response = {"response_text": policy_eval.clarifying_question}
            else:
                planner_trace["fallback_reason"] = (
                    policy_eval.reason if policy_eval is not None else "planner_timeout_or_error"
                )

    # "add it" / "yes" accepts the option the assistant just offered
    results = state.get("search_results") or []
    if (
        intent is None
        and early_response is None
        and not state.get("pending_question")
        and not state.get("pending_confirmation")
        and state.get("mode", "food_order") == "food_order"
        and results
    ):
        said_add = _ADD_OFFERED_RE.match(user_message) is not None
        said_yes = (
            _is_confirm(user_message)
            and not _is_weak_confirm(user_message)
            and len(user_message.split()) <= 3
            and results[0].get("listing_id") not in [c["listing_id"] for c in state.get("cart", [])]
        )
        if said_add or said_yes:
            intent = IntentResult(intent="select_result", result_index=0)

    # 2. only an explicit yes places an order
    if state.get("pending_confirmation") and _is_weak_confirm(user_message):
        intent = None
        early_response = {
            "response_text": {
                "hi-IN": "ऑर्डर करने के लिए हाँ बोलें, या रद्द करने के लिए नहीं।",
                "mr-IN": "ऑर्डर करण्यासाठी होय म्हणा, किंवा रद्द करण्यासाठी नाही.",
            }.get(lang, "Say yes to place the order, or cancel to stop.")
        }

    if intent is None and early_response is None:
        from app.lang.normalize import normalize_code_mixed

        _DABBA_INTENTS = {
            "subscribe_plan",
            "check_credits",
            "view_menu",
            "vote_menu",
            "set_drop_point",
            "join_squad",
        }
        _FOOD_INTENTS = {
            "search",
            "add_to_cart",
            "add_more",
            "double_qty",
            "remove_item",
            "remove_one",
            "undo",
            "read_cart",
            "confirm_order",
            "set_address",
            "select_result",
            "list_options",
            "order_status",
            "vague_query",
        }

        cur_mode = state.get("mode", "food_order")
        normalized = normalize_code_mixed(user_message)
        try:
            route_result = (router or get_semantic_router()).route(normalized)
        except Exception as exc:  # no Postgres, or the embedding model is unavailable
            _router_logger.warning("semantic router unavailable, using rules: %s", exc)
            route_result = None

        if route_result is None:
            intent = extract_intent(user_message, ctx)
            allergy = intent.allergy_mentioned
        else:
            top_k = route_result.get("top_k")
            if top_k:
                if cur_mode == "food_order":
                    filtered_top_k = [(lbl, sc) for lbl, sc in top_k if lbl not in _DABBA_INTENTS]
                elif cur_mode == "dabba":
                    filtered_top_k = [(lbl, sc) for lbl, sc in top_k if lbl not in _FOOD_INTENTS]
                else:
                    filtered_top_k = top_k

                if filtered_top_k:
                    best_label = filtered_top_k[0][0]
                    best_score = float(filtered_top_k[0][1])
                    agreement = sum(1 for lbl, _ in filtered_top_k if lbl == best_label) / len(filtered_top_k)
                    confidence = float(best_score * agreement)
                else:
                    best_label = "unknown"
                    confidence = 0.0
            else:
                raw_intent = route_result.get("intent", "unknown")
                if (cur_mode == "food_order" and raw_intent in _DABBA_INTENTS) or (
                    cur_mode == "dabba" and raw_intent in _FOOD_INTENTS
                ):
                    best_label = "unknown"
                    confidence = 0.0
                else:
                    best_label = raw_intent
                    confidence = float(route_result.get("confidence", 0.0))
                filtered_top_k = []

            route_result["intent"] = best_label
            route_result["confidence"] = confidence
            route_result["top_k"] = filtered_top_k

            from app.agent.llm import _extract_dish as _rescue_dish

            rescued_dish = _rescue_dish(user_message) if cur_mode == "food_order" else None
            lower_msg = user_message.lower()
            is_short_food_fallback = (
                confidence < 0.60
                and cur_mode == "food_order"
                and (
                    rescued_dish is not None
                    or (
                        db is not None
                        and len(user_message.split()) <= 5
                        and not any(
                            w in lower_msg
                            for w in (
                                "undo", "cancel", "confirm", "address", "yes", "no", "cart", "hi", "hello",
                                "select", "option", "choose", "pick", "result",
                            )
                        )
                    )
                )
            )

            if is_short_food_fallback or (rescued_dish and confidence < 0.85):
                target_intent = (
                    "add_to_cart"
                    if re.search(r"\b(add|daal|dal|jod)\b", lower_msg)
                    and state.get("search_results")
                    else "search"
                )
                intent = extract_slots(user_message, target_intent, ctx)
                allergy = intent.allergy_mentioned
            elif confidence >= 0.85 or (
                confidence >= 0.60 and route_result.get("intent") == "vague_query"
            ):
                routed_intent = route_result["intent"]
                intent = extract_slots(user_message, routed_intent, ctx)
                allergy = intent.allergy_mentioned
            elif confidence >= 0.60:
                routed_intent = route_result["intent"]
                humanized = _humanize_intent(routed_intent, lang)
                early_response = {
                    "pending_question": {
                        "type": "confirm_intent",
                        "intent": routed_intent,
                        "original_query": user_message,
                    },
                    "response_text": {
                        "hi-IN": f"मुझे लगता है आप {humanized}। क्या मैंने सही समझा?",
                        "mr-IN": f"मला वाटतं तुम्हाला {humanized}. मी बरोबर समजलो का?",
                        "en-IN": f"I think you want to {humanized}. Did I get that right?",
                    }.get(lang, f"I think you want to {humanized}. Did I get that right?"),
                }
            else:
                chips = [_humanize_intent(lbl, lang) for lbl, _ in filtered_top_k[:2]]
                unique_chips = list(dict.fromkeys(chips))
                chips_str = " or ".join(unique_chips) if unique_chips else "search for a dish or check your cart"
                early_response = {
                    "clarification_chips": unique_chips,
                    "response_text": {
                        "hi-IN": f"पक्का नहीं समझ आया — क्या आप {chips_str} चाहते हैं?",
                        "mr-IN": f"नेमकं समजलं नाही — तुम्हाला {chips_str} का?",
                        "en-IN": f"I'm not sure — did you want to {chips_str}?",
                    }.get(lang, f"I'm not sure — did you want to {chips_str}?"),
                }

    if intent is not None:
        # 3. asking about another dish makes the earlier read-back stale
        if intent.dish_name and not intent.is_confirmation:
            state["pending_confirmation"] = False
            state["confirmation_read_back"] = False
        if intent.dish_name:
            state["current_dish"] = intent.dish_name
        if intent.quantity:
            state["current_quantity"] = intent.quantity
        if intent.address:
            state["current_address"] = intent.address
        if intent.platform_preference:
            state["current_platform"] = intent.platform_preference
        if intent.prefer_veg is not None:
            state["prefer_veg"] = intent.prefer_veg
        if intent.max_spice:
            state["max_spice"] = intent.max_spice
        if intent.budget_rupees is not None:
            state["budget_paise"] = int(intent.budget_rupees * 100)
        if intent.sort_by:
            state["sort_by"] = intent.sort_by

    # ── Step 2: route ─────────────────────────────────────────────────────────
    result_updates: dict = {}
    pq = state.get("pending_question")

    if early_response is not None:
        result_updates = early_response
    elif allergy:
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

    elif intent.intent == "vague_query":
        from app.pricing.recommender import RecommendationContext, recommend_dishes

        budget_paise = state.get("budget_paise")
        rec_res = recommend_dishes(
            db,
            RecommendationContext(
                session_id=state.get("session_id"),
                veg_only=bool(state.get("prefer_veg")),
                max_budget_rupees=round(budget_paise / 100, 2) if budget_paise else None,
                max_spice=state.get("max_spice"),
                craving_query=user_message,
                cart_dish_names=[str(c.get("dish_name", "")) for c in state.get("cart", [])],
                cart_listing_ids={int(c["listing_id"]) for c in state.get("cart", []) if c.get("listing_id")},
                limit=3,
            ),
        )
        picks = rec_res["items"]
        if picks:
            top = picks[0]
            lines = [
                f"{i + 1}. {p['dish']} ({p['restaurant']}) — ₹{round(p['grand_total'])} · {p['reason']}"
                for i, p in enumerate(picks)
            ]
            reply = {
                "hi-IN": (
                    f"अभी के लिए सबसे बढ़िया सुझाव:\n" + "\n".join(lines)
                    + "\nपहला, दूसरा बोलें या कोई डिश नाम बताएं।"
                ),
                "mr-IN": (
                    f"तुमच्यासाठी खास पर्याय:\n" + "\n".join(lines)
                    + "\nपहिला, दुसरा म्हणा किंवा डिश निवडा."
                ),
                "en-IN": (
                    f"Here are personalized picks for you ({rec_res['meal_slot']}):\n"
                    + "\n".join(lines)
                    + f"\nSay 'first' to add {top['dish']}, or tell me what you're craving."
                ),
            }.get(lang, f"Here are personalized picks for you:\n" + "\n".join(lines))
            result_updates = {
                "search_results": picks,
                "response_text": reply,
            }
        else:
            fallback_text = getattr(intent, "vague_suggestion", None) or "What type of dish would you like to try?"
            result_updates = {"response_text": fallback_text}

    elif intent.intent == "switch_to_dabba":
        result_updates = {
            "mode": "dabba",
            "response_text": "Switched to Campus Dabba mode. Ask to see weekly plans, menu, credits, or drop points.",
        }

    elif intent.intent == "switch_to_food":
        result_updates = {
            "mode": "food_order",
            "response_text": "Switched back to Food Order mode. What would you like to eat?",
        }

    elif intent.intent == "subscribe_plan":
        result_updates = node_dabba_plan_list(state, repo=dabba_repo)

    elif intent.intent == "view_menu":
        result_updates = node_dabba_menu_view(state, repo=dabba_repo)

    elif intent.intent == "vote_menu":
        result_updates = node_dabba_vote(state, item_key=getattr(intent, "vote_item_key", None), repo=dabba_repo)

    elif intent.intent == "check_credits":
        result_updates = node_dabba_credits(state, repo=dabba_repo)

    elif intent.intent == "set_drop_point":
        result_updates = node_dabba_drop_point(state, user_message, repo=dabba_repo)

    elif intent.intent == "join_squad":
        result_updates = node_dabba_squad(state, getattr(intent, "invite_code", None), repo=dabba_repo)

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
        if intent.intent == "select_result" and intent.result_index is None and len(results) >= 2:
            result_updates = {
                "response_text": {
                    "hi-IN": f"कृपया 1 से {len(results)} के बीच एक विकल्प चुनें।",
                    "mr-IN": f"कृपया 1 ते {len(results)} मधील एक पर्याय निवडा.",
                    "en-IN": f"Which option would you like? Say option 1 to {len(results)}.",
                }.get(lang, f"Which option would you like? Say option 1 to {len(results)}."),
            }
        else:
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
                search_updates = node_search(state, db, user_coords=user_coords)
                new_results = search_updates.get("search_results") or []
                matched_new_idx = next(
                    (i for i, r in enumerate(new_results) if dish_q in r.get("dish", "").lower()),
                    None,
                )
                if matched_new_idx is not None:
                    state["search_results"] = new_results
                    state["current_quantity"] = qty_to_add
                    add_updates = node_add_to_cart(state, db, result_index=matched_new_idx)
                    result_updates = {**search_updates, **add_updates}
                else:
                    result_updates = search_updates

    elif intent.intent == "set_quantity" and state.get("cart") and not intent.dish_name:
        result_updates = node_update_cart_quantity(state, db, intent.quantity or 1)

    elif intent.intent in ("search", "set_quantity", "add_to_cart") or intent.dish_name:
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
        if (
            state.get("current_dish")
            and not state.get("search_results")
            and not state.get("cart")
            and not state.get("pending_confirmation")
        ):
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
            if state.get("pending_confirmation"):
                result_updates["pending_confirmation"] = False
                result_updates["confirmation_read_back"] = False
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

    if planner_trace["routed_intent"] is None and intent is not None:
        planner_trace["routed_intent"] = intent.intent
    if planner_trace["path"] == "rule_based" and not planner_trace["tool_calls"] and intent is not None:
        tier_map = {
            "search": "T0", "read_cart": "T0", "order_status": "T0", "list_options": "T0",
            "view_menu": "T0", "check_credits": "T0", "vague_query": "T0",
            "add_to_cart": "T1", "add_more": "T1", "double_qty": "T1",
            "remove_item": "T1", "remove_one": "T1", "undo": "T1", "vote_menu": "T1",
            "confirm_order": "T2", "cancel": "T2", "set_address": "T2",
            "set_drop_point": "T2", "subscribe_plan": "T2",
        }
        r_tier = tier_map.get(intent.intent, "T0")
        planner_trace["tool_calls"] = [
            {"tool": intent.intent, "tier": r_tier, "decision": "execute"}
        ]
        planner_trace["policy_decision"] = "deterministic_rule_path"
    if state.get("pending_confirmation") and planner_trace["confirmation"] is None:
        planner_trace["confirmation"] = {
            "pending": True,
            "address": state.get("current_address"),
        }
    state["turn_trace"] = redact_pii(planner_trace)

    return ConversationState(**state)
