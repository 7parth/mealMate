"""Sarvam AI endpoints — STT (Saaras v4) and TTS (Bulbul v4 Flash).

POST /sarvam/transcribe
  Accepts a multipart audio file, returns {transcript, language_code}.

POST /sarvam/speak
  Accepts {text, language_code, speaker?}, returns audio/wav.

Both endpoints require SARVAM_API_KEY in the environment.
"""

from __future__ import annotations

import base64
import hashlib
import io
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sarvamai import SarvamAI

from app.config import settings

router = APIRouter(prefix="/sarvam", tags=["sarvam"])

# In-memory cache of synthesized WAV bytes keyed by hash of (text, language, speaker, pace)
_TTS_CACHE: dict[str, bytes] = {}
_TTS_CACHE_MAX = 100


def _client() -> SarvamAI:
    if not settings.sarvam_api_key:
        raise HTTPException(status_code=503, detail="SARVAM_API_KEY is not configured.")
    return SarvamAI(api_subscription_key=settings.sarvam_api_key)


# ── Speaker map per language ──────────────────────────────────────────────────
# Default Bulbul v4 Flash speakers for the three app languages.
_DEFAULT_SPEAKER: dict[str, str] = {
    "en-IN": "simran_en_customer",
    "hi-IN": "ritu_hi_customer",
    "mr-IN": "ritu_mr_insurance",
}


# ── STT ───────────────────────────────────────────────────────────────────────

class TranscribeResponse(BaseModel):
    transcript: str
    language_code: str


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe(
    file: UploadFile = File(..., description="Audio file (wav/mp3/webm/ogg, ≤30 s)"),
    language_code: Optional[str] = Form(default=None, description="BCP-47 code or omit for auto-detect"),
) -> TranscribeResponse:
    """
    Transcribe speech using Saaras v4.

    language_code: pass the app's current locale (en-IN / hi-IN / mr-IN) or
    omit to let Saaras auto-detect. Mode is 'codemix' when a locale is given
    so Hinglish/Marathlish mixed speech is handled naturally.
    """
    client = _client()
    audio_bytes = await file.read()
    audio_io = io.BytesIO(audio_bytes)
    audio_io.name = file.filename or "audio.wav"

    kwargs: dict = {
        "file": audio_io,
        "model": "saaras:v4",
        "mode": "codemix" if language_code else "transcribe",
    }
    if language_code:
        kwargs["language_code"] = language_code

    # Food-ordering keyterms help Saaras recognise dish names correctly.
    kwargs["keyterms"] = [
        "masala dosa", "butter chicken", "biryani", "naan", "paneer",
        "Swiggy", "Zomato", "MealMate",
    ]

    try:
        resp = client.speech_to_text.transcribe(**kwargs)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Sarvam STT error: {e}")

    return TranscribeResponse(
        transcript=resp.transcript or "",
        language_code=getattr(resp, "language_code", language_code or "en-IN"),
    )


# ── TTS ───────────────────────────────────────────────────────────────────────

class SpeakRequest(BaseModel):
    text: str
    language_code: str = "en-IN"
    speaker: Optional[str] = None   # defaults to per-language speaker above
    pace: float = 1.0


@router.post("/speak")
async def speak(body: SpeakRequest) -> Response:
    """
    Synthesise speech using Bulbul v4 Flash.

    Returns raw WAV audio (audio/wav). The frontend fetches this and plays
    it via the Web Audio API, replacing browser speechSynthesis.
    """
    client = _client()

    speaker = body.speaker or _DEFAULT_SPEAKER.get(body.language_code, "simran_en_customer")

    # Bulbul has a 2500-char limit per request; truncate gracefully.
    text = body.text[:2490]

    cache_key = hashlib.sha256(
        f"{text}|{body.language_code}|{speaker}|{body.pace}".encode("utf-8")
    ).hexdigest()
    if cache_key in _TTS_CACHE:
        return Response(content=_TTS_CACHE[cache_key], media_type="audio/wav")

    try:
        resp = client.text_to_speech.convert(
            text=text,
            language_code=body.language_code,
            model="bulbul:v4-flash",
            speaker=speaker,
            pace=body.pace,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Sarvam TTS error: {e}")

    # SDK returns base64-encoded WAV in resp.audios[0]
    audio_bytes = base64.b64decode(resp.audios[0])
    if len(_TTS_CACHE) >= _TTS_CACHE_MAX:
        _TTS_CACHE.pop(next(iter(_TTS_CACHE)))
    _TTS_CACHE[cache_key] = audio_bytes
    return Response(content=audio_bytes, media_type="audio/wav")
