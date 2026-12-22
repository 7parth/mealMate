"""Conversation state for the MealMate LangGraph agent.

The state is a plain TypedDict so LangGraph can checkpoint it as JSON.
All money is stored in paise inside the pricing engine; here we keep
rupee-formatted strings only for display.
"""

from __future__ import annotations

from typing import Annotated, Literal, Optional
from typing_extensions import TypedDict

from app.db.models import Platform, SpiceLevel


# ── Cart item (display layer) ──────────────────────────────────────────────────

class CartItemState(TypedDict):
    listing_id: int
    platform: str            # Platform.value
    dish_name: str
    restaurant_name: str
    quantity: int
    grand_total_paise: int
    breakdown: dict          # PriceBreakdown.to_rupees() snapshot
    person_name: Optional[str]


# ── Group member ───────────────────────────────────────────────────────────────

class GroupMemberState(TypedDict):
    person_name: str
    dish_name: Optional[str]
    quantity: int
    budget_rupees: Optional[float]


# ── Main conversation state ────────────────────────────────────────────────────

class ConversationState(TypedDict):
    session_id: str
    language: str                             # e.g. "en-IN"

    # Dialogue history (role, content pairs)
    messages: list[dict]

    # What we know so far
    current_dish: Optional[str]
    current_quantity: int
    current_address: Optional[str]
    current_platform: Optional[str]           # Platform.value or None
    prefer_veg: Optional[bool]
    max_spice: Optional[str]                  # SpiceLevel.value or None
    budget_paise: Optional[int]

    # Search results (up to 3 PriceBreakdown.to_rupees() dicts)
    search_results: list[dict]
    # Which platforms are marked as down for the demo
    down_platforms: list[str]

    # Cart
    cart: list[CartItemState]
    cart_history: list[list[CartItemState]]
    sort_by: str                              # "cheapest" | "fastest" | "rating"
    # True after the agent has read back the full cart and is awaiting "yes"
    pending_confirmation: bool
    # Prevents double-confirmation: cleared by any cart change
    confirmation_read_back: bool

    # Group ordering
    is_group_order: bool
    group_members: list[GroupMemberState]
    current_group_member_index: int

    # Silence / retry tracking
    unclear_count: int                        # consecutive unclear turns
    # Pending question awaiting an answer: {"type": "address"|"confirm"|"quantity", "resume_intent": str, ...}
    pending_question: Optional[dict]

    # Final response to send back to the user
    response_text: str
    # Whether the order was placed this turn
    order_placed: bool
    order_id: Optional[int]
    last_order_at: Optional[float]

    # Mode branch ("food_order" vs "dabba")
    mode: Literal["food_order", "dabba"]
    dabba_state: dict

    # ASR correction metadata (written by run_turn each turn)
    asr_original_text: Optional[str]
    asr_corrected_text: Optional[str]
    asr_edits: list[dict]

    # Observability trace for the turn (written by run_turn, returned to frontend)
    turn_trace: Optional[dict]

    # Pending Tier-2 LLM-planner confirmation card
    pending_t2_confirmation: Optional[dict]
