"""Regression tests for numbered bug-fix tasks 1-10."""

from __future__ import annotations

import pytest

from app.agent.llm import (
    ConversationContext,
    _extract_budget,
    _extract_dish,
    _rule_based_extract,
    _strip_budget_phrases,
)
from app.pricing.engine import _dish_name_matches, calculate_total
from app.pricing.test_engine import make_dish, make_listing, make_restaurant


def _ctx(
    pending_confirmation: bool = False,
    dish: str | None = None,
    language: str = "en-IN",
) -> ConversationContext:
    return ConversationContext(
        session_id="test-bugfixes",
        turn_history=[],
        current_dish=dish,
        pending_confirmation=pending_confirmation,
    )


class TestFix1BudgetParsing:
    @pytest.mark.parametrize(
        "phrase,expected",
        [
            ("मुझे 150 के अंदर पनीर चाहिए", 150.0),
            ("under 150", 150.0),
            ("₹200 च्या आत", 200.0),
            ("मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे", 200.0),
            ("within 150", 150.0),
            ("below 150", 150.0),
            ("150 में", 150.0),
            ("max 200", 200.0),
        ],
    )
    def test_budget_patterns(self, phrase: str, expected: float):
        assert _extract_budget(phrase) == expected

    def test_budget_text_stripped_and_numbers_never_used_as_dish(self):
        stripped = _strip_budget_phrases("मुझे 150 के अंदर पनीर चाहिए")
        assert "150" not in stripped
        assert _extract_dish("150") is None
        r = _rule_based_extract("मुझे 150 के अंदर पनीर चाहिए", _ctx())
        assert r.budget_rupees == 150.0
        assert r.dish_name == "paneer"
        assert r.quantity is None


class TestFix2HardBudgetFilter:
    def test_only_final_total_within_budget_passes(self):
        # Item 120 + delivery 40 = 160 > 150 -> must NOT be within budget
        over_bp = calculate_total(
            make_listing(
                id=1,
                item_price_paise=12000,
                delivery_fee_paise=4000,
                platform_fee_paise=0,
                packaging_fee_paise=0,
                tax_paise=0,
                coupon_discount_paise=0,
                dish=make_dish(name="Paneer Butter Masala", restaurant=make_restaurant(id=1, name="R1")),
            ),
            quantity=1,
        )
        # Item 110 + delivery 20 = 130 <= 150 -> within budget
        within_bp = calculate_total(
            make_listing(
                id=2,
                item_price_paise=11000,
                delivery_fee_paise=2000,
                platform_fee_paise=0,
                packaging_fee_paise=0,
                tax_paise=0,
                dish=make_dish(name="Paneer Tikka", restaurant=make_restaurant(id=2, name="R2")),
            ),
            quantity=1,
        )
        budget_paise = 15000
        within = [b for b in (over_bp, within_bp) if b.grand_total_paise <= budget_paise]
        over = [b for b in (over_bp, within_bp) if b.grand_total_paise > budget_paise]
        assert [b.dish_name for b in within] == ["Paneer Tikka"]
        assert [b.dish_name for b in over] == ["Paneer Butter Masala"]
        assert all(b.platform.value == "swiggy" for b in within + over)


class TestFix3DishSynonymsAndRelevance:
    @pytest.mark.parametrize(
        "query,expected",
        [
            ("पनीर", "paneer"),
            ("व्हेज बिर्याणी", "veg biryani"),
            ("पोळी", "plain roti"),
            ("समोसा", "samosa"),
            ("चहा", "filter coffee"),
            ("चाय", "filter coffee"),
            ("डोसा", "masala dosa"),
            ("इडली", "idli sambar"),
            ("थाळी", "gujarati thali"),
        ],
    )
    def test_dish_synonyms(self, query: str, expected: str):
        assert _extract_dish(query) == expected

    def test_milk_and_raita_never_match_paneer(self):
        assert _dish_name_matches("Paneer Tikka", "paneer") is True
        assert _dish_name_matches("Paneer Frankie", "paneer") is True
        assert _dish_name_matches("Boondi Raita (150g)", "paneer") is False
        assert _dish_name_matches("Dryfruit Milk (150 ML)", "paneer") is False


class TestFix4RepeatedItemsAndQuantity:
    @pytest.mark.parametrize(
        "phrase,expected_intent",
        [
            ("add one more", "add_more"),
            ("one more", "add_more"),
            ("another", "add_more"),
            ("एक और", "add_more"),
            ("आणखी एक", "add_more"),
            ("double it", "double_qty"),
            ("remove one roti", "remove_one"),
            ("रोटी हटाओ", "remove_item"),
        ],
    )
    def test_quantity_and_remove_intents(self, phrase: str, expected_intent: str):
        r = _rule_based_extract(phrase, _ctx(dish="plain roti"))
        assert r.intent == expected_intent

    def test_make_it_3_and_devanagari_qty(self):
        r = _rule_based_extract("make it 3", _ctx(dish="veg biryani"))
        assert r.intent == "set_quantity"
        assert r.quantity == 3
        r_mr = _rule_based_extract("३ कर", _ctx(dish="plain roti"))
        assert r_mr.intent == "set_quantity"
        assert r_mr.quantity == 3
        r_roti = _rule_based_extract("add two rotis", _ctx())
        assert r_roti.dish_name == "plain roti"
        assert r_roti.quantity == 2


class TestFix5LanguageDetection:
    def test_hindi_marathi_english_detection(self):
        r_hi = _rule_based_extract("मुझे 150 के अंदर पनीर चाहिए", _ctx())
        assert r_hi.detected_language == "hi-IN"

        r_mr = _rule_based_extract("मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे", _ctx())
        assert r_mr.detected_language == "mr-IN"

        r_en = _rule_based_extract("Veg biryani under 200", _ctx())
        assert r_en.detected_language is None  # uses session switcher default (en-IN)


class TestFix6OptionSelectionAndFix7Context:
    @pytest.mark.parametrize(
        "phrase,expected_idx",
        [
            ("second one", 1),
            ("second", 1),
            ("2", 1),
            ("number 2", 1),
            ("2nd one", 1),
            ("the second one", 1),
            ("दूसरा", 1),
            ("दुसरा", 1),
            ("दुसरा वाला", 1),
            ("पहली वाली", 0),
            ("last one", -1),
        ],
    )
    def test_ordinals_and_positions(self, phrase: str, expected_idx: int):
        r = _rule_based_extract(phrase, _ctx(dish="paneer"))
        assert r.intent == "select_result"
        assert r.result_index == expected_idx

    def test_selection_with_spoken_quantity(self):
        r = _rule_based_extract("second one, two of them", _ctx(dish="paneer"))
        assert r.intent == "select_result"
        assert r.result_index == 1
        assert r.quantity == 2

    def test_food_food_keeps_context_without_wiping(self):
        from app.agent.graph import default_state, run_turn

        state = default_state(language="en-IN")
        state["current_dish"] = "paneer"
        state["search_results"] = [
            {
                "listing_id": 1,
                "platform": "swiggy",
                "dish": "Paneer Tikka",
                "restaurant": "Shreyas",
                "grand_total": 140.0,
                "delivery_time_minutes": 25,
                "rating": 4.3,
            }
        ]
        updated = run_turn(state, "food food", db=None)  # type: ignore[arg-type]
        assert len(updated["search_results"]) == 1
        assert "Still showing these options" in updated["response_text"]
        assert "Paneer Tikka" in updated["response_text"]





