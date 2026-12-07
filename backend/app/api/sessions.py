"""Session management endpoints."""

from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.graph import default_state
from app.agent.state import ConversationState
from app.db.models import ConversationSession, SessionStatus
from app.db.session import get_db

router = APIRouter(prefix="/sessions", tags=["sessions"])


class CreateSessionRequest(BaseModel):
    language: str = "en-IN"


class UpdateLanguageRequest(BaseModel):
    language: str


class SessionResponse(BaseModel):
    session_id: str
    language: str
    status: str


@router.post("", response_model=SessionResponse)
def create_session(
    body: CreateSessionRequest,
    db: Session = Depends(get_db),
) -> SessionResponse:
    session_id = str(uuid.uuid4())
    state = default_state(session_id=session_id, language=body.language)

    db_session = ConversationSession(
        id=session_id,
        language=body.language,
        status=SessionStatus.active,
        state_json=json.dumps(state),
    )
    db.add(db_session)
    db.commit()

    return SessionResponse(
        session_id=session_id,
        language=body.language,
        status="active",
    )


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(
    session_id: str,
    db: Session = Depends(get_db),
) -> SessionResponse:
    s = db.get(ConversationSession, session_id)
    if not s:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionResponse(
        session_id=s.id,
        language=s.language,
        status=s.status.value,
    )


@router.patch("/{session_id}/language")
def update_session_language(
    session_id: str,
    body: UpdateLanguageRequest,
    db: Session = Depends(get_db),
) -> dict:
    session = db.get(ConversationSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    session.language = body.language
    db.commit()
    return {"session_id": session_id, "language": body.language}


@router.delete("/{session_id}")
def cancel_session(
    session_id: str,
    db: Session = Depends(get_db),
) -> dict:
    s = db.get(ConversationSession, session_id)
    if not s:
        raise HTTPException(status_code=404, detail="Session not found")
    s.status = SessionStatus.cancelled
    db.commit()
    return {"cancelled": True}
