"""Chat endpoint — the main conversation turn handler."""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.graph import default_state, run_turn
from app.agent.state import ConversationState
from app.db.models import ConversationSession, SessionStatus
from app.db.session import get_db

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    session_id: str
    message: str
    # Demo knobs
    simulate_platform_down: Optional[str] = None   # "swiggy" | "zomato"


class CartItemOut(BaseModel):
    listing_id: int
    platform: str
    dish_name: str
    restaurant_name: str
    quantity: int
    grand_total_rupees: float
    breakdown: dict
    person_name: Optional[str] = None


class ChatResponse(BaseModel):
    session_id: str
    response_text: str
    search_results: list[dict]
    cart: list[CartItemOut]
    pending_confirmation: bool
    order_placed: bool
    order_id: Optional[int]
    state_snapshot: dict   # full state for frontend to track


@router.post("", response_model=ChatResponse)
def chat_turn(
    body: ChatRequest,
    db: Session = Depends(get_db),
) -> ChatResponse:
    # Load session
    db_session = db.get(ConversationSession, body.session_id)
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")
    if db_session.status == SessionStatus.cancelled:
        raise HTTPException(status_code=400, detail="Session is cancelled")

    # Rehydrate state
    if db_session.state_json:
        raw = json.loads(db_session.state_json)
        state = ConversationState(**raw)
    else:
        state = default_state(session_id=body.session_id, language=db_session.language)

    # Apply demo platform-down simulation.
    # _noop_ is a sentinel sent by the frontend purely to register a platform
    # as down — it must not reach the conversation agent.
    if body.simulate_platform_down:
        down = list(state.get("down_platforms", []))
        if body.simulate_platform_down not in down:
            down.append(body.simulate_platform_down)
        state = ConversationState(**{**state, "down_platforms": down})

    if body.message == "_noop_":
        # State already updated above; persist and return without running a turn.
        db_session.state_json = json.dumps(dict(state))
        db.commit()
        return ChatResponse(
            session_id=body.session_id,
            response_text="",
            search_results=state.get("search_results", []),
            cart=[
                CartItemOut(
                    listing_id=item["listing_id"],
                    platform=item["platform"],
                    dish_name=item["dish_name"],
                    restaurant_name=item["restaurant_name"],
                    quantity=item["quantity"],
                    grand_total_rupees=round(item["grand_total_paise"] / 100, 2),
                    breakdown=item["breakdown"],
                    person_name=item.get("person_name"),
                )
                for item in state.get("cart", [])
            ],
            pending_confirmation=state.get("pending_confirmation", False),
            order_placed=False,
            order_id=None,
            state_snapshot=dict(state),
        )

    # Run one conversation turn
    updated_state = run_turn(state, body.message, db)

    # Persist updated state
    db_session.state_json = json.dumps(dict(updated_state))
    if updated_state.get("order_placed"):
        db_session.status = SessionStatus.confirmed
    db.commit()

    # Build response
    cart_out = [
        CartItemOut(
            listing_id=item["listing_id"],
            platform=item["platform"],
            dish_name=item["dish_name"],
            restaurant_name=item["restaurant_name"],
            quantity=item["quantity"],
            grand_total_rupees=round(item["grand_total_paise"] / 100, 2),
            breakdown=item["breakdown"],
            person_name=item.get("person_name"),
        )
        for item in updated_state.get("cart", [])
    ]

    return ChatResponse(
        session_id=body.session_id,
        response_text=updated_state["response_text"],
        search_results=updated_state.get("search_results", []),
        cart=cart_out,
        pending_confirmation=updated_state.get("pending_confirmation", False),
        order_placed=updated_state.get("order_placed", False),
        order_id=updated_state.get("order_id"),
        state_snapshot=dict(updated_state),
    )
