"""Tests for phone-based cross-device identity and session linking."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.agent.test_nlu_accuracy import _has_vector_db_url
from app.db import dabba_repo
from app.db.identity_repo import identity_repo, normalize_phone
from app.main import app


def _random_phone() -> str:
    # Valid 10-digit Indian mobile starting with 9 + 9 random digits
    suffix = str(uuid.uuid4().int % 10**9).zfill(9)
    return f"9{suffix}"


def _cleanup_test_rows(phones: list[str], sessions: list[str]) -> None:
    if not _has_vector_db_url():
        return
    with identity_repo._connect() as conn:
        for sid in sessions:
            conn.execute("DELETE FROM subscriptions WHERE session_id = %s", (sid,))
            conn.execute("DELETE FROM dabba_credits WHERE session_id = %s", (sid,))
            conn.execute("DELETE FROM session_user_links WHERE session_id = %s", (sid,))
        for ph in phones:
            try:
                norm = normalize_phone(ph)
            except ValueError:
                continue
            conn.execute("DELETE FROM users WHERE phone = %s", (norm,))


def _skip_if_no_db():
    if not _has_vector_db_url():
        pytest.skip("DATABASE_URL is not set; skipping live DB identity tests")


def test_claim_creates_user_and_links_session():
    _skip_if_no_db()
    phone = _random_phone()
    sid = f"test_phone_{uuid.uuid4().hex[:8]}"
    try:
        res = identity_repo.claim(sid, phone, "Pratik")
        assert res["user_id"].startswith("usr_")
        assert res["session_id"] == sid
        assert res["display_name"] == "Pratik"
        looked = identity_repo.lookup(sid)
        assert looked is not None
        assert looked["user"]["id"] == res["user_id"]
    finally:
        _cleanup_test_rows([phone], [sid])


def test_claim_with_existing_phone_reuses_user():
    _skip_if_no_db()
    phone = _random_phone()
    sid_a = f"test_phone_{uuid.uuid4().hex[:8]}"
    sid_b = f"test_phone_{uuid.uuid4().hex[:8]}"
    try:
        res_a = identity_repo.claim(sid_a, phone, "Asha")
        res_b = identity_repo.claim(sid_b, phone, None)
        assert res_a["user_id"] == res_b["user_id"]
    finally:
        _cleanup_test_rows([phone], [sid_a, sid_b])


def test_claim_migrates_state_from_old_session():
    _skip_if_no_db()
    phone = _random_phone()
    sid_a = f"test_phone_{uuid.uuid4().hex[:8]}"
    sid_b = f"test_phone_{uuid.uuid4().hex[:8]}"
    try:
        plans = dabba_repo.list_plans()
        dps = dabba_repo.list_drop_points()
        dabba_repo.create_subscription(sid_a, plans[0]["id"], dps[0]["id"])
        dabba_repo.topup_credits(sid_a, 11000)

        identity_repo.claim(sid_a, phone, "Rohan")
        res_b = identity_repo.claim(sid_b, phone, None)

        assert sid_a in res_b["migrated_from"]
        assert dabba_repo.get_subscription(sid_b) is not None
        assert dabba_repo.get_credits(sid_b)["meals_remaining"] > 0
        assert dabba_repo.get_subscription(sid_a) is None
        assert dabba_repo.get_credits(sid_a)["meals_remaining"] == 0
    finally:
        _cleanup_test_rows([phone], [sid_a, sid_b])


def test_claim_does_not_overwrite_nonempty_session():
    _skip_if_no_db()
    phone = _random_phone()
    sid_a = f"test_phone_{uuid.uuid4().hex[:8]}"
    sid_b = f"test_phone_{uuid.uuid4().hex[:8]}"
    try:
        plans = dabba_repo.list_plans()
        dps = dabba_repo.list_drop_points()
        dabba_repo.create_subscription(sid_a, plans[0]["id"], dps[0]["id"])
        sub_b = dabba_repo.create_subscription(sid_b, plans[-1]["id"], dps[-1]["id"])

        identity_repo.claim(sid_a, phone, "Meera")
        res_b = identity_repo.claim(sid_b, phone, None)

        assert res_b["migrated_from"] == []
        current_b = dabba_repo.get_subscription(sid_b)
        assert current_b is not None
        assert current_b["subscription_id"] == sub_b["subscription_id"]
    finally:
        _cleanup_test_rows([phone], [sid_a, sid_b])


def test_claim_rejects_invalid_phone():
    _skip_if_no_db()
    client = TestClient(app)
    sid1 = f"test_phone_{uuid.uuid4().hex[:8]}"
    sid2 = f"test_phone_{uuid.uuid4().hex[:8]}"
    p1 = _random_phone()
    p2 = f"+91 {p1[:5]} {p1[5:]}"
    try:
        for bad in ("123", "abc", "+1 555 123 4567"):
            r = client.post("/identity/claim", json={"session_id": sid1, "phone": bad})
            assert r.status_code == 400

        r1 = client.post("/identity/claim", json={"session_id": sid1, "phone": p1})
        assert r1.status_code == 200
        r2 = client.post("/identity/claim", json={"session_id": sid2, "phone": p2})
        assert r2.status_code == 200
        assert r1.json()["user_id"] == r2.json()["user_id"]
    finally:
        _cleanup_test_rows([p1], [sid1, sid2])


def test_identity_me_returns_404_for_unclaimed():
    _skip_if_no_db()
    client = TestClient(app)
    fresh = f"test_phone_{uuid.uuid4().hex[:8]}"
    r = client.get(f"/identity/me?session_id={fresh}")
    assert r.status_code == 404
