"""Neon Postgres repository for Campus Dabba plans, subscriptions, credits, menus, and squads."""

from __future__ import annotations

import json
import os
import re
import secrets
import string
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

import psycopg
from psycopg_pool import ConnectionPool
from dotenv import load_dotenv

from app.pricing.engine import compute_total

_POOL: Optional[ConnectionPool] = None


def _get_dsn() -> str:
    url = (
        os.environ.get("VECTOR_DATABASE_URL")
        or os.environ.get("NEON_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
        or ""
    ).strip()
    if not url:
        load_dotenv(Path(__file__).resolve().parents[3] / ".env")
        url = (
            os.environ.get("VECTOR_DATABASE_URL")
            or os.environ.get("NEON_DATABASE_URL")
            or os.environ.get("DATABASE_URL")
            or ""
        ).strip()
    if not url:
        raise RuntimeError(
            "DATABASE_URL is required (or set NEON_DATABASE_URL / VECTOR_DATABASE_URL to override)"
        )
    return url


def _connect():
    global _POOL
    if _POOL is None:
        _POOL = ConnectionPool(
            _get_dsn(),
            min_size=1,
            max_size=5,
            open=True,
            kwargs={"autocommit": True, "prepare_threshold": None},
        )
    return _POOL.connection()


def _current_week_start() -> date:
    today = date.today()
    return today - timedelta(days=today.weekday())


def list_plans(campus_zone: Optional[str] = None) -> list[dict[str, Any]]:
    sql = """
        SELECT mp.id, mp.kitchen_id, ck.name, ck.campus_zone, ck.hygiene_badge,
               mp.meal_type, mp.price_per_meal_paise, mp.days_per_week, mp.menu_json, mp.all_inclusive
        FROM meal_plans mp
        JOIN campus_kitchens ck ON ck.id = mp.kitchen_id
        WHERE ck.active = TRUE
    """
    params: list[Any] = []
    if campus_zone:
        sql += " AND ck.campus_zone = %s"
        params.append(campus_zone)
    sql += " ORDER BY mp.price_per_meal_paise ASC, mp.id ASC"

    with _connect() as conn:
        rows = conn.execute(sql, params).fetchall()

    plans = []
    for pid, kid, kname, zone, badge, mtype, price_paise, days, menu_json, all_inc in rows:
        plan_dict = {
            "id": pid,
            "kitchen_id": kid,
            "kitchen_name": kname,
            "campus_zone": zone,
            "hygiene_badge": badge,
            "meal_type": mtype,
            "price_per_meal_paise": int(price_paise),
            "days_per_week": int(days),
            "menu_json": menu_json if isinstance(menu_json, dict) else json.loads(menu_json),
            "all_inclusive": bool(all_inc),
        }
        bp = compute_total(mode="dabba", plan=plan_dict)
        plan_dict["total_paise"] = bp.total_paise
        plan_dict["included_components"] = bp.included_components
        plans.append(plan_dict)
    return plans


def list_drop_points(campus_zone: Optional[str] = None) -> list[dict[str, Any]]:
    sql = """
        SELECT id, campus_zone, label,
               to_char(delivery_window_start, 'HH24:MI'),
               to_char(delivery_window_end, 'HH24:MI')
        FROM drop_points
    """
    params: list[Any] = []
    if campus_zone:
        sql += " WHERE campus_zone = %s"
        params.append(campus_zone)
    sql += " ORDER BY id ASC"
    with _connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [
        {
            "id": r[0],
            "campus_zone": r[1],
            "label": r[2],
            "window_start": r[3],
            "window_end": r[4],
        }
        for r in rows
    ]


def create_subscription(session_id: str, plan_id: str, drop_point_id: str) -> dict[str, Any]:
    with _connect() as conn:
        plan_row = conn.execute(
            """
            SELECT mp.id, mp.kitchen_id, ck.name, ck.campus_zone, mp.meal_type,
                   mp.price_per_meal_paise, mp.days_per_week, mp.all_inclusive
            FROM meal_plans mp
            JOIN campus_kitchens ck ON ck.id = mp.kitchen_id
            WHERE mp.id = %s
            """,
            (plan_id,),
        ).fetchone()
        if not plan_row:
            raise ValueError(f"Unknown meal plan: {plan_id}")

        dp_row = conn.execute(
            """
            SELECT id, label, to_char(delivery_window_start, 'HH24:MI'), to_char(delivery_window_end, 'HH24:MI')
            FROM drop_points WHERE id = %s
            """,
            (drop_point_id,),
        ).fetchone()
        if not dp_row:
            raise ValueError(f"Unknown drop point: {drop_point_id}")

        plan_dict = {
            "id": plan_row[0],
            "kitchen_id": plan_row[1],
            "kitchen_name": plan_row[2],
            "campus_zone": plan_row[3],
            "meal_type": plan_row[4],
            "price_per_meal_paise": int(plan_row[5]),
            "days_per_week": int(plan_row[6]),
            "all_inclusive": bool(plan_row[7]),
        }
        bp = compute_total(mode="dabba", plan=plan_dict)
        sub_id = f"sub_{secrets.token_hex(6)}"
        start_dt = date.today()
        end_dt = start_dt + timedelta(days=6)
        meals = plan_dict["days_per_week"]

        with conn.transaction():
            conn.execute(
                """
                INSERT INTO subscriptions (id, session_id, plan_id, drop_point_id, start_date, end_date, meals_remaining, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'active')
                """,
                (sub_id, session_id, plan_id, drop_point_id, start_dt, end_dt, meals),
            )
            conn.execute(
                """
                INSERT INTO dabba_credits (session_id, balance_paise, meals_remaining, updated_at)
                VALUES (%s, %s, %s, NOW())
                ON CONFLICT (session_id) DO UPDATE
                SET balance_paise = dabba_credits.balance_paise + EXCLUDED.balance_paise,
                    meals_remaining = dabba_credits.meals_remaining + EXCLUDED.meals_remaining,
                    updated_at = NOW()
                """,
                (session_id, bp.total_paise, meals),
            )
        conn.commit()

    return {
        "subscription_id": sub_id,
        "session_id": session_id,
        "plan": plan_dict,
        "drop_point": {
            "id": dp_row[0],
            "label": dp_row[1],
            "window_start": dp_row[2],
            "window_end": dp_row[3],
        },
        "start_date": start_dt.isoformat(),
        "end_date": end_dt.isoformat(),
        "meals_remaining": meals,
        "status": "active",
        "total_paise": bp.total_paise,
        "all_inclusive": bp.all_inclusive,
        "included_components": bp.included_components,
    }


def get_subscription(session_id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT s.id, s.plan_id, s.drop_point_id, s.start_date, s.end_date,
                   s.meals_remaining, s.status, s.squad_id,
                   mp.meal_type, mp.price_per_meal_paise, mp.days_per_week, ck.name,
                   dp.label, to_char(dp.delivery_window_start, 'HH24:MI'), to_char(dp.delivery_window_end, 'HH24:MI')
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
    if not row:
        return None
    return {
        "subscription_id": row[0],
        "plan_id": row[1],
        "drop_point_id": row[2],
        "start_date": row[3].isoformat(),
        "end_date": row[4].isoformat(),
        "meals_remaining": int(row[5]),
        "status": row[6],
        "squad_id": row[7],
        "meal_type": row[8],
        "price_per_meal_paise": int(row[9]),
        "days_per_week": int(row[10]),
        "kitchen_name": row[11],
        "drop_point_label": row[12],
        "window_start": row[13],
        "window_end": row[14],
    }


def pause_subscription(session_id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        row = conn.execute(
            """
            UPDATE subscriptions
            SET status = CASE WHEN status = 'paused' THEN 'active' ELSE 'paused' END
            WHERE id = (
                SELECT id FROM subscriptions WHERE session_id = %s ORDER BY created_at DESC LIMIT 1
            )
            RETURNING id, status, meals_remaining
            """,
            (session_id,),
        ).fetchone()
    if not row:
        return None
    return {"subscription_id": row[0], "status": row[1], "meals_remaining": int(row[2])}


def get_credits(session_id: str) -> dict[str, Any]:
    with _connect() as conn:
        row = conn.execute(
            "SELECT balance_paise, meals_remaining FROM dabba_credits WHERE session_id = %s",
            (session_id,),
        ).fetchone()
    if not row:
        return {"session_id": session_id, "balance_paise": 0, "meals_remaining": 0}
    return {"session_id": session_id, "balance_paise": int(row[0]), "meals_remaining": int(row[1])}


def topup_credits(session_id: str, amount_paise: int) -> dict[str, Any]:
    if amount_paise <= 0:
        raise ValueError("amount_paise must be positive")
    meals_add = amount_paise // 5500
    with _connect() as conn:
        row = conn.execute(
            """
            INSERT INTO dabba_credits (session_id, balance_paise, meals_remaining, updated_at)
            VALUES (%s, %s, %s, NOW())
            ON CONFLICT (session_id) DO UPDATE
            SET balance_paise = dabba_credits.balance_paise + EXCLUDED.balance_paise,
                meals_remaining = dabba_credits.meals_remaining + EXCLUDED.meals_remaining,
                updated_at = NOW()
            RETURNING balance_paise, meals_remaining
            """,
            (session_id, amount_paise, meals_add),
        ).fetchone()
    return {"session_id": session_id, "balance_paise": int(row[0]), "meals_remaining": int(row[1])}


def _dish_to_item_key(dish: str) -> str:
    base = dish.lower().split("+", 1)[0].strip()
    return re.sub(r"[^a-z0-9]+", "_", base).strip("_")


def _fetch_tallies_and_user_votes(
    conn, plan_id: str, wk: date, session_id: Optional[str] = None
) -> tuple[dict[str, int], list[str]]:
    votes = conn.execute(
        """
        SELECT item_key, COUNT(*) FROM menu_votes
        WHERE plan_id = %s AND week_start = %s
        GROUP BY item_key
        """,
        (plan_id, wk),
    ).fetchall()
    tallies = {k: int(v) for k, v in votes}
    user_votes: list[str] = []
    if session_id:
        urows = conn.execute(
            """
            SELECT item_key FROM menu_votes
            WHERE session_id = %s AND plan_id = %s AND week_start = %s
            """,
            (session_id, plan_id, wk),
        ).fetchall()
        user_votes = [r[0] for r in urows]
    return tallies, user_votes


def get_menu(
    plan_id: str, week_start: Optional[str] = None, session_id: Optional[str] = None
) -> dict[str, Any]:
    wk = date.fromisoformat(week_start) if week_start else _current_week_start()
    with _connect() as conn:
        row = conn.execute(
            "SELECT menu_json FROM meal_plans WHERE id = %s",
            (plan_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Unknown meal plan: {plan_id}")
        tallies, user_votes = _fetch_tallies_and_user_votes(conn, plan_id, wk, session_id)
    menu = row[0] if isinstance(row[0], dict) else json.loads(row[0])
    return {
        "plan_id": plan_id,
        "week_start": wk.isoformat(),
        "menu": menu,
        "tallies": tallies,
        "user_votes": user_votes,
    }


def cast_vote(session_id: str, plan_id: str, week_start: Optional[str], item_key: str) -> dict[str, Any]:
    wk = date.fromisoformat(week_start) if week_start else _current_week_start()
    with _connect() as conn:
        plan_row = conn.execute(
            "SELECT menu_json FROM meal_plans WHERE id = %s",
            (plan_id,),
        ).fetchone()
        day_keys: list[str] = [item_key]
        if plan_row:
            menu = plan_row[0] if isinstance(plan_row[0], dict) else json.loads(plan_row[0])
            for dishes in menu.values():
                keys_in_day = [_dish_to_item_key(d) for d in dishes]
                if item_key in keys_in_day:
                    day_keys = keys_in_day
                    break

        existing = conn.execute(
            """
            SELECT 1 FROM menu_votes
            WHERE session_id = %s AND plan_id = %s AND week_start = %s AND item_key = %s
            """,
            (session_id, plan_id, wk, item_key),
        ).fetchone()

        if existing:
            # Toggle off (unvote)
            conn.execute(
                """
                DELETE FROM menu_votes
                WHERE session_id = %s AND plan_id = %s AND week_start = %s AND item_key = %s
                """,
                (session_id, plan_id, wk, item_key),
            )
            action = "unvoted"
        else:
            # One vote per day: remove any previous vote on another dish from the same day
            conn.execute(
                """
                DELETE FROM menu_votes
                WHERE session_id = %s AND plan_id = %s AND week_start = %s AND item_key = ANY(%s)
                """,
                (session_id, plan_id, wk, day_keys),
            )
            conn.execute(
                """
                INSERT INTO menu_votes (session_id, plan_id, week_start, item_key)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (session_id, plan_id, week_start, item_key) DO NOTHING
                """,
                (session_id, plan_id, wk, item_key),
            )
            action = "voted"

        tallies, user_votes = _fetch_tallies_and_user_votes(conn, plan_id, wk, session_id)
    return {
        "plan_id": plan_id,
        "week_start": wk.isoformat(),
        "item_key": item_key,
        "action": action,
        "tallies": tallies,
        "user_votes": user_votes,
    }


def select_drop_point(session_id: str, drop_point_id: str) -> dict[str, Any]:
    with _connect() as conn:
        dp = conn.execute(
            """
            SELECT id, label, to_char(delivery_window_start, 'HH24:MI'), to_char(delivery_window_end, 'HH24:MI')
            FROM drop_points WHERE id = %s
            """,
            (drop_point_id,),
        ).fetchone()
        if not dp:
            raise ValueError(f"Unknown drop point: {drop_point_id}")
        conn.execute(
            """
            UPDATE subscriptions SET drop_point_id = %s
            WHERE id = (
                SELECT id FROM subscriptions WHERE session_id = %s ORDER BY created_at DESC LIMIT 1
            )
            """,
            (drop_point_id, session_id),
        )
    return {
        "session_id": session_id,
        "drop_point": {"id": dp[0], "label": dp[1], "window_start": dp[2], "window_end": dp[3]},
    }


def _gen_invite_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(6))


def create_squad(session_id: str, drop_point_id: str) -> dict[str, Any]:
    code = _gen_invite_code()
    sq_id = f"sq_{secrets.token_hex(5)}"
    members = [session_id]
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO dabba_squads (id, invite_code, drop_point_id, member_session_ids)
            VALUES (%s, %s, %s, %s::jsonb)
            """,
            (sq_id, code, drop_point_id, json.dumps(members)),
        )
        conn.execute(
            """
            UPDATE subscriptions SET squad_id = %s
            WHERE id = (SELECT id FROM subscriptions WHERE session_id = %s ORDER BY created_at DESC LIMIT 1)
            """,
            (sq_id, session_id),
        )
    return {"squad_id": sq_id, "invite_code": code, "drop_point_id": drop_point_id, "members": members}


def join_squad(session_id: str, invite_code: str) -> dict[str, Any]:
    code = (invite_code or "").strip().upper()
    if len(code) != 6 or not code.isalnum():
        raise ValueError("Invite code must be 6 alphanumeric characters")
    with _connect() as conn:
        row = conn.execute(
            "SELECT id, drop_point_id, member_session_ids FROM dabba_squads WHERE invite_code = %s",
            (code,),
        ).fetchone()
        if not row:
            raise ValueError(f"Squad code {code} not found")
        sq_id, dp_id, members_raw = row
        members = list(members_raw if isinstance(members_raw, list) else json.loads(members_raw))
        if session_id not in members:
            members.append(session_id)
            conn.execute(
                "UPDATE dabba_squads SET member_session_ids = %s::jsonb WHERE id = %s",
                (json.dumps(members), sq_id),
            )
        conn.execute(
            """
            UPDATE subscriptions SET squad_id = %s
            WHERE id = (SELECT id FROM subscriptions WHERE session_id = %s ORDER BY created_at DESC LIMIT 1)
            """,
            (sq_id, session_id),
        )
    return {"squad_id": sq_id, "invite_code": code, "drop_point_id": dp_id, "members": members}


def get_squad(session_id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT id, invite_code, drop_point_id, member_session_ids
            FROM dabba_squads
            WHERE member_session_ids @> %s::jsonb
            ORDER BY created_at DESC LIMIT 1
            """,
            (json.dumps([session_id]),),
        ).fetchone()
    if not row:
        return None
    members = row[3] if isinstance(row[3], list) else json.loads(row[3])
    return {"squad_id": row[0], "invite_code": row[1], "drop_point_id": row[2], "members": members}
