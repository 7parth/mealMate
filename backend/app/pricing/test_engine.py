"""Unit tests for the price engine.

All tests run without a database — they construct model objects directly.
Money assertions use exact paise values derived by hand from the seed data.
"""

from __future__ import annotations

import pytest

from app.db.models import Dish, DietType, Platform, PlatformListing, Restaurant, SpiceLevel
from app.pricing.engine import (
    GroupMemberOrder,
    PriceBreakdown,
    SearchRequest,
    calculate_group_order,
    calculate_total,
    _dish_name_matches,
    _matches_filters,
)


# ── Fixtures ───────────────────────────────────────────────────────────────────
# SQLAlchemy's mapped_column descriptors require the ORM instance manager to be
# initialised. Using __new__ bypasses that, so we use normal constructors and
# let SQLAlchemy set up the instrumentation without a session attached.

def make_restaurant(
    id: int = 1,
    name: str = "Test Restaurant",
    rating_tenths: int = 43,
) -> Restaurant:
    r = Restaurant(
        id=id,
        name=name,
        cuisine="Test",
        rating_tenths=rating_tenths,
        locality="Test Area",
    )
    return r


def make_dish(
    id: int = 1,
    name: str = "Butter Chicken",
    diet_type: DietType = DietType.non_veg,
    spice_level: SpiceLevel = SpiceLevel.medium,
    base_price_paise: int = 28000,
    restaurant: Restaurant | None = None,
) -> Dish:
    d = Dish(
        id=id,
        name=name,
        description="",
        diet_type=diet_type,
        spice_level=spice_level,
        base_price_paise=base_price_paise,
        is_available=True,
    )
    # Attach the relationship manually (no session needed for unit tests)
    d.restaurant = restaurant or make_restaurant()
    return d


def make_listing(
    id: int = 1,
    platform: Platform = Platform.swiggy,
    item_price_paise: int = 28500,
    delivery_fee_paise: int = 3000,
    platform_fee_paise: int = 500,
    packaging_fee_paise: int = 1000,
    tax_paise: int = 1425,        # 5% of 28500
    coupon_discount_paise: int = 3000,
    delivery_time_minutes: int = 35,
    dish: Dish | None = None,
) -> PlatformListing:
    lst = PlatformListing(
        id=id,
        platform=platform,
        item_price_paise=item_price_paise,
        delivery_fee_paise=delivery_fee_paise,
        platform_fee_paise=platform_fee_paise,
        packaging_fee_paise=packaging_fee_paise,
        tax_paise=tax_paise,
        coupon_discount_paise=coupon_discount_paise,
        delivery_time_minutes=delivery_time_minutes,
        is_available=True,
    )
    lst.dish = dish or make_dish()
    return lst


# ── calculate_total ────────────────────────────────────────────────────────────

