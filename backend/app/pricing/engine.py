"""Price engine for MealMate AI.

RULE: Only this module does price arithmetic. The LLM never touches numbers.

Formula (all values in integer paise):
    total = (item_price × quantity) + delivery_fee + platform_fee
            + packaging_fee + tax - coupon_discount

Tax is stored pre-computed per listing (5% GST on item_price × 1 unit).
For quantity > 1 we scale tax proportionally.

Ranking: cheapest total first, then shortest delivery time, then highest rating.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from sqlalchemy.orm import Session

from app.db.models import Dish, DietType, Platform, PlatformListing, Restaurant, SpiceLevel


# ── Haversine distance (km) ────────────────────────────────────────────────────

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance in km between two lat/lng points."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ── Value objects ──────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class PriceBreakdown:
    """Immutable price breakdown for one listing at a given quantity."""
    listing_id: int
    platform: Platform
    dish_id: int
    dish_name: str
    restaurant_id: int
    restaurant_name: str
    quantity: int
    diet_type: DietType
    spice_level: SpiceLevel
    delivery_time_minutes: int
    rating_tenths: int           # e.g. 44 means 4.4 stars

    # All money in paise
    item_price_paise: int        # per-unit price
    items_total_paise: int       # item_price × quantity
    delivery_fee_paise: int
    platform_fee_paise: int
    packaging_fee_paise: int
    tax_paise: int               # scaled by quantity
    coupon_discount_paise: int
    grand_total_paise: int

    # Optional distance from user (None when no geolocation provided)
    distance_km: Optional[float] = None

    @property
    def rating(self) -> float:
        return self.rating_tenths / 10

    def to_rupees(self) -> dict:
        """Return a human-readable dict with values in rupees (float)."""
        def r(p: int) -> float:
            return round(p / 100, 2)
        d = {
            "platform": self.platform.value,
            "dish": self.dish_name,
            "restaurant": self.restaurant_name,
            "quantity": self.quantity,
            "item_price": r(self.item_price_paise),
            "items_total": r(self.items_total_paise),
            "delivery_fee": r(self.delivery_fee_paise),
            "platform_fee": r(self.platform_fee_paise),
            "packaging_fee": r(self.packaging_fee_paise),
            "tax": r(self.tax_paise),
            "coupon_discount": r(self.coupon_discount_paise),
            "grand_total": r(self.grand_total_paise),
            "delivery_time_minutes": self.delivery_time_minutes,
            "rating": self.rating,
        }
        if self.distance_km is not None:
            d["distance_km"] = round(self.distance_km, 1)
        return d


@dataclass
class SearchRequest:
    """Everything the agent has collected so far for a single-item search."""
    dish_query: str                          # free-text name from user
    quantity: int = 1
    address: Optional[str] = None           # required before ranking
    budget_paise: Optional[int] = None      # None = no limit
    prefer_veg: Optional[bool] = None       # None = no preference
    max_spice: Optional[SpiceLevel] = None  # None = no limit
    excluded_platforms: list[Platform] = field(default_factory=list)


# ── Core calculation ───────────────────────────────────────────────────────────

def cart_line_total_paise(unit_final_paise: int, quantity: int) -> int:
    """Exact integer-paise line total (no float rounding drift): e.g. 3 x 34100 = 102300."""
    if quantity < 1:
        raise ValueError(f"quantity must be >= 1, got {quantity}")
    return int(unit_final_paise) * int(quantity)


def calculate_total(listing: PlatformListing, quantity: int, distance_km: Optional[float] = None) -> PriceBreakdown:
    """
    Compute the full price breakdown for one listing at the given quantity.

    Tax stored in the DB is for 1 unit.  We scale it linearly for quantity > 1.
    Delivery fee, platform fee, packaging, and coupon are order-level (not per
    unit) so they are NOT multiplied by quantity.
    distance_km is computed by the caller from haversine; None when no geolocation.
    """
    if quantity < 1:
        raise ValueError(f"quantity must be >= 1, got {quantity}")

    dish: Dish = listing.dish
    restaurant: Restaurant = dish.restaurant

    items_total = listing.item_price_paise * quantity
    tax_scaled = listing.tax_paise * quantity   # proportional scale

    grand_total = (
        items_total
        + listing.delivery_fee_paise
        + listing.platform_fee_paise
        + listing.packaging_fee_paise
        + tax_scaled
        - listing.coupon_discount_paise
    )

    # Grand total must never go below items_total (coupon can't exceed fees)
    grand_total = max(grand_total, items_total)

    return PriceBreakdown(
        listing_id=listing.id,
        platform=listing.platform,
        dish_id=dish.id,
        dish_name=dish.name,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        quantity=quantity,
        diet_type=dish.diet_type,
        spice_level=dish.spice_level,
        delivery_time_minutes=listing.delivery_time_minutes,
        rating_tenths=restaurant.rating_tenths,
        item_price_paise=listing.item_price_paise,
        items_total_paise=items_total,
        delivery_fee_paise=listing.delivery_fee_paise,
        platform_fee_paise=listing.platform_fee_paise,
        packaging_fee_paise=listing.packaging_fee_paise,
        tax_paise=tax_scaled,
        coupon_discount_paise=listing.coupon_discount_paise,
        grand_total_paise=grand_total,
        distance_km=distance_km,
    )


# ── Search + rank ──────────────────────────────────────────────────────────────

def _matches_filters(bp: PriceBreakdown, req: SearchRequest) -> bool:
    """Return True if the breakdown satisfies all user filters."""
    if req.prefer_veg is True and bp.diet_type != DietType.veg:
        return False
    if req.prefer_veg is False and bp.diet_type != DietType.non_veg:
        return False
    if req.max_spice is not None:
        spice_order = [SpiceLevel.mild, SpiceLevel.medium, SpiceLevel.hot, SpiceLevel.very_hot]
        if spice_order.index(bp.spice_level) > spice_order.index(req.max_spice):
            return False
    if bp.platform in req.excluded_platforms:
        return False
    return True


def _dish_name_matches(dish_name: str, query: str) -> bool:
    """Case-insensitive substring match — no fuzzy logic, no LLM."""
    return query.strip().lower() in dish_name.strip().lower()


def search_and_rank(
    req: SearchRequest,
    db: Session,
    available_platforms: Optional[list[Platform]] = None,
    user_coords: Optional[tuple[float, float]] = None,
) -> tuple[list[PriceBreakdown], list[PriceBreakdown]]:
    """
    Search for dishes matching req.dish_query, compute totals, apply filters,
    and rank results.

    Args:
        req: SearchRequest with dish name, quantity, filters.
        db: SQLAlchemy session.
        available_platforms: Which platforms are up. None means both.
        user_coords: (lat, lng) from browser geolocation. When provided,
            distance_km is computed via haversine and used as a tie-breaker
            after price and ETA. Coordinates are never stored.

    Returns:
        (within_budget, over_budget)
        - within_budget: up to 3 results sorted by (total, time, distance, -rating)
        - over_budget: sorted by same key; non-empty only when within_budget
          is empty and a budget was set — to offer "closest option"

    Raises:
        ValueError if address is missing (required before ranking per spec).
    """
    if available_platforms is None:
        available_platforms = [Platform.swiggy]

    # Fetch all matching listings in one query with eager-loaded relationships
    # (avoids N+1 round trips to Neon which adds ~80ms per lazy load)
    from sqlalchemy.orm import joinedload as _joinedload
    listings = (
        db.query(PlatformListing)
        .options(
            _joinedload(PlatformListing.dish).joinedload(Dish.restaurant)
        )
        .join(PlatformListing.dish)
        .join(Dish.restaurant)
        .filter(
            PlatformListing.is_available.is_(True),
            Dish.is_available.is_(True),
            PlatformListing.platform.in_(available_platforms),
        )
        .all()
    )

    # Filter by dish name match
    matching = [
        lst for lst in listings
        if _dish_name_matches(lst.dish.name, req.dish_query)
    ]

    # Compute totals (with optional distance for each restaurant)
    from app.seed.seed import RESTAURANT_COORDS

    def _dist(listing: PlatformListing) -> Optional[float]:
        if user_coords is None:
            return None
        rest = listing.dish.restaurant
        rlat = getattr(rest, "lat", None)
        rlng = getattr(rest, "lng", None)
        if rlat is not None and rlng is not None:
            return haversine_km(user_coords[0], user_coords[1], rlat, rlng)
        coords = RESTAURANT_COORDS.get(rest.name)
        if coords is None:
            return None
        return haversine_km(user_coords[0], user_coords[1], coords[0], coords[1])

    breakdowns = [calculate_total(lst, req.quantity, distance_km=_dist(lst)) for lst in matching]

    # Apply preference filters
    breakdowns = [bp for bp in breakdowns if _matches_filters(bp, req)]

    # Sort: cheapest → fastest → nearest (if coords) → highest rated
    breakdowns.sort(key=lambda bp: (
        bp.grand_total_paise,
        bp.delivery_time_minutes,
        bp.distance_km if bp.distance_km is not None else float('inf'),
        -bp.rating_tenths,
    ))

    if req.budget_paise is None:
        return breakdowns[:3], []

    within = [bp for bp in breakdowns if bp.grand_total_paise <= req.budget_paise]
    over = [bp for bp in breakdowns if bp.grand_total_paise > req.budget_paise]

    if within:
        return within[:3], []

    # None within budget — return the cheapest option as a "closest" suggestion
    return [], over[:1]


# ── Group order helpers ────────────────────────────────────────────────────────

@dataclass
class GroupMemberOrder:
    person_name: str
    breakdown: PriceBreakdown


@dataclass
class GroupOrderSummary:
    members: list[GroupMemberOrder]
    platform: Platform

    # Totals in paise
    items_total_paise: int
    shared_delivery_fee_paise: int
    shared_platform_fee_paise: int
    shared_packaging_fee_paise: int
    shared_tax_paise: int
    shared_discount_paise: int
    grand_total_paise: int
    per_person_fee_share_paise: int   # (all fees − discounts) / n members


def calculate_group_order(members: list[GroupMemberOrder]) -> GroupOrderSummary:
    """
    Merge multiple single-item breakdowns into one group order.

    Rules (from spec):
    - All members must be on the same platform.
    - Items are summed.
    - Fees (delivery, platform, packaging) are taken from the first item
      (they're order-level, not per-item) and split equally per person.
    - Tax scales with items (already in each breakdown).
    - Coupons: take the largest single coupon across all items.
    - Per-person share = (all fees + taxes − coupon) / n, rounded up.
    """
    if not members:
        raise ValueError("group order must have at least one member")

    platforms = {m.breakdown.platform for m in members}
    if len(platforms) > 1:
        raise ValueError(
            f"all group members must be on the same platform, got {platforms}"
        )

    platform = members[0].breakdown.platform
    n = len(members)

    items_total = sum(m.breakdown.items_total_paise for m in members)
    tax_total = sum(m.breakdown.tax_paise for m in members)

    # Order-level fees come from first item (they don't multiply per member)
    first = members[0].breakdown
    delivery = first.delivery_fee_paise
    platform_fee = first.platform_fee_paise
    packaging = first.packaging_fee_paise

    # Best coupon across all items
    best_coupon = max(m.breakdown.coupon_discount_paise for m in members)

    grand_total = (
        items_total + delivery + platform_fee + packaging + tax_total - best_coupon
    )
    grand_total = max(grand_total, items_total)

    fees_only = delivery + platform_fee + packaging + tax_total - best_coupon
    # ceil division so total is never under-collected
    per_person = -(-fees_only // n)   # integer ceiling

    return GroupOrderSummary(
        members=members,
        platform=platform,
        items_total_paise=items_total,
        shared_delivery_fee_paise=delivery,
        shared_platform_fee_paise=platform_fee,
        shared_packaging_fee_paise=packaging,
        shared_tax_paise=tax_total,
        shared_discount_paise=best_coupon,
        grand_total_paise=grand_total,
        per_person_fee_share_paise=per_person,
    )


@dataclass(frozen=True)
class DabbaPriceBreakdown:
    """All-inclusive Campus Dabba (or food_order) total breakdown in integer paise."""

    total_paise: int
    all_inclusive: bool
    food_paise: int = 0
    delivery_paise: int = 0
    platform_fee_paise: int = 0
    packaging_paise: int = 0
    tax_paise: int = 0
    coupon_paise: int = 0
    included_components: Optional[dict[str, int]] = None


def _plan_attr(plan: object, key: str):
    if isinstance(plan, dict):
        return plan.get(key)
    return getattr(plan, key, None)


def compute_total(
    items: Optional[list] = None,
    mode: str = "food_order",
    plan: Optional[object] = None,
    credits_balance_paise: int = 0,
) -> DabbaPriceBreakdown:
    """Compute price-locked Dabba total (all_inclusive=True, zero legacy fee fields) or food_order total."""
    if mode == "dabba":
        if plan is None or not _plan_attr(plan, "all_inclusive"):
            raise ValueError("Dabba mode requires an all_inclusive meal plan")
        per_meal = int(_plan_attr(plan, "price_per_meal_paise"))
        meals = int(_plan_attr(plan, "days_per_week") or (len(items) if items else 5))
        total = per_meal * meals
        kitchen_share = (total * 72) // 100
        logistics = (total * 15) // 100
        packaging = (total * 7) // 100
        tax = total - (kitchen_share + logistics + packaging)
        return DabbaPriceBreakdown(
            total_paise=total,
            all_inclusive=True,
            food_paise=0,
            delivery_paise=0,
            platform_fee_paise=0,
            packaging_paise=0,
            tax_paise=0,
            coupon_paise=0,
            included_components={
                "kitchen_share_paise": kitchen_share,
                "logistics_paise": logistics,
                "packaging_paise": packaging,
                "tax_paise": tax,
            },
        )

    item_list = items or []
    food = sum(int(_plan_attr(it, "items_total_paise") or 0) for it in item_list)
    delivery = sum(int(_plan_attr(it, "delivery_fee_paise") or 0) for it in item_list)
    platform_fee = sum(int(_plan_attr(it, "platform_fee_paise") or 0) for it in item_list)
    packaging = sum(int(_plan_attr(it, "packaging_fee_paise") or 0) for it in item_list)
    tax = sum(int(_plan_attr(it, "tax_paise") or 0) for it in item_list)
    coupon = sum(int(_plan_attr(it, "coupon_discount_paise") or 0) for it in item_list)
    total = max(0, food + delivery + platform_fee + packaging + tax - coupon)
    return DabbaPriceBreakdown(
        total_paise=total,
        all_inclusive=False,
        food_paise=food,
        delivery_paise=delivery,
        platform_fee_paise=platform_fee,
        packaging_paise=packaging,
        tax_paise=tax,
        coupon_paise=coupon,
        included_components=None,
    )
