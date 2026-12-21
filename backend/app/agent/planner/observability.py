"""Structured Observability & PII Redaction for Planner & Policy."""

from __future__ import annotations

import json
import logging
import re
from typing import Any
import uuid

logger = logging.getLogger("mealmate.planner")

_PHONE_RE = re.compile(r"(?:\+91[\s-]?)?[6-9]\d{9}\b")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_ROOM_ADDR_RE = re.compile(
    r"(?:room\s*(?:no\.?)?\s*\d+|flat\s*\d+|floor\s*\d+|wing\s*[a-z0-9]+)",
    re.IGNORECASE,
)


def new_trace_id() -> str:
    return uuid.uuid4().hex[:12]


def redact_pii(value: Any) -> Any:
    """Recursively redact phone numbers, emails, and granular room/flat details."""
    if isinstance(value, str):
        s = _PHONE_RE.sub("[REDACTED_PHONE]", value)
        s = _EMAIL_RE.sub("[REDACTED_EMAIL]", s)
        s = _ROOM_ADDR_RE.sub("[REDACTED_ADDR]", s)
        return s
    if isinstance(value, list):
        return [redact_pii(v) for v in value]
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            kl = str(k).lower()
            if kl in ("phone", "email", "token", "api_key", "authorization", "password"):
                out[k] = "[REDACTED]"
            else:
                out[k] = redact_pii(v)
        return out
    return value


def log_planner_event(trace_id: str, event_type: str, payload: dict[str, Any]) -> None:
    safe_payload = redact_pii(payload)
    logger.info("trace_id=%s event=%s payload=%s", trace_id, event_type, json.dumps(safe_payload, ensure_ascii=False))
