"""Unit tests for multilingual intent parsing (EN/HI/MR + Devanagari digits)
and haversine geolocation distance ranking.
"""

from __future__ import annotations

import pytest

from app.agent.llm import ConversationContext, _rule_based_extract
from app.pricing.engine import calculate_total, haversine_km
from app.pricing.test_engine import make_dish, make_listing, make_restaurant
from app.seed.seed import RESTAURANT_COORDS


def _ctx(pending_confirmation: bool = False, dish: str | None = None) -> ConversationContext:
    return ConversationContext(
        session_id="test-i18n",
        turn_history=[],
        current_dish=dish,
        pending_confirmation=pending_confirmation,
    )


class TestMultilingualParser:
    def test_english_veg_biryani_under_200(self):
        r = _rule_based_extract("Veg biryani under 200", _ctx())
        assert r.intent == "search"
        assert r.dish_name == "veg biryani"
        assert r.budget_rupees == 200.0
        assert r.prefer_veg is True

    def test_hindi_paneer_under_150(self):
        r = _rule_based_extract("मुझे 150 के अंदर पनीर चाहिए", _ctx())
        assert r.intent == "search"
        assert r.dish_name == "paneer"
        assert r.budget_rupees == 150.0
        assert r.detected_language == "hi-IN"

    def test_marathi_devanagari_digits_veg_biryani_under_200(self):
        r = _rule_based_extract("मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे", _ctx())
        assert r.intent == "search"
        assert r.dish_name == "veg biryani"
        assert r.budget_rupees == 200.0
        assert r.prefer_veg is True
        assert r.detected_language == "mr-IN"

    @pytest.mark.parametrize("word", ["होय", "हो", "yes", "han", "ha", "haan", "hanji", "hahn", "ok", "kar do", "theek hai"])
    def test_confirmation_words(self, word: str):
        r = _rule_based_extract(word, _ctx(pending_confirmation=True))
        assert r.intent == "confirm_order"
        assert r.is_confirmation is True

    @pytest.mark.parametrize("word", ["नहीं", "नाही", "nhi", "nako", "mat karo"])
    def test_cancellation_words(self, word: str):
        r = _rule_based_extract(word, _ctx(pending_confirmation=True))
        assert r.intent == "cancel"
        assert r.is_cancellation is True

    def test_fuzzy_dish_typos(self):
        assert _rule_based_extract("veg biriyani", _ctx()).dish_name == "veg biryani"
        assert _rule_based_extract("paner tika", _ctx()).dish_name == "paneer tikka"

    def test_romanized_language_detection(self):
        r_hi = _rule_based_extract("mujhe veg biryani chahiye", _ctx())
        assert r_hi.detected_language == "hi-IN"
        r_mr = _rule_based_extract("mala veg biryani havi", _ctx())
        assert r_mr.detected_language == "mr-IN"

    def test_hostel_devanagari_not_mistaken_for_confirm(self):
        """'होस्टेल' contains 'हो' as a substring; must extract address, not confirm."""
        r = _rule_based_extract("होस्टेल", _ctx(pending_confirmation=True, dish="veg biryani"))
        assert r.is_confirmation is False
        assert r.intent == "set_address"
        assert r.address == "Hostel"

    @pytest.mark.parametrize("area", ["Hostel", "Home", "Office"])
    def test_short_address_chips(self, area: str):
        r = _rule_based_extract(area, _ctx(dish="masala dosa"))
        assert r.intent == "set_address"
        assert r.address == area


class TestLocationHaversine:
    def test_all_seed_restaurants_have_pune_coords(self):
        assert len(RESTAURANT_COORDS) == 8
        for name, (lat, lng) in RESTAURANT_COORDS.items():
            assert 18.0 <= lat <= 19.0, name
            assert 73.0 <= lng <= 74.5, name

    def test_haversine_known_pune_distance(self):
        # FC Road (18.5195, 73.8378) to Koregaon Park (18.5362, 73.8938) ~ 6.2 km
        d = haversine_km(18.5195, 73.8378, 18.5362, 73.8938)
        assert 5.5 < d < 7.0

    def test_price_eta_distance_tie_breaker(self):
        # Equal price and ETA -> nearer restaurant ranks first
        near = calculate_total(make_listing(id=1, item_price_paise=15000, delivery_time_minutes=30,
                                            dish=make_dish(restaurant=make_restaurant(id=1, name="Dosa Delight"))),
                               quantity=1, distance_km=1.2)
        far = calculate_total(make_listing(id=2, item_price_paise=15000, delivery_time_minutes=30,
                                           dish=make_dish(restaurant=make_restaurant(id=2, name="Biryani Express"))),
                              quantity=1, distance_km=8.5)
        ranked = sorted(
            [far, near],
            key=lambda bp: (bp.grand_total_paise, bp.delivery_time_minutes, bp.distance_km or float("inf"), -bp.rating_tenths),
        )
        assert ranked[0].restaurant_name == "Dosa Delight"
        assert ranked[0].to_rupees()["distance_km"] == 1.2
