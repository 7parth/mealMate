"""Security tests for fail-closed dev audio logging endpoints."""

from __future__ import annotations

from types import SimpleNamespace

from fastapi import HTTPException
import pytest

from app.api.asr import _require_dev_audio_log, _safe_recording_path


def _fake_request(host: str):
    return SimpleNamespace(client=SimpleNamespace(host=host))


def test_dev_audio_log_disabled_by_default(monkeypatch):
    monkeypatch.delenv("ENABLE_DEV_AUDIO_LOG", raising=False)
    with pytest.raises(HTTPException) as exc_info:
        _require_dev_audio_log(_fake_request("127.0.0.1"))
    assert exc_info.value.status_code == 403


def test_dev_audio_log_rejects_non_localhost(monkeypatch):
    monkeypatch.setenv("ENABLE_DEV_AUDIO_LOG", "1")
    with pytest.raises(HTTPException) as exc_info:
        _require_dev_audio_log(_fake_request("203.0.113.10"))
    assert exc_info.value.status_code == 403

    # Localhost + ENABLE_DEV_AUDIO_LOG=1 succeeds
    _require_dev_audio_log(_fake_request("127.0.0.1"))


def test_dev_audio_log_blocks_path_traversal():
    for bad_id in ("../evil", "../../etc/passwd", "rec_1/../evil", "bad.id!", ""):
        with pytest.raises(HTTPException) as exc_info:
            _safe_recording_path(bad_id)
        assert exc_info.value.status_code == 400

    safe = _safe_recording_path("rec_123_abc")
    assert safe.name == "rec_123_abc.webm"
