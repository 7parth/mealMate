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