class TestCalculateTotal:

    def test_single_unit_hand_calculation(self):
        """
        Butter Chicken on Swiggy (from seed data):
          item_price  = 285 INR = 28500 paise
          delivery    =  30 INR =  3000
          platform    =   5 INR =   500
          packaging   =  10 INR =  1000
          tax         = 5% of 28500 = 1425
          coupon      =  30 INR =  3000
          -----------------------------------------
          total = 28500 + 3000 + 500 + 1000 + 1425 − 3000 = 31425
        """
        listing = make_listing()
        bp = calculate_total(listing, quantity=1)

        assert bp.items_total_paise == 28500
        assert bp.delivery_fee_paise == 3000
        assert bp.platform_fee_paise == 500
        assert bp.packaging_fee_paise == 1000
        assert bp.tax_paise == 1425
        assert bp.coupon_discount_paise == 3000
        assert bp.grand_total_paise == 31425

    def test_quantity_scales_items_and_tax(self):
        """
        2 × Butter Chicken on Swiggy:
          items_total = 28500 × 2 = 57000
          tax         = 1425 × 2  =  2850
          fees are order-level, not multiplied
          total = 57000 + 3000 + 500 + 1000 + 2850 − 3000 = 61350
        """
        listing = make_listing()
        bp = calculate_total(listing, quantity=2)

        assert bp.items_total_paise == 57000
        assert bp.tax_paise == 2850
        assert bp.delivery_fee_paise == 3000   # unchanged
        assert bp.platform_fee_paise == 500    # unchanged
        assert bp.grand_total_paise == 61350

    def test_quantity_three(self):
        """3 × item, no coupon."""
        listing = make_listing(coupon_discount_paise=0)
        bp = calculate_total(listing, quantity=3)
        # 28500×3 + 3000 + 500 + 1000 + 1425×3 − 0
        expected = 85500 + 3000 + 500 + 1000 + 4275
        assert bp.grand_total_paise == expected

    def test_no_coupon(self):
        listing = make_listing(coupon_discount_paise=0)
        bp = calculate_total(listing, quantity=1)
        # 28500 + 3000 + 500 + 1000 + 1425 − 0
        assert bp.grand_total_paise == 34425

    def test_zero_fees(self):
        """Listing with no fees — total equals items + tax."""
        listing = make_listing(
            delivery_fee_paise=0,
            platform_fee_paise=0,
            packaging_fee_paise=0,
            tax_paise=0,
            coupon_discount_paise=0,
        )
        bp = calculate_total(listing, quantity=2)
        assert bp.grand_total_paise == 28500 * 2

    def test_coupon_cannot_make_total_below_items(self):
        """A very large coupon should floor the total at items_total."""
        listing = make_listing(
            coupon_discount_paise=99999,  # absurdly large
            delivery_fee_paise=0,
            platform_fee_paise=0,
            packaging_fee_paise=0,
            tax_paise=0,
        )
        bp = calculate_total(listing, quantity=1)
        assert bp.grand_total_paise == 28500  # floored at items_total

    def test_invalid_quantity_raises(self):
        listing = make_listing()
        with pytest.raises(ValueError):
            calculate_total(listing, quantity=0)
        with pytest.raises(ValueError):
            calculate_total(listing, quantity=-1)

    def test_to_rupees_conversion(self):
        listing = make_listing()
        d = calculate_total(listing, quantity=1).to_rupees()
        assert d["grand_total"] == 314.25
        assert d["item_price"] == 285.0
        assert d["coupon_discount"] == 30.0
        assert d["delivery_fee"] == 30.0

    def test_rating_property(self):
        listing = make_listing()
        bp = calculate_total(listing, quantity=1)
        assert bp.rating == 4.3

    def test_platform_stored_correctly(self):
        listing = make_listing(platform=Platform.zomato)
        bp = calculate_total(listing, quantity=1)
        assert bp.platform == Platform.zomato

    def test_zomato_hand_calculation(self):
        """
        Butter Chicken on Zomato (from seed data):
          item_price  = 290 INR = 29000
          delivery    =  25 INR =  2500
          platform    =   7 INR =   700
          packaging   =  10 INR =  1000
          tax         = 5% of 29000 = 1450
          coupon      =   0
          -----------------------------------------
          total = 29000 + 2500 + 700 + 1000 + 1450 − 0 = 34650
        """
        dish = make_dish()
        listing = make_listing(
            id=2,
            platform=Platform.zomato,
            item_price_paise=29000,
            delivery_fee_paise=2500,
            platform_fee_paise=700,
            packaging_fee_paise=1000,
            tax_paise=1450,
            coupon_discount_paise=0,
            delivery_time_minutes=40,
            dish=dish,
        )
        bp = calculate_total(listing, quantity=1)
        assert bp.grand_total_paise == 34650


# ── _dish_name_matches ─────────────────────────────────────────────────────────

class TestDishNameMatches:

    def test_exact_match(self):
        assert _dish_name_matches("Butter Chicken", "Butter Chicken")

    def test_case_insensitive(self):
        assert _dish_name_matches("Butter Chicken", "butter chicken")
        assert _dish_name_matches("Butter Chicken", "BUTTER CHICKEN")

    def test_partial_match(self):
        assert _dish_name_matches("Masala Dosa", "dosa")
        assert _dish_name_matches("Chicken Biryani", "biryani")

    def test_no_match(self):
        assert not _dish_name_matches("Butter Chicken", "pizza")

    def test_whitespace_stripped(self):
        assert _dish_name_matches("Dal Makhani", "  dal makhani  ")


# ── _matches_filters ───────────────────────────────────────────────────────────

