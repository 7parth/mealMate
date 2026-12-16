"""Tests for Phone OTP authentication, signed tokens, cookies, and synced user preferences."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.agent.test_nlu_accuracy import _has_vector_db_url
from app.db import dabba_repo
from app.db.auth_repo import auth_repo, issue_token, verify_token
from app.db.identity_repo import normalize_phone
from app.main import app


def _random_phone() -> str:
    suffix = str(uuid.uuid4().int % 10**9).zfill(9)
    return f"9{suffix}"


def _skip_if_no_db() -> None:
    if not _has_vector_db_url():
        pytest.skip("DATABASE_URL is not set; skipping live DB auth tests")


def _cleanup_auth_rows(phones: list[str], sessions: list[str]) -> None:
    if not _has_vector_db_url():
        return
    with auth_repo._connect() as conn:
        for sid in sessions:
            conn.execute("DELETE FROM subscriptions WHERE session_id = %s", (sid,))
            conn.execute("DELETE FROM dabba_credits WHERE session_id = %s", (sid,))
            conn.execute("DELETE FROM session_user_links WHERE session_id = %s", (sid,))
        for ph in phones:
            try:
                norm = normalize_phone(ph)
            except ValueError:
                continue
            conn.execute("DELETE FROM otp_challenges WHERE phone = %s", (norm,))
            conn.execute("DELETE FROM users WHERE phone = %s", (norm,))


def test_token_sign_and_verify():
    token = issue_token("usr_abc123", "+919876543210")
    claims = verify_token(token)
    assert claims["sub"] == "usr_abc123"
    assert claims["phone"] == "+919876543210"

    # Tampered signature fails
    parts = token.split(".")
    bad_sig = parts[0] + "." + parts[1] + "." + ("A" if parts[2][0] != "A" else "B") + parts[2][1:]
    with pytest.raises(ValueError):
        verify_token(bad_sig)

    # Expired token fails
    expired = issue_token("usr_abc123", "+919876543210", ttl_seconds=-10)
    with pytest.raises(ValueError, match="expired"):
        verify_token(expired)

    # Malformed token fails
    with pytest.raises(ValueError):
        verify_token("not-a-jwt")


def test_otp_request_and_verify_login():
    _skip_if_no_db()
    client = TestClient(app)
    phone = _random_phone()
    sid = f"test_auth_{uuid.uuid4().hex[:8]}"
    try:
        req = client.post("/api/auth/otp/request", json={"phone": phone})
        assert req.status_code == 200
        req_data = req.json()
        assert req_data["delivery_mode"] == "demo"
        assert len(req_data["demo_otp"]) == 6

        ver = client.post(
            "/api/auth/otp/verify",
            json={
                "challenge_id": req_data["challenge_id"],
                "phone": phone,
                "code": req_data["demo_otp"],
                "session_id": sid,
                "display_name": "Aarav",
            },
        )
        assert ver.status_code == 200
        ver_data = ver.json()
        assert ver_data["access_token"]
        assert ver_data["token_type"] == "bearer"
        assert ver_data["user"]["display_name"] == "Aarav"
        assert ver_data["session_id"] == sid
        assert "mealmate_token" in ver.cookies
    finally:
        _cleanup_auth_rows([phone], [sid])


def test_otp_rejects_wrong_code_and_exhausts_attempts():
    _skip_if_no_db()
    client = TestClient(app)
    phone = _random_phone()
    sid = f"test_auth_{uuid.uuid4().hex[:8]}"
    try:
        req = client.post("/auth/otp/request", json={"phone": phone}).json()
        real_code = req["demo_otp"]
        wrong_code = "000000" if real_code != "000000" else "999999"

        for _ in range(5):
            bad = client.post(
                "/auth/otp/verify",
                json={
                    "challenge_id": req["challenge_id"],
                    "phone": phone,
                    "code": wrong_code,
                    "session_id": sid,
                },
            )
            assert bad.status_code == 400

        # Exhausted after 5 wrong attempts; even correct code must now fail
        exhausted = client.post(
            "/auth/otp/verify",
            json={
                "challenge_id": req["challenge_id"],
                "phone": phone,
                "code": real_code,
                "session_id": sid,
            },
        )
        assert exhausted.status_code == 400
        assert "too many" in exhausted.json()["detail"].lower()

        # Request a fresh OTP, verify once, then replay must fail
        req2 = client.post("/auth/otp/request", json={"phone": phone}).json()
        ok = client.post(
            "/auth/otp/verify",
            json={
                "challenge_id": req2["challenge_id"],
                "phone": phone,
                "code": req2["demo_otp"],
                "session_id": sid,
            },
        )
        assert ok.status_code == 200
        replay = client.post(
            "/auth/otp/verify",
            json={
                "challenge_id": req2["challenge_id"],
                "phone": phone,
                "code": req2["demo_otp"],
                "session_id": sid,
            },
        )
        assert replay.status_code == 400
    finally:
        _cleanup_auth_rows([phone], [sid])


def test_auth_me_requires_valid_token():
    _skip_if_no_db()
    phone = _random_phone()
    sid = f"test_auth_{uuid.uuid4().hex[:8]}"
    try:
        anon_client = TestClient(app)
        assert anon_client.get("/api/auth/me").status_code == 401
        assert (
            anon_client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.tok.sig"}).status_code
            == 401
        )

        # Log in with separate client to test cookie + logout
        authed_client = TestClient(app)
        req = authed_client.post("/api/auth/otp/request", json={"phone": phone}).json()
        ver = authed_client.post(
            "/api/auth/otp/verify",
            json={
                "challenge_id": req["challenge_id"],
                "phone": phone,
                "code": req["demo_otp"],
                "session_id": sid,
                "display_name": "Kavya",
            },
        ).json()
        token = ver["access_token"]

        # Cookie auth
        me_cookie = authed_client.get("/api/auth/me")
        assert me_cookie.status_code == 200
        assert me_cookie.json()["user"]["display_name"] == "Kavya"

        # Explicit Bearer header on fresh client
        me_bearer = anon_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me_bearer.status_code == 200
        assert me_bearer.json()["user"]["id"] == ver["user"]["id"]

        # Logout clears cookie
        out = authed_client.post("/api/auth/logout")
        assert out.status_code == 200
        assert authed_client.get("/api/auth/me").status_code == 401
    finally:
        _cleanup_auth_rows([phone], [sid])


def test_auth_preferences_persist_and_sync():
    _skip_if_no_db()
    client = TestClient(app)
    phone = _random_phone()
    sid_a = f"test_auth_{uuid.uuid4().hex[:8]}"
    sid_b = f"test_auth_{uuid.uuid4().hex[:8]}"
    try:
        req1 = client.post("/api/auth/otp/request", json={"phone": phone}).json()
        ver1 = client.post(
            "/api/auth/otp/verify",
            json={
                "challenge_id": req1["challenge_id"],
                "phone": phone,
                "code": req1["demo_otp"],
                "session_id": sid_a,
            },
        ).json()
        headers = {"Authorization": f"Bearer {ver1['access_token']}"}

        patch = client.patch(
            "/api/auth/preferences",
            headers=headers,
            json={
                "preferences": {
                    "vegOnly": True,
                    "jain": False,
                    "defaultBudget": 250,
                    "usualAddress": "Hostel 4",
                    "unknownEvilKey": "ignored",
                }
            },
        )
        assert patch.status_code == 200
        saved = patch.json()["preferences"]
        assert saved["vegOnly"] is True
        assert saved["defaultBudget"] == 250
        assert "unknownEvilKey" not in saved

        # Re-login on a second session receives persisted preferences
        req2 = client.post("/api/auth/otp/request", json={"phone": phone}).json()
        ver2 = client.post(
            "/api/auth/otp/verify",
            json={
                "challenge_id": req2["challenge_id"],
                "phone": phone,
                "code": req2["demo_otp"],
                "session_id": sid_b,
            },
        ).json()
        assert ver2["preferences"]["vegOnly"] is True
        assert ver2["preferences"]["usualAddress"] == "Hostel 4"
    finally:
        _cleanup_auth_rows([phone], [sid_a, sid_b])


def test_otp_login_migrates_existing_dabba_session():
    _skip_if_no_db()
    client = TestClient(app)
    phone = _random_phone()
    sid_a = f"test_auth_{uuid.uuid4().hex[:8]}"
    sid_b = f"test_auth_{uuid.uuid4().hex[:8]}"
    try:
        plans = dabba_repo.list_plans()
        dps = dabba_repo.list_drop_points()
        dabba_repo.create_subscription(sid_a, plans[0]["id"], dps[0]["id"])
        dabba_repo.topup_credits(sid_a, 11000)

        req1 = client.post("/api/auth/otp/request", json={"phone": phone}).json()
        client.post(
            "/api/auth/otp/verify",
            json={
                "challenge_id": req1["challenge_id"],
                "phone": phone,
                "code": req1["demo_otp"],
                "session_id": sid_a,
                "display_name": "Neha",
            },
        )

        req2 = client.post("/api/auth/otp/request", json={"phone": phone}).json()
        ver2 = client.post(
            "/api/auth/otp/verify",
            json={
                "challenge_id": req2["challenge_id"],
                "phone": phone,
                "code": req2["demo_otp"],
                "session_id": sid_b,
            },
        ).json()
        assert sid_a in ver2["migrated_from"]
        assert dabba_repo.get_credits(sid_b)["meals_remaining"] > 0
        assert dabba_repo.get_subscription(sid_b) is not None
    finally:
        _cleanup_auth_rows([phone], [sid_a, sid_b])
