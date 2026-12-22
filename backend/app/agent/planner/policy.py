"""Deterministic Policy Node for Tiered-Autonomy Tool Execution.

Never calls an LLM. Validates schemas, grounds entities against the active
catalog, enforces T0/T1/T2 autonomy rules, checks cart/order/rate limits,
and applies a per-turn circuit breaker.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import time
from typing import Any, Literal, Optional

from pydantic import ValidationError

from app.agent.asr_corrector import CatalogPhoneticIndex
from app.agent.planner.tools import PlannedToolCall, PlannerOutput, RiskTier, TOOL_REGISTRY


MAX_TOOLS_PER_TURN = 3
MAX_CART_ITEMS = 15
MAX_QTY_PER_ITEM = 10
MAX_ORDER_PAISE = 500_000  # Rs 5,000
MAX_TURNS_PER_MIN = 30

KNOWN_ADDRESS_LABELS = frozenset({"home", "office", "hostel"})

# In-memory per-session sliding-window rate limiter
_SESSION_TIMESTAMPS: dict[str, deque[float]] = {}


def check_rate_limit(session_id: str, max_per_min: int = MAX_TURNS_PER_MIN) -> bool:
    now = time.monotonic()
    q = _SESSION_TIMESTAMPS.setdefault(session_id or "default", deque())
    while q and (now - q[0]) > 60.0:
        q.popleft()
    if len(q) >= max_per_min:
        return False
    q.append(now)
    return True


def reset_rate_limits() -> None:
    _SESSION_TIMESTAMPS.clear()


@dataclass
class PolicyStepDecision:
    tool: str
    tier: RiskTier
    decision: Literal["execute", "execute_with_undo", "require_confirmation", "clarify", "reject"]
    validated_args: dict[str, Any] = field(default_factory=dict)
    reason: str = ""
    clarifying_question: Optional[str] = None
    confirmation_card: Optional[dict[str, Any]] = None


@dataclass
class PolicyEvaluation:
    accepted: bool
    decisions: list[PolicyStepDecision] = field(default_factory=list)
    clarifying_question: Optional[str] = None
    confirmation_card: Optional[dict[str, Any]] = None
    circuit_broken: bool = False
    reason: str = ""


def build_t2_confirmation_card(
    tool: str,
    args: dict[str, Any],
    state: dict[str, Any],
) -> dict[str, Any]:
    """Build a deterministic T2 confirmation card with voice read-back text."""
    cart = state.get("cart") or []
    total_paise = sum(int(item.get("grand_total_paise", 0)) for item in cart)
    address = (
        args.get("drop_point")
        or args.get("address_label")
        or state.get("current_address")
        or "your saved address"
    )
    items_summary = ", ".join(
        f"{item.get('quantity', 1)}x {item.get('dish_name', 'item')}" for item in cart
    ) or "your selected plan"

    if tool == "place_order":
        readback = (
            f"Demo order: {items_summary}. Total: ₹{total_paise / 100:.0f}. "
            f"Deliver to {address}. Say confirm or tap Confirm to place this demo order."
        )
    elif tool == "cancel_order":
        readback = "Are you sure you want to cancel your current order? Say confirm to proceed."
    elif tool == "set_drop_point":
        readback = f"Set campus drop point to {address}? Say confirm to update."
    elif tool == "set_address":
        readback = f"Change delivery address to {address}? Say confirm to update."
    elif tool == "subscribe_plan":
        readback = f"Start Campus Dabba subscription for {address}? Say confirm to activate."
    else:
        readback = f"Confirm action {tool}? Say confirm to proceed."

    return {
        "tool": tool,
        "args": args,
        "items": [
            {
                "dish_name": item.get("dish_name"),
                "quantity": item.get("quantity", 1),
                "total_paise": item.get("grand_total_paise", 0),
            }
            for item in cart
        ],
        "total_paise": total_paise,
        "address": address,
        "read_back_text": readback,
    }


def _ground_entity(
    value: str,
    catalog_index: Optional[CatalogPhoneticIndex],
    allowed_sources: Optional[set[str]] = None,
) -> tuple[bool, Optional[str]]:
    """Ground an entity string against the active catalog index."""
    if catalog_index is None or not catalog_index.entries:
        return False, None
    norm = value.strip().lower()
    if norm in catalog_index.exact_phrases:
        if allowed_sources:
            matched = next(
                (e for e in catalog_index.entries if e.phrase == norm and e.source in allowed_sources),
                None,
            )
            return (matched is not None), (matched.phrase if matched else None)
        return True, norm

    cands = catalog_index.retrieve_candidates(norm)
    if allowed_sources:
        cands = [c for c in cands if c.source in allowed_sources]
    if not cands:
        return False, None

    # Use CatalogPhoneticIndex.correct_text to check if the entity grounds above layered gate
    corrected, edits = catalog_index.correct_text_with_details(norm)
    if edits:
        target = edits[0]["to"]
        if not allowed_sources or any(
            e.phrase == target and e.source in allowed_sources for e in catalog_index.entries
        ):
            return True, target
    if corrected in catalog_index.exact_phrases:
        if not allowed_sources or any(
            e.phrase == corrected and e.source in allowed_sources for e in catalog_index.entries
        ):
            return True, corrected
    return False, None


def evaluate_plan(
    plan: PlannerOutput,
    state: dict[str, Any],
    catalog_index: Optional[CatalogPhoneticIndex],
    explicit_user_confirm: bool = False,
    session_id: str = "default",
    enforce_rate_limit: bool = True,
) -> PolicyEvaluation:
    """Deterministically validate, ground, and gate every planned tool call."""
    if enforce_rate_limit and not check_rate_limit(session_id):
        return PolicyEvaluation(
            accepted=False,
            reason="rate_limit_exceeded",
            clarifying_question="Too many requests in a short time. Please wait a moment and try again.",
        )

    if plan.clarifying_question and not plan.tool_calls:
        return PolicyEvaluation(
            accepted=True,
            clarifying_question=plan.clarifying_question,
            reason="planner_clarification",
        )

    if not plan.tool_calls:
        return PolicyEvaluation(accepted=False, reason="empty_plan")

    # Circuit breaker: halt if plan exceeds per-turn tool limit
    if len(plan.tool_calls) > MAX_TOOLS_PER_TURN:
        return PolicyEvaluation(
            accepted=False,
            circuit_broken=True,
            reason="circuit_breaker_max_tools_exceeded",
            clarifying_question="That request involves too many steps at once. Please break it into smaller steps.",
        )

    cart = state.get("cart") or []
    current_cart_qty = sum(int(item.get("quantity", 1)) for item in cart)
    current_cart_paise = sum(int(item.get("grand_total_paise", 0)) for item in cart)

    decisions: list[PolicyStepDecision] = []

    for call in plan.tool_calls:
        spec = TOOL_REGISTRY.get(call.tool)
        if spec is None:
            return PolicyEvaluation(
                accepted=False,
                reason=f"unknown_tool:{call.tool}",
            )
        tier, schema_cls = spec

        try:
            validated = schema_cls(**(call.args or {}))
        except ValidationError as exc:
            return PolicyEvaluation(
                accepted=False,
                reason=f"invalid_args:{call.tool}:{exc.error_count()}",
            )

        args_dict = validated.model_dump()

        # Entity grounding checks
        if call.tool in ("add_item", "remove_item", "update_quantity", "vote_menu"):
            raw_dish = args_dict["dish_name"]
            ok, grounded_dish = _ground_entity(raw_dish, catalog_index)
            if not ok or not grounded_dish:
                norm_raw = raw_dish.strip().lower()
                in_results = next(
                    (
                        str(r.get("dish") or "").strip().lower()
                        for r in (state.get("search_results") or [])
                        if str(r.get("dish") or "").strip().lower() == norm_raw
                    ),
                    None,
                )
                in_cart = next(
                    (
                        str(c.get("dish_name") or "").strip().lower()
                        for c in cart
                        if str(c.get("dish_name") or "").strip().lower() == norm_raw
                    ),
                    None,
                )
                grounded_dish = in_results or in_cart
                ok = grounded_dish is not None
            if not ok or not grounded_dish:
                return PolicyEvaluation(
                    accepted=False,
                    reason=f"ungrounded_dish:{args_dict['dish_name']}",
                    clarifying_question=(
                        f"I couldn't match '{args_dict['dish_name']}' to the active menu. "
                        "Which dish from the menu would you like?"
                    ),
                )
            args_dict["dish_name"] = grounded_dish

        elif call.tool == "set_drop_point":
            ok, grounded_dp = _ground_entity(
                args_dict["drop_point"], catalog_index, allowed_sources={"drop_point"}
            )
            if not ok or not grounded_dp:
                return PolicyEvaluation(
                    accepted=False,
                    reason=f"ungrounded_drop_point:{args_dict['drop_point']}",
                    clarifying_question=(
                        f"I couldn't find drop point '{args_dict['drop_point']}'. "
                        "Please pick a campus drop point like Hostel Gate 2 or Library Block."
                    ),
                )
            args_dict["drop_point"] = grounded_dp

        elif call.tool == "set_address":
            lbl = args_dict["address_label"].strip().lower()
            if lbl not in KNOWN_ADDRESS_LABELS:
                return PolicyEvaluation(
                    accepted=False,
                    reason=f"ungrounded_address:{args_dict['address_label']}",
                    clarifying_question="Please choose a saved address: Home, Office, or Hostel.",
                )
            args_dict["address_label"] = lbl

        # Cart & order value limits
        if call.tool in ("add_item", "update_quantity"):
            qty = int(args_dict.get("quantity", 1))
            if qty > MAX_QTY_PER_ITEM:
                return PolicyEvaluation(
                    accepted=False,
                    reason="max_qty_exceeded",
                    clarifying_question=f"You can order at most {MAX_QTY_PER_ITEM} of one item.",
                )
            if call.tool == "add_item" and (current_cart_qty + qty) > MAX_CART_ITEMS:
                return PolicyEvaluation(
                    accepted=False,
                    reason="max_cart_items_exceeded",
                    clarifying_question=f"Cart limit is {MAX_CART_ITEMS} items total.",
                )

        if call.tool == "place_order" and current_cart_paise > MAX_ORDER_PAISE:
            return PolicyEvaluation(
                accepted=False,
                reason="max_order_value_exceeded",
                clarifying_question=f"Demo order limit is ₹{MAX_ORDER_PAISE // 100}.",
            )

        # Tiered autonomy gate
        if tier == RiskTier.T0:
            decisions.append(
                PolicyStepDecision(
                    tool=call.tool,
                    tier=tier,
                    decision="execute",
                    validated_args=args_dict,
                )
            )
        elif tier == RiskTier.T1:
            decisions.append(
                PolicyStepDecision(
                    tool=call.tool,
                    tier=tier,
                    decision="execute_with_undo",
                    validated_args=args_dict,
                )
            )
        else:
            # T2: NEVER trust LLM-supplied confirm=True; require deterministic explicit_user_confirm
            if not explicit_user_confirm:
                card = build_t2_confirmation_card(call.tool, args_dict, state)
                return PolicyEvaluation(
                    accepted=True,
                    decisions=[
                        PolicyStepDecision(
                            tool=call.tool,
                            tier=tier,
                            decision="require_confirmation",
                            validated_args=args_dict,
                            confirmation_card=card,
                        )
                    ],
                    confirmation_card=card,
                    clarifying_question=card["read_back_text"],
                    reason="t2_requires_explicit_confirmation",
                )
            decisions.append(
                PolicyStepDecision(
                    tool=call.tool,
                    tier=tier,
                    decision="execute",
                    validated_args=args_dict,
                )
            )

    return PolicyEvaluation(accepted=True, decisions=decisions, reason="policy_approved")