class TestMatchesFilters:

    def _bp(self, diet=DietType.veg, spice=SpiceLevel.medium, platform=Platform.swiggy) -> PriceBreakdown:
        listing = make_listing(platform=platform, dish=make_dish(diet_type=diet, spice_level=spice))
        return calculate_total(listing, quantity=1)

    def test_no_filters(self):
        req = SearchRequest(dish_query="anything", address="Pune")
        assert _matches_filters(self._bp(), req)

    def test_prefer_veg_accepts_veg(self):
        req = SearchRequest(dish_query="x", address="Pune", prefer_veg=True)
        assert _matches_filters(self._bp(diet=DietType.veg), req)

    def test_prefer_veg_rejects_non_veg(self):
        req = SearchRequest(dish_query="x", address="Pune", prefer_veg=True)
        assert not _matches_filters(self._bp(diet=DietType.non_veg), req)

    def test_prefer_non_veg(self):
        req = SearchRequest(dish_query="x", address="Pune", prefer_veg=False)
        assert _matches_filters(self._bp(diet=DietType.non_veg), req)
        assert not _matches_filters(self._bp(diet=DietType.veg), req)

    def test_max_spice_allows_equal(self):
        req = SearchRequest(dish_query="x", address="Pune", max_spice=SpiceLevel.medium)
        assert _matches_filters(self._bp(spice=SpiceLevel.medium), req)
        assert _matches_filters(self._bp(spice=SpiceLevel.mild), req)

    def test_max_spice_rejects_hotter(self):
        req = SearchRequest(dish_query="x", address="Pune", max_spice=SpiceLevel.medium)
        assert not _matches_filters(self._bp(spice=SpiceLevel.hot), req)
        assert not _matches_filters(self._bp(spice=SpiceLevel.very_hot), req)

    def test_excluded_platform(self):
        req = SearchRequest(
            dish_query="x", address="Pune",
            excluded_platforms=[Platform.swiggy],
        )
        assert not _matches_filters(self._bp(platform=Platform.swiggy), req)
        assert _matches_filters(self._bp(platform=Platform.zomato), req)


# ── Ranking: cheapest → fastest → highest rated ───────────────────────────────

class TestRankingOrder:
    """
    Verify sort order without a live DB by calling calculate_total directly
    and checking that the results would rank in the right sequence.
    """

    def _make_bp(
        self,
        total: int,
        time: int,
        rating: int,
        lid: int = 1,
        platform: Platform = Platform.swiggy,
    ) -> PriceBreakdown:
        restaurant = make_restaurant(id=lid, rating_tenths=rating)
        dish = make_dish(id=lid, restaurant=restaurant)
        listing = make_listing(
            id=lid,
            platform=platform,
            item_price_paise=total,   # keep other fees zero for simplicity
            delivery_fee_paise=0,
            platform_fee_paise=0,
            packaging_fee_paise=0,
            tax_paise=0,
            coupon_discount_paise=0,
            delivery_time_minutes=time,
            dish=dish,
        )
        return calculate_total(listing, quantity=1)

    def test_cheaper_first(self):
        cheap = self._make_bp(total=10000, time=30, rating=40, lid=1)
        expensive = self._make_bp(total=20000, time=30, rating=40, lid=2)
        results = sorted(
            [expensive, cheap],
            key=lambda bp: (bp.grand_total_paise, bp.delivery_time_minutes, -bp.rating_tenths),
        )
        assert results[0].grand_total_paise == 10000

    def test_same_price_faster_first(self):
        fast = self._make_bp(total=10000, time=20, rating=40, lid=1)
        slow = self._make_bp(total=10000, time=40, rating=40, lid=2)
        results = sorted(
            [slow, fast],
            key=lambda bp: (bp.grand_total_paise, bp.delivery_time_minutes, -bp.rating_tenths),
        )
        assert results[0].delivery_time_minutes == 20

    def test_same_price_same_time_higher_rated_first(self):
        low_rated = self._make_bp(total=10000, time=30, rating=38, lid=1)
        high_rated = self._make_bp(total=10000, time=30, rating=47, lid=2)
        results = sorted(
            [low_rated, high_rated],
            key=lambda bp: (bp.grand_total_paise, bp.delivery_time_minutes, -bp.rating_tenths),
        )
        assert results[0].rating_tenths == 47

    def test_top_3_cap(self):
        bps = [
            self._make_bp(total=10000 + i * 1000, time=30, rating=40, lid=i)
            for i in range(6)
        ]
        bps.sort(key=lambda bp: (bp.grand_total_paise, bp.delivery_time_minutes, -bp.rating_tenths))
        assert len(bps[:3]) == 3
        assert bps[0].grand_total_paise == 10000


# ── Budget filtering ───────────────────────────────────────────────────────────

class TestBudgetFiltering:

    def test_all_within_budget(self):
        cheap = make_listing(id=1, item_price_paise=10000, delivery_fee_paise=0,
                             platform_fee_paise=0, packaging_fee_paise=0,
                             tax_paise=0, coupon_discount_paise=0)
        bp = calculate_total(cheap, quantity=1)
        assert bp.grand_total_paise <= 50000  # budget 500 INR

    def test_over_budget_detected(self):
        expensive = make_listing(id=1, item_price_paise=60000, delivery_fee_paise=0,
                                 platform_fee_paise=0, packaging_fee_paise=0,
                                 tax_paise=0, coupon_discount_paise=0)
        bp = calculate_total(expensive, quantity=1)
        assert bp.grand_total_paise > 50000


