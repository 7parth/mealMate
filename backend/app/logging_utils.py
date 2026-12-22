"""Centralized structured, PII-redacted logging for MealMate AI."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
from typing import Any

from app.agent.planner.observability import redact_pii

_CONFIGURED = False
_RECENT_EVENTS: deque[dict[str, Any]] = deque(maxlen=250)


def configure_logging() -> None:
    """Configure the `mealmate` logger hierarchy once (stdout + optional JSONL file)."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)

    mealmate_logger = logging.getLogger("mealmate")
    mealmate_logger.setLevel(level)
    if not mealmate_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        mealmate_logger.addHandler(handler)
    mealmate_logger.propagate = False

    if os.getenv("ENABLE_FILE_LOGS", "0") == "1":
        log_path = Path(os.getenv("MEALMATE_LOG_PATH", "storage/mealmate_events.log"))
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        mealmate_logger.addHandler(fh)

    _CONFIGURED = True


def log_action(category: str, action: str, **fields: Any) -> None:
    """Emit a structured, PII-redacted action log and record it in the ring buffer."""
    configure_logging()
    safe_fields = redact_pii(fields)
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "category": category,
        "action": action,
        **safe_fields,
    }
    _RECENT_EVENTS.append(entry)
    logger = logging.getLogger(f"mealmate.{category}")
    logger.info("action=%s %s", action, json.dumps(safe_fields, ensure_ascii=False, default=str))


def get_recent_events(limit: int = 100) -> list[dict[str, Any]]:
    """Return the most recent structured events (newest last)."""
    if limit <= 0:
        return []
    return list(_RECENT_EVENTS)[-limit:]
