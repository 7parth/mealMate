"""Server-side ASR transcription & dev-only local audio logging."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import time
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent.asr_corrector import get_catalog_index
from app.agent.asr_provider import build_whisper_bias_prompt, resolve_asr_provider
from app.db.models import ConversationSession
from app.db.session import get_db

router = APIRouter(prefix="/asr", tags=["asr"])

_RECORDINGS_DIR = (Path(__file__).resolve().parents[1] / "agent" / "eval" / "local_recordings").resolve()
_SAFE_SAMPLE_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_LOCALHOST_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


def _require_dev_audio_log(request: Request) -> None:
    """Fail closed: enabled ONLY when ENABLE_DEV_AUDIO_LOG=1 AND client is localhost."""
    if os.getenv("ENABLE_DEV_AUDIO_LOG", "0") != "1":
        raise HTTPException(status_code=403, detail="Dev audio logging is disabled.")
    client_host = request.client.host if request.client else ""
    if client_host not in _LOCALHOST_HOSTS:
        raise HTTPException(status_code=403, detail="Dev audio logging is restricted to localhost.")


def _safe_recording_path(sample_id: str, ext: str = ".webm") -> Path:
    if not _SAFE_SAMPLE_ID_RE.match(sample_id or ""):
        raise HTTPException(status_code=400, detail="Invalid sample_id")
    candidate = (_RECORDINGS_DIR / f"{sample_id}{ext}").resolve()
    if not candidate.is_relative_to(_RECORDINGS_DIR):
        raise HTTPException(status_code=400, detail="Invalid sample_id path")
    return candidate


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
    provider_name: Optional[str] = Form(default=None, alias="provider"),
    db: Session = Depends(get_db),
) -> AsrTranscribeResponse:
    provider = resolve_asr_provider(preferred=provider_name)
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


class AsrLogLabelUpdate(BaseModel):
    true_transcript: str
    speaker_id: Optional[str] = None
    noise_env: Optional[str] = None


@router.post("/log")
async def log_dev_audio_sample(
    request: Request,
    file: Optional[UploadFile] = File(default=None),
    alternatives_json: str = Form(default="[]"),
    confidences_json: str = Form(default="[]"),
    corrected_text: str = Form(default=""),
    true_transcript: str = Form(default=""),
    language: str = Form(default="en-IN"),
    speaker_id: str = Form(default="anon_1"),
    noise_env: str = Form(default="quiet"),
) -> dict:
    """Dev-only local recording logger (fail-closed; localhost + ENABLE_DEV_AUDIO_LOG=1)."""
    _require_dev_audio_log(request)

    _RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    sample_id = f"rec_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    audio_rel = None
    if file is not None:
        audio_bytes = await file.read()
        if audio_bytes:
            audio_path = _safe_recording_path(sample_id, ".webm")
            audio_path.write_bytes(audio_bytes)
            audio_rel = audio_path.name

    try:
        alternatives = json.loads(alternatives_json)
    except Exception:
        alternatives = []
    try:
        confidences = json.loads(confidences_json)
    except Exception:
        confidences = []

    record = {
        "id": sample_id,
        "timestamp": int(time.time()),
        "audio_file": audio_rel,
        "language": language,
        "speaker_id": speaker_id,
        "noise_env": noise_env,
        "alternatives": alternatives,
        "confidences": confidences,
        "asr_text": alternatives[0] if alternatives else "",
        "corrected_text": corrected_text,
        "true_transcript": true_transcript,
    }
    manifest = _RECORDINGS_DIR / "recordings.jsonl"
    with manifest.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    return {"saved": True, "id": sample_id, "audio_file": audio_rel}


@router.get("/logs")
def list_dev_audio_samples(request: Request) -> dict:
    """List locally logged dev audio samples."""
    _require_dev_audio_log(request)
    manifest = _RECORDINGS_DIR / "recordings.jsonl"
    if not manifest.exists():
        return {"count": 0, "items": []}
    items = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {"count": len(items), "items": items}


@router.patch("/logs/{sample_id}")
def label_dev_audio_sample(sample_id: str, body: AsrLogLabelUpdate, request: Request) -> dict:
    """Update ground-truth transcript and metadata for a logged recording."""
    _require_dev_audio_log(request)
    _safe_recording_path(sample_id, ".webm")
    manifest = _RECORDINGS_DIR / "recordings.jsonl"
    if not manifest.exists():
        raise HTTPException(status_code=404, detail="No recordings found")
    rows = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines() if line.strip()]
    updated = False
    for r in rows:
        if r.get("id") == sample_id:
            r["true_transcript"] = body.true_transcript
            if body.speaker_id:
                r["speaker_id"] = body.speaker_id
            if body.noise_env:
                r["noise_env"] = body.noise_env
            updated = True
            break
    if not updated:
        raise HTTPException(status_code=404, detail="Sample not found")
    with manifest.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return {"updated": True, "id": sample_id}
