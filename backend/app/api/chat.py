"""Chat endpoint — the main conversation turn handler."""

from __future__ import annotations

import json
import time
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.graph import default_state, run_turn
from app.agent.state import ConversationState
from app.db.models import ConversationSession, SessionStatus
from app.db.session import get_db
from app.logging_utils import log_action

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str
    alternatives: Optional[list[str]] = None
    alt_confidences: Optional[list[float]] = None
    skip_asr_correction: bool = False
    language: Optional[str] = None
    # Demo knobs
    simulate_platform_down: Optional[str] = None   # "swiggy"
    # Browser geolocation — used for distance ranking only, never persisted
    lat: Optional[float] = None
    lng: Optional[float] = None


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
    lang: str = "en-IN"
    response_text: str
    search_results: list[dict]
    cart: list[CartItemOut]
    pending_confirmation: bool
    order_placed: bool
    order_id: Optional[int]
    original_text: Optional[str] = None
    corrected_text: Optional[str] = None
    edits: list[dict] = []
    trace: Optional[dict] = None
    state_snapshot: dict   # full state for frontend to track


@router.post("", response_model=ChatResponse)
def chat_turn(
    body: ChatRequest,
    db: Session = Depends(get_db),
) -> ChatResponse:
    # Auto-create a session when session_id is omitted (useful for one-shot API checks)
    sid = body.session_id
    if not sid:
        sid = str(uuid.uuid4())
        lang = body.language or "en-IN"
        init_state = default_state(session_id=sid, language=lang)
        db_session = ConversationSession(
            id=sid,
            language=lang,
            status=SessionStatus.active,
            state_json=json.dumps(init_state),
        )
        db.add(db_session)
        db.commit()
    else:
        db_session = db.get(ConversationSession, sid)
        if not db_session:
            raise HTTPException(status_code=404, detail="Session not found")
        if db_session.status == SessionStatus.cancelled:
            raise HTTPException(status_code=400, detail="Session is cancelled")

    # Rehydrate state (merge with default_state so new keys never KeyError)
    if db_session.state_json:
        raw = json.loads(db_session.state_json)
        base = dict(default_state(session_id=sid, language=body.language or db_session.language))
        base.update(raw)
        state = ConversationState(**base)
    else:
        state = default_state(session_id=sid, language=body.language or db_session.language)

    if body.language and body.language in ("en-IN", "hi-IN", "mr-IN"):
        state = ConversationState(**{**state, "language": body.language})

    # Apply demo platform-down simulation.
    # _noop_ is a sentinel sent by the frontend purely to register a platform
    # as down — it must not reach the conversation agent.
    if body.simulate_platform_down:
        down = list(state.get("down_platforms", []))
        if body.simulate_platform_down not in down:
            down.append(body.simulate_platform_down)
        state = ConversationState(**{**state, "down_platforms": down})

    if body.message == "_noop_":
        db_session.state_json = json.dumps(dict(state))
        db.commit()
        return ChatResponse(
            session_id=sid,
            lang=state.get("language", "en-IN"),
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

    # Run one conversation turn — pass coords in memory only for distance ranking
    t0 = time.perf_counter()
    log_action(
        "chat",
        "turn_start",
        session_id=sid,
        lang=state.get("language", "en-IN"),
        mode=state.get("mode", "food_order"),
        message=body.message,
        skip_asr_correction=body.skip_asr_correction,
    )
    coords = (body.lat, body.lng) if body.lat is not None and body.lng is not None else None
    updated_state = run_turn(
        state,
        body.message,
        db,
        user_coords=coords,
        alternatives=body.alternatives,
        alt_confidences=body.alt_confidences,
        skip_asr_correction=body.skip_asr_correction,
    )
    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    trace = updated_state.get("turn_trace") or {}
    log_action(
        "chat",
        "turn_done",
        session_id=sid,
        trace_id=trace.get("trace_id"),
        path=trace.get("path"),
        intent=trace.get("routed_intent"),
        plan=(trace.get("plan") or {}).get("tool") if isinstance(trace.get("plan"), dict) else None,
        cart_count=len(updated_state.get("cart", [])),
        pending_confirmation=bool(updated_state.get("pending_confirmation")),
        order_placed=bool(updated_state.get("order_placed")),
        duration_ms=duration_ms,
    )

    # Persist updated state (no coordinates stored)
    db_session.state_json = json.dumps(dict(updated_state))
    if updated_state.get("order_placed"):
        db_session.status = SessionStatus.confirmed
    db.commit()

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
        session_id=sid,
        lang=updated_state.get("language", "en-IN"),
        response_text=updated_state["response_text"],
        search_results=updated_state.get("search_results", []),
        cart=cart_out,
        pending_confirmation=updated_state.get("pending_confirmation", False),
        order_placed=updated_state.get("order_placed", False),
        order_id=updated_state.get("order_id"),
        original_text=updated_state.get("asr_original_text"),
        corrected_text=updated_state.get("asr_corrected_text"),
        edits=updated_state.get("asr_edits", []),
        trace=updated_state.get("turn_trace"),
        state_snapshot=dict(updated_state),
    )
