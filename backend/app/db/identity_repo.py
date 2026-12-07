"""Phone-based soft identity and cross-device Dabba session linking."""

from __future__ import annotations

import json
import re
import secrets
from typing import Any, Optional

import psycopg
from psycopg_pool import ConnectionPool

from app.db.dabba_repo import _get_dsn

_PHONE_RE = re.compile(r"^(?:\+91)?[6-9]\d{9}$")


def normalize_phone(phone: str) -> str:
    """Strip spaces/dashes and validate Indian 10-digit mobile number (+91 optional)."""
    cleaned = re.sub(r"[\s\-()]+", "", (phone or "").strip())
    if not _PHONE_RE.match(cleaned):
        raise ValueError("Enter a valid 10-digit Indian mobile number (with optional +91).")
    return f"+91{cleaned[-10:]}"


class IdentityRepo:
    """Neon Postgres repository for users and session_user_links."""

    def __init__(self) -> None:
        self._pool: Optional[ConnectionPool] = None

    def _connect(self):
        if self._pool is None:
            self._pool = ConnectionPool(
                _get_dsn(),
                min_size=1,
                max_size=5,
                open=True,
                kwargs={"autocommit": True, "prepare_threshold": None},
            )
        return self._pool.connection()

    def claim(
        self,
        session_id: str,
        phone: str,
        display_name: Optional[str] = None,
    ) -> dict[str, Any]:
        norm_phone = normalize_phone(phone)
        clean_name = display_name.strip() if display_name and display_name.strip() else None
        new_user_id = f"usr_{secrets.token_hex(6)}"

        with self._connect() as conn:
            with conn.transaction():
                row = conn.execute(
                    """
                    INSERT INTO users (id, phone, display_name)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (phone) DO UPDATE
                    SET display_name = COALESCE(EXCLUDED.display_name, users.display_name)
                    RETURNING id, phone, display_name
                    """,
                    (new_user_id, norm_phone, clean_name),
                ).fetchone()
                user_id, stored_phone, stored_name = row[0], row[1], row[2]

                old_rows = conn.execute(
                    """
                    SELECT session_id FROM session_user_links
                    WHERE user_id = %s AND session_id <> %s
                    ORDER BY linked_at DESC
                    """,
                    (user_id, session_id),
                ).fetchall()
                old_sessions = [r[0] for r in old_rows]

                sub_count = conn.execute(
                    "SELECT COUNT(*) FROM subscriptions WHERE session_id = %s",
                    (session_id,),
                ).fetchone()[0]
                cred_count = conn.execute(
                    "SELECT COUNT(*) FROM dabba_credits WHERE session_id = %s",
                    (session_id,),
                ).fetchone()[0]

                migrated_from: list[str] = []
                if sub_count == 0 and cred_count == 0 and old_sessions:
                    for old_sid in old_sessions:
                        did_move = False
                        res_sub = conn.execute(
                            "UPDATE subscriptions SET session_id = %s WHERE session_id = %s",
                            (session_id, old_sid),
                        )
                        if res_sub.rowcount:
                            did_move = True

                        # Only move credits if target session still has none
                        has_cred = conn.execute(
                            "SELECT 1 FROM dabba_credits WHERE session_id = %s",
                            (session_id,),
                        ).fetchone()
                        if not has_cred:
                            res_cred = conn.execute(
                                "UPDATE dabba_credits SET session_id = %s WHERE session_id = %s",
                                (session_id, old_sid),
                            )
                            if res_cred.rowcount:
                                did_move = True

                        conn.execute(
                            """
                            UPDATE menu_votes SET session_id = %s
                            WHERE session_id = %s
                              AND NOT EXISTS (
                                  SELECT 1 FROM menu_votes mv2
                                  WHERE mv2.session_id = %s
                                    AND mv2.plan_id = menu_votes.plan_id
                                    AND mv2.week_start = menu_votes.week_start
                                    AND mv2.item_key = menu_votes.item_key
                              )
                            """,
                            (session_id, old_sid, session_id),
                        )
                        conn.execute(
                            "DELETE FROM menu_votes WHERE session_id = %s",
                            (old_sid,),
                        )

                        conn.execute(
                            """
                            UPDATE dabba_squads
                            SET member_session_ids = (
                                SELECT COALESCE(
                                    jsonb_agg(CASE WHEN elem = %s THEN %s ELSE elem END),
                                    '[]'::jsonb
                                )
                                FROM jsonb_array_elements_text(member_session_ids) AS elem
                            )
                            WHERE member_session_ids @> %s::jsonb
                            """,
                            (old_sid, session_id, json.dumps([old_sid])),
                        )
                        if did_move:
                            migrated_from.append(old_sid)

                conn.execute(
                    """
                    INSERT INTO session_user_links (session_id, user_id)
                    VALUES (%s, %s)
                    ON CONFLICT (session_id) DO UPDATE SET user_id = EXCLUDED.user_id, linked_at = NOW()
                    """,
                    (session_id, user_id),
                )

        return {
            "user_id": user_id,
            "session_id": session_id,
            "phone": stored_phone,
            "display_name": stored_name,
            "migrated_from": migrated_from,
        }

    def lookup(self, session_id: str) -> Optional[dict[str, Any]]:
        with self._connect() as conn:
            u = conn.execute(
                """
                SELECT u.id, u.phone, u.display_name
                FROM session_user_links l
                JOIN users u ON u.id = l.user_id
                WHERE l.session_id = %s
                """,
                (session_id,),
            ).fetchone()
            if not u:
                return None

            sub_row = conn.execute(
                """
                SELECT s.id, s.plan_id, s.drop_point_id, s.meals_remaining, s.status,
                       ck.name, dp.label
                FROM subscriptions s
                JOIN meal_plans mp ON mp.id = s.plan_id
                JOIN campus_kitchens ck ON ck.id = mp.kitchen_id
                JOIN drop_points dp ON dp.id = s.drop_point_id
                WHERE s.session_id = %s
                ORDER BY s.created_at DESC
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
            cred_row = conn.execute(
                "SELECT balance_paise, meals_remaining FROM dabba_credits WHERE session_id = %s",
                (session_id,),
            ).fetchone()

        return {
            "user": {"id": u[0], "phone": u[1], "display_name": u[2]},
            "subscription": (
                {
                    "subscription_id": sub_row[0],
                    "plan_id": sub_row[1],
                    "drop_point_id": sub_row[2],
                    "meals_remaining": int(sub_row[3]),
                    "status": sub_row[4],
                    "kitchen_name": sub_row[5],
                    "drop_point_label": sub_row[6],
                }
                if sub_row
                else None
            ),
            "credits": (
                {
                    "balance_paise": int(cred_row[0]),
                    "meals_remaining": int(cred_row[1]),
                }
                if cred_row
                else None
            ),
        }


identity_repo = IdentityRepo()
