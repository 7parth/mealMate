"""Catalog Providers & Versioned Caching for ASR Grounding (Phase 3).

Provides a unified `CatalogProvider` interface over:
  - LocalDishProvider (SQLAlchemy `Dish` table, versioned by COUNT/MAX(id) + TTL)
  - CampusDabbaProvider (`meal_plans.menu_json` + `drop_points`, TTL-cached)
  - SwiggyMcpProvider (live Swiggy MCP restaurant menus, lazy TTL cache)

Indexes are built ONCE per `(provider_key, version)` in memory and reused across
turns without re-querying the full catalog.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import re
import time
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class ProviderItem:
    surface: str
    aliases: tuple[str, ...] = ()
    source: str = "dish"          # dish | campus_dabba_menu | drop_point | swiggy_live
    scope_id: str = ""
    popularity: float = 1.0
    version: str = "v1"


class CatalogProvider(ABC):
    name: str = "base"

    @abstractmethod
    def get_version(self, db: Optional[Session], context: Optional[dict[str, Any]] = None) -> str:
        """Return a cheap version token to avoid rebuilding unchanged indexes."""

    @abstractmethod
    def fetch_items(
        self,
        db: Optional[Session],
        context: Optional[dict[str, Any]] = None,
    ) -> list[ProviderItem]:
        """Return catalog items for this provider."""


class LocalDishProvider(CatalogProvider):
    name = "local_dish"

    def __init__(self, ttl_seconds: float = 60.0) -> None:
        self._ttl = ttl_seconds
        self._last_check = 0.0
        self._cached_version = "empty"
        self._cached_items: list[ProviderItem] = []

    def get_version(self, db: Optional[Session], context: Optional[dict[str, Any]] = None) -> str:
        if db is None:
            return "none"
        now = time.monotonic()
        if self._cached_items and (now - self._last_check) < self._ttl:
            return self._cached_version
        try:
            from app.db.models import Dish

            row = (
                db.query(func.count(Dish.id), func.max(Dish.id))
                .filter(Dish.is_available.is_(True))
                .first()
            )
            cnt, max_id = (row[0] or 0, row[1] or 0) if row else (0, 0)
            self._cached_version = f"dish:{cnt}:{max_id}"
            self._last_check = now
            return self._cached_version
        except Exception:
            return self._cached_version

    def fetch_items(
        self,
        db: Optional[Session],
        context: Optional[dict[str, Any]] = None,
    ) -> list[ProviderItem]:
        if db is None:
            return []
        ver = self.get_version(db, context)
        if self._cached_items and ver == self._cached_version and ver != "empty":
            return self._cached_items
        try:
            from app.db.models import Dish

            rows = (
                db.query(Dish.name, Dish.restaurant_id)
                .filter(Dish.is_available.is_(True))
                .all()
            )
            seen: set[tuple[str, str]] = set()
            items: list[ProviderItem] = []
            for name, rest_id in rows:
                if not name:
                    continue
                key = (name.strip().lower(), str(rest_id or ""))
                if key in seen:
                    continue
                seen.add(key)
                items.append(
                    ProviderItem(
                        surface=name.strip(),
                        source="dish",
                        scope_id=str(rest_id or ""),
                        popularity=1.0,
                        version=ver,
                    )
                )
            self._cached_items = items
            return items
        except Exception:
            return []


class CampusDabbaProvider(CatalogProvider):
    name = "campus_dabba"

    def __init__(self, ttl_seconds: float = 120.0) -> None:
        self._ttl = ttl_seconds
        self._last_fetch = 0.0
        self._cached_items: list[ProviderItem] = []
        self._version = "dabba:v1"

    def get_version(self, db: Optional[Session], context: Optional[dict[str, Any]] = None) -> str:
        return self._version

    @staticmethod
    def _split_combo_items(raw_item: str) -> list[str]:
        parts = [p.strip() for p in re.split(r"\s*[+,/]\s*", raw_item) if p.strip()]
        cleaned: list[str] = []
        for p in parts:
            # Strip leading quantity like "3 Roti" -> "Roti"
            p_no_qty = re.sub(r"^\d+\s+", "", p).strip()
            if len(p_no_qty) >= 3:
                cleaned.append(p_no_qty)
        return cleaned

    def fetch_items(
        self,
        db: Optional[Session],
        context: Optional[dict[str, Any]] = None,
    ) -> list[ProviderItem]:
        now = time.monotonic()
        if self._cached_items and (now - self._last_fetch) < self._ttl:
            return self._cached_items

        items: list[ProviderItem] = []
        seen: set[tuple[str, str]] = set()
        dabba_repo = (context or {}).get("dabba_repo")

        try:
            plans = dabba_repo.list_plans() if dabba_repo is not None else []
            drop_points = dabba_repo.list_drop_points() if dabba_repo is not None else []
        except Exception:
            plans, drop_points = [], []

        # Fallback to canonical seed definitions if DB repo isn't attached
        if not plans and not drop_points:
            try:
                from app.db.seed_dabba import DROP_POINTS, WEEK_MENU_HOMESTYLE, WEEK_MENU_NORTH

                for dp_id, _zone, label, *_ in DROP_POINTS:
                    drop_points.append({"id": dp_id, "label": label})
                for idx_m, menu in enumerate((WEEK_MENU_NORTH, WEEK_MENU_HOMESTYLE)):
                    plans.append({"id": f"seed_{idx_m}", "menu_json": menu})
            except Exception:
                pass

        for dp in drop_points:
            label = str(dp.get("label") or "").strip()
            if label and ("drop_point", label.lower()) not in seen:
                seen.add(("drop_point", label.lower()))
                items.append(
                    ProviderItem(
                        surface=label,
                        source="drop_point",
                        scope_id=str(dp.get("id") or ""),
                        popularity=1.1,
                        version=self._version,
                    )
                )

        for plan in plans:
            plan_id = str(plan.get("id") or "")
            menu = plan.get("menu_json") or {}
            if isinstance(menu, dict):
                for day_dishes in menu.values():
                    if not isinstance(day_dishes, list):
                        continue
                    for combo in day_dishes:
                        for dish in self._split_combo_items(str(combo)):
                            if ("campus_dabba_menu", dish.lower()) not in seen:
                                seen.add(("campus_dabba_menu", dish.lower()))
                                items.append(
                                    ProviderItem(
                                        surface=dish,
                                        source="campus_dabba_menu",
                                        scope_id=plan_id,
                                        popularity=1.0,
                                        version=self._version,
                                    )
                                )

        self._cached_items = items
        self._last_fetch = now
        return items


class SwiggyMcpProvider(CatalogProvider):
    name = "swiggy_live"

    def __init__(self, ttl_seconds: float = 180.0) -> None:
        self._ttl = ttl_seconds
        self._cache: dict[str, tuple[float, list[ProviderItem]]] = {}

    def get_version(self, db: Optional[Session], context: Optional[dict[str, Any]] = None) -> str:
        ctx = context or {}
        rest_id = str(ctx.get("active_restaurant_id") or "")
        items = ctx.get("live_menu_items") or []
        return f"swiggy:{rest_id}:{len(items)}"

    def fetch_items(
        self,
        db: Optional[Session],
        context: Optional[dict[str, Any]] = None,
    ) -> list[ProviderItem]:
        ctx = context or {}
        rest_id = str(ctx.get("active_restaurant_id") or "default")
        now = time.monotonic()

        live_menu = ctx.get("live_menu_items")
        if isinstance(live_menu, list) and live_menu:
            items: list[ProviderItem] = []
            seen: set[str] = set()
            ver = self.get_version(db, ctx)
            for row in live_menu:
                name = str(row.get("name") or row.get("dish") or "").strip() if isinstance(row, dict) else str(row).strip()
                if name and name.lower() not in seen:
                    seen.add(name.lower())
                    items.append(
                        ProviderItem(
                            surface=name,
                            source="swiggy_live",
                            scope_id=rest_id,
                            popularity=1.2,
                            version=ver,
                        )
                    )
            self._cache[rest_id] = (now, items)
            return items

        cached = self._cache.get(rest_id)
        if cached and (now - cached[0]) < self._ttl:
            return cached[1]
        return []


# Default singleton providers so version/TTL caches persist across turns
DEFAULT_LOCAL_DISH_PROVIDER = LocalDishProvider()
DEFAULT_DABBA_PROVIDER = CampusDabbaProvider()
DEFAULT_SWIGGY_MCP_PROVIDER = SwiggyMcpProvider()
