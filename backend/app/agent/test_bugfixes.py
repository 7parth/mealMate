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

