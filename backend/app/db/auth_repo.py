"""Phone OTP verification, HMAC-signed auth tokens, and synced user preferences."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from app.config import settings
from app.db.identity_repo import identity_repo, normalize_phone

_OTP_TTL_SECONDS = 300
_OTP_MAX_ATTEMPTS = 5
_TOKEN_TTL_SECONDS = 7 * 24 * 3600

_ALLOWED_PREF_KEYS = {
    "vegOnly",
    "jain",
    "noOnionGarlic",
    "defaultBudget",
    "usualAddress",
    "savedAddresses",
    "spiceLevel",
    "favoriteCuisines",
    "showActionFlow",
}


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    pad = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode((s + pad).encode("ascii"))


def _hash_otp(challenge_id: str, phone: str, code: str, salt: str) -> str:
    msg = f"{challenge_id}:{phone}:{code}:{salt}".encode("utf-8")
    digest = hmac.new(settings.secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{salt}${digest}"


def _verify_otp_hash(challenge_id: str, phone: str, code: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, _ = stored_hash.split("$", 1)
    expected = _hash_otp(challenge_id, phone, code, salt)
    return hmac.compare_digest(expected, stored_hash)


def issue_token(user_id: str, phone: str, ttl_seconds: int = _TOKEN_TTL_SECONDS) -> str:
    """Create a compact HMAC-SHA256 signed token (header.payload.sig)."""
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "MMAT"}, separators=(",", ":")).encode("utf-8"))
    now = int(time.time())
    payload = _b64url_encode(
        json.dumps(
            {"sub": user_id, "phone": phone, "iat": now, "exp": now + ttl_seconds},
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def verify_token(token: str) -> dict[str, Any]:
    """Verify HMAC signature and expiry; return decoded claims or raise ValueError."""
    if not token or token.count(".") != 2:
        raise ValueError("Invalid token format")
    header_b64, payload_b64, sig_b64 = token.split(".", 2)
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        provided_sig = _b64url_decode(sig_b64)
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise ValueError("Malformed token") from exc

    if not hmac.compare_digest(expected_sig, provided_sig):
        raise ValueError("Invalid token signature")

    exp = int(payload.get("exp", 0))
    if exp <= int(time.time()):
        raise ValueError("Token expired")
    if not payload.get("sub"):
        raise ValueError("Missing subject")
    return payload


class AuthRepo:
    """Neon Postgres repository for OTP challenges and authenticated user preferences."""

    @staticmethod
    def _connect():
        return identity_repo._connect()

    def request_otp(self, phone: str) -> dict[str, Any]:
        norm_phone = normalize_phone(phone)
        challenge_id = f"otp_{secrets.token_hex(8)}"
        code = f"{secrets.randbelow(900000) + 100000}"
        salt = secrets.token_hex(8)
        code_hash = _hash_otp(challenge_id, norm_phone, code, salt)
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=_OTP_TTL_SECONDS)

        with self._connect() as conn:
            with conn.transaction():
                # Invalidate previous unconsumed challenges for this phone
                conn.execute(
                    "UPDATE otp_challenges SET consumed = TRUE WHERE phone = %s AND consumed = FALSE",
                    (norm_phone,),
                )
                conn.execute(
                    """
                    INSERT INTO otp_challenges (id, phone, code_hash, expires_at)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (challenge_id, norm_phone, code_hash, expires_at),
                )

        # No paid SMS provider is configured by default; expose demo_otp only in keyless/demo mode
        sms_configured = bool(os.environ.get("SMS_PROVIDER", "").strip())
        out: dict[str, Any] = {
            "challenge_id": challenge_id,
            "phone": norm_phone,
            "expires_in_seconds": _OTP_TTL_SECONDS,
            "delivery_mode": "sms" if sms_configured else "demo",
        }
        if not sms_configured:
            out["demo_otp"] = code
        return out

    def verify_otp(
        self,
        challenge_id: str,
        phone: str,
        code: str,
        session_id: str,
        display_name: Optional[str] = None,
    ) -> dict[str, Any]:
        norm_phone = normalize_phone(phone)
        clean_code = (code or "").strip()
        if not clean_code.isdigit() or len(clean_code) != 6:
            raise ValueError("Enter the 6-digit OTP code.")

        attempt_error: Optional[str] = None
        with self._connect() as conn:
            with conn.transaction():
                row = conn.execute(
                    """
                    SELECT phone, code_hash, expires_at, attempts, consumed
                    FROM otp_challenges
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (challenge_id,),
                ).fetchone()
                if not row:
                    raise ValueError("OTP challenge not found. Request a new OTP.")
                ch_phone, code_hash, expires_at, attempts, consumed = row
                if ch_phone != norm_phone:
                    raise ValueError("Phone number does not match OTP challenge.")
                if consumed:
                    raise ValueError("This OTP has already been used. Request a new one.")
                if int(attempts) >= _OTP_MAX_ATTEMPTS:
                    raise ValueError("Too many incorrect OTP attempts. Request a new OTP.")
                if expires_at <= datetime.now(timezone.utc):
                    raise ValueError("OTP expired. Request a new OTP.")

                if not _verify_otp_hash(challenge_id, norm_phone, clean_code, code_hash):
                    conn.execute(
                        "UPDATE otp_challenges SET attempts = attempts + 1 WHERE id = %s",
                        (challenge_id,),
                    )
                    remaining = max(0, _OTP_MAX_ATTEMPTS - (int(attempts) + 1))
                    attempt_error = (
                        f"Incorrect OTP code. {remaining} attempt(s) left."
                        if remaining > 0
                        else "Too many incorrect OTP attempts. Request a new OTP."
                    )
                else:
                    conn.execute(
                        "UPDATE otp_challenges SET consumed = TRUE WHERE id = %s",
                        (challenge_id,),
                    )
        if attempt_error:
            raise ValueError(attempt_error)

        # Link session & migrate any prior Dabba state using IdentityRepo
        claim_res = identity_repo.claim(session_id, norm_phone, display_name)
        user_id = claim_res["user_id"]

        with self._connect() as conn:
            pref_row = conn.execute(
                """
                UPDATE users SET last_login_at = NOW()
                WHERE id = %s
                RETURNING preferences_json
                """,
                (user_id,),
            ).fetchone()
            try:
                conn.execute(
                    "UPDATE user_food_events SET user_id = %s WHERE session_id = %s AND user_id IS NULL",
                    (user_id, session_id),
                )
            except Exception:
                pass
        raw_prefs = pref_row[0] if pref_row and pref_row[0] else {}
        prefs = raw_prefs if isinstance(raw_prefs, dict) else json.loads(raw_prefs)

        token = issue_token(user_id, norm_phone)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {
                "id": user_id,
                "phone": claim_res["phone"],
                "display_name": claim_res["display_name"],
            },
            "session_id": session_id,
            "migrated_from": claim_res["migrated_from"],
            "preferences": prefs,
        }

    def get_user_profile(self, user_id: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, phone, display_name, preferences_json, last_login_at FROM users WHERE id = %s",
                (user_id,),
            ).fetchone()
        if not row:
            return None
        raw_prefs = row[3] or {}
        prefs = raw_prefs if isinstance(raw_prefs, dict) else json.loads(raw_prefs)
        return {
            "user": {"id": row[0], "phone": row[1], "display_name": row[2]},
            "preferences": prefs,
            "last_login_at": row[4].isoformat() if row[4] else None,
        }

    def update_preferences(self, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        filtered = {k: v for k, v in (patch or {}).items() if k in _ALLOWED_PREF_KEYS}
        with self._connect() as conn:
            with conn.transaction():
                row = conn.execute(
                    "SELECT preferences_json FROM users WHERE id = %s FOR UPDATE",
                    (user_id,),
                ).fetchone()
                if not row:
                    raise ValueError("User not found")
                existing = row[0] if isinstance(row[0], dict) else json.loads(row[0] or "{}")
                merged = {**existing, **filtered}
                conn.execute(
                    "UPDATE users SET preferences_json = %s::jsonb WHERE id = %s",
                    (json.dumps(merged), user_id),
                )
        return merged


auth_repo = AuthRepo()
