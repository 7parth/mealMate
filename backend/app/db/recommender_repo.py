"""Neon Postgres repository for recommendation events and contextual UCB bandit stats."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from psycopg_pool import ConnectionPool

from app.db.dabba_repo import _get_dsn

logger = logging.getLogger(__name__)

_CONVERSION_WEIGHTS = {
    "view_breakdown": 0,
    "search_click": 1,
    "add_to_cart": 2,
    "order_confirmed": 4,
    "dismiss": 0,
}


class RecommenderRepo:
    """Thread-safe pooled access to user_food_events and dish_bandit_stats."""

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

    def log_event(
        self,
        *,
        session_id: str,
        event_type: str,
        listing_id: int,
        dish_name: str,
        cuisine: str = "",
        diet_type: str = "veg",
        price_paise: int = 0,
        meal_slot: str = "lunch",
        user_id: Optional[str] = None,
    ) -> bool:
        """Persist a food interaction event and increment contextual bandit conversions."""
        if event_type not in _CONVERSION_WEIGHTS:
            raise ValueError(f"Unsupported event_type: {event_type}")
        conv_delta = _CONVERSION_WEIGHTS[event_type]
        imp_delta = 1 if event_type != "dismiss" else 0
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO user_food_events
                        (user_id, session_id, event_type, listing_id, dish_name, cuisine, diet_type, price_paise, meal_slot)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        user_id,
                        session_id,
                        event_type,
                        int(listing_id),
                        dish_name,
                        cuisine,
                        diet_type,
                        int(price_paise),
                        meal_slot,
                    ),
                )
                if conv_delta > 0 or imp_delta > 0:
                    conn.execute(
                        """
                        INSERT INTO dish_bandit_stats (listing_id, meal_slot, impressions, conversions)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (listing_id, meal_slot) DO UPDATE SET
                            impressions = dish_bandit_stats.impressions + EXCLUDED.impressions,
                            conversions = dish_bandit_stats.conversions + EXCLUDED.conversions,
                            updated_at = NOW()
                        """,
                        (int(listing_id), meal_slot, max(1, imp_delta), conv_delta),
                    )
            return True
        except Exception as exc:
            logger.debug("Skipping recommender event log (DB unavailable or table missing): %s", exc)
            return False

    def record_impressions(self, listing_ids: list[int], meal_slot: str) -> None:
        if not listing_ids:
            return
        try:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.executemany(
                        """
                        INSERT INTO dish_bandit_stats (listing_id, meal_slot, impressions, conversions)
                        VALUES (%s, %s, 1, 0)
                        ON CONFLICT (listing_id, meal_slot) DO UPDATE SET
                            impressions = dish_bandit_stats.impressions + 1,
                            updated_at = NOW()
                        """,
                        [(int(lid), meal_slot) for lid in listing_ids],
                    )
        except Exception as exc:
            logger.debug("Skipping bandit impression update: %s", exc)

    def get_user_history(
        self,
        *,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        limit: int = 40,
    ) -> list[dict[str, Any]]:
        if not user_id and not session_id:
            return []
        try:
            now = datetime.now(timezone.utc)
            with self._connect() as conn:
                if user_id and session_id:
                    rows = conn.execute(
                        """
                        SELECT event_type, listing_id, dish_name, cuisine, diet_type, price_paise, meal_slot, created_at
                        FROM user_food_events
                        WHERE user_id = %s OR session_id = %s
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (user_id, session_id, limit),
                    ).fetchall()
                elif user_id:
                    rows = conn.execute(
                        """
                        SELECT event_type, listing_id, dish_name, cuisine, diet_type, price_paise, meal_slot, created_at
                        FROM user_food_events
                        WHERE user_id = %s
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (user_id, limit),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT event_type, listing_id, dish_name, cuisine, diet_type, price_paise, meal_slot, created_at
                        FROM user_food_events
                        WHERE session_id = %s
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (session_id, limit),
                    ).fetchall()

            history: list[dict[str, Any]] = []
            for r in rows:
                created_at = r[7]
                age_days = 0.0
                if isinstance(created_at, datetime):
                    dt = created_at if created_at.tzinfo else created_at.replace(tzinfo=timezone.utc)
                    age_days = max(0.0, (now - dt).total_seconds() / 86400.0)
                history.append(
                    {
                        "event_type": r[0],
                        "listing_id": int(r[1]),
                        "dish_name": r[2],
                        "cuisine": r[3],
                        "diet_type": r[4],
                        "price_paise": int(r[5] or 0),
                        "meal_slot": r[6],
                        "age_days": age_days,
                    }
                )
            return history
        except Exception as exc:
            logger.debug("Skipping user history fetch: %s", exc)
            return []

    def get_bandit_stats(self, meal_slot: str) -> dict[int, tuple[int, int]]:
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT listing_id, impressions, conversions
                    FROM dish_bandit_stats
                    WHERE meal_slot = %s
                    """,
                    (meal_slot,),
                ).fetchall()
            return {int(r[0]): (int(r[1]), int(r[2])) for r in rows}
        except Exception as exc:
            logger.debug("Skipping bandit stats fetch: %s", exc)
            return {}


recommender_repo = RecommenderRepo()
