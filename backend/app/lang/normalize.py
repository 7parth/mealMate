"""Code-mixed Hinglish/Marathlish verb-frame normalization before semantic embedding."""

from __future__ import annotations

import re

VERB_FRAMES: dict[str, str] = {
    r"\bbook\s+karna\b": "book",
    r"\bchalu\s+kar(?:o|na)?\b": "start",
    r"\bghyaych[aei]\s+aahe\b": "want",
    r"\bbhej\s+do\b": "send",
    r"\bconfirm\s+kar(?:o|a|na)?\b": "confirm",
    r"\badd\s+kar(?:o|a|na)?\b": "add",
    r"\bhata\s+do\b": "remove",
    r"\blaga\s+do\b": "add",
    r"\blga\s+do\b": "add",
    r"\bkadhun\s+tak(?:a)?\b": "remove",
    r"\bparat\s+ghe\b": "undo",
    r"\bwapas\s+lo\b": "undo",
    r"\bdikhao\b": "view",
    r"\bdakhva\b": "view",
    r"\bsubscribe\s+karna\b": "subscribe",
    r"\bjoin\s+karna\b": "join",
    r"\bdrop\s+karo\b": "drop",
    r"\bbache\b": "remaining",
    # Common Indian-English ASR homophones for "veg <dish>"
    r"\b(?:which|wedge|wage|witch)\s+(biryani|pulao|burger|roll|frankie|thali|noodles|fried\s+rice|pizza|wrap|momos|bowl|sandwich)\b": r"veg \1",
}


def normalize_code_mixed(text: str) -> str:
    """Map common Hinglish/Marathlish verb frames to canonical English intent signals."""
    out = (text or "").strip()
    if not out:
        return ""
    for pattern, replacement in VERB_FRAMES.items():
        out = re.sub(pattern, replacement, out, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", out).strip()
