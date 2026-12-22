"""Unified ASR Provider Interface & Scoped Whisper Prompt Biasing (Phase 5).

Keeps speech recognition behind one `AsrProvider` interface so Groq Whisper,
Sarvam Saaras v4, or another Indic-native recognizer can be swapped cleanly.

Groq Whisper prompt biasing follows Groq docs (`client.audio.transcriptions.create`
with `prompt` hard-capped to <= 224 tokens), written as a natural spoken-style
sentence with the most relevant names placed LAST.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import io
import os
from typing import Optional


WHISPER_PROMPT_MAX_TOKENS = 224


@dataclass
class AsrResult:
    transcript: str
    alternatives: list[str] = field(default_factory=list)
    language: str = "en-IN"
    provider: str = "unknown"


def _estimate_tokens(text: str) -> int:
    # Conservative subword token estimate (~1.35 tokens per whitespace word)
    words = len((text or "").split())
    return int(words * 1.35) + 2


def build_whisper_bias_prompt(
    catalog_names: list[str],
    active_restaurant: Optional[str] = None,
    cart_items: Optional[list[str]] = None,
    recent_terms: Optional[list[str]] = None,
    max_tokens: int = WHISPER_PROMPT_MAX_TOKENS,
) -> str:
    """Build a spoken-style Whisper biasing prompt with most relevant items LAST.

    Hard-capped to `max_tokens` (224 tokens per Groq Whisper API limit).
    """
    prioritized_tail: list[str] = []
    seen: set[str] = set()

    def _push(name: str) -> None:
        cleaned = (name or "").strip()
        low = cleaned.lower()
        if cleaned and low not in seen:
            seen.add(low)
            prioritized_tail.append(cleaned)

    # Lowest priority first (so highest priority ends up LAST in the prompt)
    for item in catalog_names:
        _push(item)
    for term in (recent_terms or []):
        _push(term)
    for c_item in (cart_items or []):
        _push(c_item)
    if active_restaurant:
        _push(active_restaurant)

    if not prioritized_tail:
        return "I would like to order Indian food and check my meal plan."

    prefix = "I want to order food such as "
    suffix = "."
    # Keep adding from the end (most relevant) backwards until hitting token budget
    chosen_rev: list[str] = []
    for name in reversed(prioritized_tail):
        candidate_list = [name] + list(reversed(chosen_rev))
        body = ", ".join(candidate_list[:-1]) + (" and " + candidate_list[-1] if len(candidate_list) > 1 else candidate_list[0])
        full = f"{prefix}{body}{suffix}"
        if _estimate_tokens(full) > max_tokens:
            break
        chosen_rev.append(name)

    if not chosen_rev:
        return "I would like to order Indian food."
    ordered = list(reversed(chosen_rev))
    if len(ordered) == 1:
        return f"{prefix}{ordered[0]}{suffix}"
    return f"{prefix}{', '.join(ordered[:-1])} and {ordered[-1]}{suffix}"


class AsrProvider(ABC):
    name: str = "base"

    @abstractmethod
    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
        language: Optional[str] = None,
        bias_prompt: Optional[str] = None,
    ) -> AsrResult:
        """Transcribe audio bytes into text + optional N-best alternatives."""


class GroqWhisperAsrProvider(AsrProvider):
    name = "groq_whisper"

    def __init__(self, api_key: Optional[str] = None) -> None:
        self._api_key = (api_key or os.getenv("GROQ_API_KEY") or "").strip()

    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
        language: Optional[str] = None,
        bias_prompt: Optional[str] = None,
    ) -> AsrResult:
        if not self._api_key:
            raise RuntimeError("GROQ_API_KEY is not set")

        from groq import Groq

        client = Groq(api_key=self._api_key, timeout=12.0)
        lang_short = (language or "en-IN").split("-")[0].lower()
        if lang_short not in ("en", "hi", "mr"):
            lang_short = "en"

        use_nbest = os.getenv("USE_WHISPER_NBEST", "0") == "1"
        temps = (0.0, 0.2, 0.4) if use_nbest else (0.0,)
        hyps: list[str] = []

        for temp in temps:
            buf = io.BytesIO(audio_bytes)
            buf.name = filename or "audio.webm"
            kwargs: dict = {
                "file": buf,
                "model": "whisper-large-v3-turbo",
                "language": lang_short,
                "temperature": temp,
            }
            if bias_prompt:
                kwargs["prompt"] = bias_prompt
            resp = client.audio.transcriptions.create(**kwargs)
            txt = (getattr(resp, "text", None) or "").strip()
            if txt and txt not in hyps:
                hyps.append(txt)

        primary = hyps[0] if hyps else ""
        return AsrResult(
            transcript=primary,
            alternatives=hyps,
            language=language or "en-IN",
            provider=self.name,
        )


class SarvamAsrProvider(AsrProvider):
    name = "sarvam_saaras"

    def __init__(self, api_key: Optional[str] = None) -> None:
        self._api_key = (api_key or os.getenv("SARVAM_API_KEY") or "").strip()

    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
        language: Optional[str] = None,
        bias_prompt: Optional[str] = None,
    ) -> AsrResult:
        if not self._api_key:
            raise RuntimeError("SARVAM_API_KEY is not set")

        from sarvamai import SarvamAI

        client = SarvamAI(api_subscription_key=self._api_key)
        buf = io.BytesIO(audio_bytes)
        buf.name = filename or "audio.webm"
        kwargs: dict = {
            "file": buf,
            "model": "saaras:v4",
            "mode": "codemix" if language else "transcribe",
        }
        if language:
            kwargs["language_code"] = language
        resp = client.speech_to_text.transcribe(**kwargs)
        txt = (getattr(resp, "transcript", None) or "").strip()
        return AsrResult(
            transcript=txt,
            alternatives=[txt] if txt else [],
            language=getattr(resp, "language_code", language or "en-IN"),
            provider=self.name,
        )


class LocalWhisperAsrProvider(AsrProvider):
    """Local Whisper ASR via faster-whisper (optional, lazy-loaded)."""

    name = "local_whisper"
    _model = None
    _loaded_size: Optional[str] = None

    def __init__(self, model_size: Optional[str] = None) -> None:
        self._model_size = model_size or os.getenv("LOCAL_WHISPER_MODEL", "small")

    def _get_model(self):
        if LocalWhisperAsrProvider._model is None or LocalWhisperAsrProvider._loaded_size != self._model_size:
            from faster_whisper import WhisperModel  # type: ignore

            cache_dir = os.getenv("WHISPER_CACHE_DIR", "").strip() or None
            if cache_dir:
                os.makedirs(cache_dir, exist_ok=True)
            LocalWhisperAsrProvider._model = WhisperModel(
                self._model_size,
                device="cpu",
                compute_type="int8",
                download_root=cache_dir,
            )
            LocalWhisperAsrProvider._loaded_size = self._model_size
        return LocalWhisperAsrProvider._model

    @classmethod
    def warm_model(cls, model_size: Optional[str] = None) -> bool:
        provider = cls(model_size=model_size)
        provider._get_model()
        return True

    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "audio.webm",
        language: Optional[str] = None,
        bias_prompt: Optional[str] = None,
    ) -> AsrResult:
        import tempfile

        model = self._get_model()
        lang_short = (language or "en-IN").split("-")[0].lower()
        if lang_short not in ("en", "hi", "mr"):
            lang_short = "en"

        suffix = os.path.splitext(filename or "audio.webm")[1] or ".webm"
        tmp_path = ""
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp_path = tmp.name
            
            # transcribe() returns (generator, info) — we must consume the generator fully
            segments_gen, info = model.transcribe(
                tmp_path,
                language=lang_short,
                initial_prompt=bias_prompt,
                beam_size=5,
                # Disable VAD to prevent premature cutoff on pauses
                vad_filter=False,
                # Keep timestamps to ensure we get all segments
                without_timestamps=False,
                # Lower no_speech_threshold to avoid dropping quiet speech
                no_speech_threshold=0.3,
                # Allow longer segments
                condition_on_previous_text=True,
            )
            # Force full consumption of the generator by converting to list
            segments = list(segments_gen)
            txt = " ".join(seg.text.strip() for seg in segments if seg.text).strip()
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

        return AsrResult(
            transcript=txt,
            alternatives=[txt] if txt else [],
            language=language or "en-IN",
            provider=self.name,
        )


def resolve_asr_provider(preferred: Optional[str] = None) -> Optional[AsrProvider]:
    """Pick the configured server-side ASR provider without crashing if keyless."""
    pref = (preferred or os.getenv("ASR_PROVIDER", "")).strip().lower()
    if pref == "local_whisper":
        return LocalWhisperAsrProvider()
    if os.getenv("GROQ_API_KEY", "").strip():
        return GroqWhisperAsrProvider()
    if os.getenv("SARVAM_API_KEY", "").strip():
        return SarvamAsrProvider()
    try:
        import importlib.util

        if importlib.util.find_spec("faster_whisper") is not None:
            return LocalWhisperAsrProvider()
    except Exception:
        pass
    return None
