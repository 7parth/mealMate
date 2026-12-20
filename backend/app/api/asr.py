"""Server-side ASR transcription endpoint with scoped Whisper prompt biasing."""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.asr_corrector import get_catalog_index
from app.agent.asr_provider import build_whisper_bias_prompt, resolve_asr_provider
from app.db.models import ConversationSession
from app.db.session import get_db

router = APIRouter(prefix="/asr", tags=["asr"])


class AsrTranscribeResponse(BaseModel):
    transcript: str
    alternatives: list[str]
    language: str
    provider: str


@router.post("/transcribe", response_model=AsrTranscribeResponse)
async def transcribe_with_bias(
    file: UploadFile = File(...),
    session_id: Optional[str] = Form(default=None),
    language: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
) -> AsrTranscribeResponse:
    provider = resolve_asr_provider()
    if provider is None:
        raise HTTPException(
            status_code=503,
            detail="No server ASR key configured (GROQ_API_KEY or SARVAM_API_KEY); offline mode.",
        )

    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio upload")

    active_restaurant: Optional[str] = None
    cart_items: list[str] = []
    mode = "food_order"
    if session_id:
        sess = db.get(ConversationSession, session_id)
        if sess and sess.state_json:
            try:
                st = json.loads(sess.state_json)
                mode = st.get("mode", "food_order")
                cart = st.get("cart") or []
                cart_items = [str(c.get("dish_name") or "") for c in cart if c.get("dish_name")]
                if cart:
                    active_restaurant = str(cart[0].get("restaurant_name") or "") or None
            except Exception:
                pass

    idx = get_catalog_index(db, context={"mode": mode})
    catalog_names = [e.display for e in idx.entries[:60]] if idx else []
    prompt = build_whisper_bias_prompt(
        catalog_names=catalog_names,
        active_restaurant=active_restaurant,
        cart_items=cart_items,
    )

    try:
        res = provider.transcribe(
            audio_bytes=audio_bytes,
            filename=file.filename or "audio.webm",
            language=language,
            bias_prompt=prompt,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"ASR provider error: {exc}")

    return AsrTranscribeResponse(
        transcript=res.transcript,
        alternatives=res.alternatives,
        language=res.language,
        provider=res.provider,
    )