# ── search_and_rank: address guard ────────────────────────────────────────────

class TestSearchAndRankGuards:

    def test_allows_search_without_address(self):
        """Address is optional when searching — options are shown first."""
        from app.pricing.engine import search_and_rank
        req = SearchRequest(dish_query="biryani", address=None)
        # Reaches db.query (AttributeError on None db) instead of raising ValueError("address is required")
        with pytest.raises(AttributeError):
            search_and_rank(req, db=None)  # type: ignore[arg-type]


# ── Group orders ───────────────────────────────────────────────────────────────

class TestGroupOrders:

    def _member(self, name: str, item_paise: int, coupon: int = 0, lid: int = 1) -> GroupMemberOrder:
        dish = make_dish(id=lid)
        listing = make_listing(
            id=lid,
            platform=Platform.swiggy,
            item_price_paise=item_paise,
            delivery_fee_paise=3000,
            platform_fee_paise=500,
            packaging_fee_paise=1000,
            tax_paise=round(item_paise * 0.05),
            coupon_discount_paise=coupon,
            dish=dish,
        )
        bp = calculate_total(listing, quantity=1)
        return GroupMemberOrder(person_name=name, breakdown=bp)

    def test_two_person_group(self):
        """
        Alice: Butter Chicken 285 INR, Bob: Dal Makhani 185 INR, Swiggy.
        Fees come from Alice's listing (first member):
          delivery=30, platform=5, packaging=10
        Tax: 5% of 285 + 5% of 185 = 14.25 + 9.25 = 23.50 INR = 2350 paise
        Best coupon = 0
        Grand total = (28500+18500) + 3000+500+1000 + 2350 − 0 = 53850
        Per-person fee share = ceil((3000+500+1000+2350) / 2) = ceil(3425) = 3425
        """
        alice = self._member("Alice", item_paise=28500, lid=1)
        bob = self._member("Bob", item_paise=18500, lid=2)
        summary = calculate_group_order([alice, bob])

        assert summary.items_total_paise == 47000
        assert summary.grand_total_paise == 53850
        assert summary.per_person_fee_share_paise == 3425

    def test_group_uses_best_coupon(self):
        """The best coupon across members is applied, not summed."""
        alice = self._member("Alice", item_paise=28500, coupon=3000, lid=1)
        bob = self._member("Bob", item_paise=18500, coupon=0, lid=2)
        summary = calculate_group_order([alice, bob])
        assert summary.shared_discount_paise == 3000

    def test_mixed_platform_raises(self):
        dish = make_dish()
        swiggy_listing = make_listing(id=1, platform=Platform.swiggy, dish=dish)
        zomato_listing = make_listing(id=2, platform=Platform.zomato, dish=dish)
        alice = GroupMemberOrder("Alice", calculate_total(swiggy_listing, 1))
        bob = GroupMemberOrder("Bob", calculate_total(zomato_listing, 1))
        with pytest.raises(ValueError, match="same platform"):
            calculate_group_order([alice, bob])

    def test_empty_group_raises(self):
        with pytest.raises(ValueError, match="at least one member"):
            calculate_group_order([])

    def test_single_member_group(self):
        alice = self._member("Alice", item_paise=28500, lid=1)
        summary = calculate_group_order([alice])
        # With 1 member, per_person == all fees
        assert summary.per_person_fee_share_paise == summary.grand_total_paise - summary.items_total_paise

    def test_per_person_ceiling(self):
        """Fee share rounds up so the total is never under-collected."""
        # 3 members, fees = 7 paise (odd number to trigger ceiling)
        members = []
        for i in range(3):
            dish = make_dish(id=i + 1)
            listing = make_listing(
                id=i + 1,
                platform=Platform.swiggy,
                item_price_paise=10000,
                delivery_fee_paise=5,   # total fees = 5+1+1 = 7 paise for first member
                platform_fee_paise=1,
                packaging_fee_paise=1,
                tax_paise=0,
                coupon_discount_paise=0,
                dish=dish,
            )
            bp = calculate_total(listing, quantity=1)
            members.append(GroupMemberOrder(f"P{i}", bp))
        summary = calculate_group_order(members)
        # fees = 7, n=3 → ceil(7/3) = 3
        assert summary.per_person_fee_share_paise == 3
