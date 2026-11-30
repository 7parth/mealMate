"""Tests for language lexicons, transliterated commands, and Fixes 1-13."""

from __future__ import annotations

import pytest

from app.lang import LEXICONS, REQUIRED_KEYS, normalize_text


class TestFix1LexiconCompleteness:
    def test_every_key_exists_in_every_language_and_no_empty_replies(self):
        en_reply_keys = set(LEXICONS["en-IN"]["replies"].keys())
        for lang_code, lex in LEXICONS.items():
            missing = REQUIRED_KEYS - set(lex.keys())
            assert not missing, f"{lang_code} missing keys: {missing}"
            assert set(lex["replies"].keys()) == en_reply_keys, f"{lang_code} reply keys mismatch"
            for rkey, tmpl in lex["replies"].items():
                assert isinstance(tmpl, str) and tmpl.strip(), f"{lang_code}.replies.{rkey} is empty"


class TestFix2TransliteratedEnglishAndNormalization:
    @pytest.mark.parametrize("lang", ["hi-IN", "mr-IN"])
    def test_phonetic_devanagari_commands_present(self, lang: str):
        lex = LEXICONS[lang]
        assert any(w in lex["confirmOrder"] for w in ("कन्फर्म ऑर्डर", "कंफर्म ऑर्डर", "कॉन्फर्म ऑर्डर"))
        assert any(w in lex["checkout"] for w in ("चेकआउट", "चेकआऊट"))
        assert any(w in lex["cancel"] for w in ("कॅन्सल", "कैंसल"))
        assert any(w in lex["add"] for w in ("ॲड", "अॅड", "एड", "ऐड"))
        assert any(w in lex["remove"] for w in ("रिमूव्ह", "रिमूव"))
        assert "सेकंड" in lex["ordinals"]
        assert "फर्स्ट" in lex["ordinals"]
        assert "थर्ड" in lex["ordinals"]

    def test_normalize_text_unifies_digits_nfc_and_punctuation(self):
        assert normalize_text("  मला  २००!!  रुपयांच्या  ") == "मला 200 रुपयांच्या"


class TestFix3To12EndToEndFlow:
    def _fake_listing(self, lid: int, dish_name: str, rest_name: str, diet, price_paise: int = 15000):
        from types import SimpleNamespace
        from app.db.models import Platform, SpiceLevel
        return SimpleNamespace(
            id=lid,
            platform=Platform.swiggy,
            is_available=True,
            item_price_paise=price_paise,
            delivery_fee_paise=2000,
            platform_fee_paise=500,
            packaging_fee_paise=500,
            tax_paise=750,
            coupon_discount_paise=0,
            delivery_time_minutes=25,
            dish=SimpleNamespace(
                id=lid,
                name=dish_name,
                diet_type=diet,
                spice_level=SpiceLevel.medium,
                restaurant=SimpleNamespace(id=lid, name=rest_name, rating_tenths=43),
            ),
        )

    @pytest.mark.parametrize(
        "lang,query",
        [
            ("en-IN", "veg biryani under 200"),
            ("hi-IN", "मुझे 200 के अंदर वेज बिरयानी चाहिए"),
            ("mr-IN", "मला २०० रुपयांच्या आत व्हेज बिर्याणी हवी आहे"),
        ],
    )
    def test_veg_request_returns_only_veg_nothing_added_no_address(self, monkeypatch, lang: str, query: str):
        from app.agent.graph import default_state, run_turn
        from app.db.models import DietType
        from app.pricing.engine import calculate_total
        import app.agent.nodes as nodes_mod

        veg_bp = calculate_total(self._fake_listing(1, "Veg Biryani", "Shreyas", DietType.veg), 1)
        monkeypatch.setattr(nodes_mod, "search_and_rank", lambda *a, **kw: ([veg_bp], []))

        s = run_turn(default_state(language=lang), query, db=None)  # type: ignore[arg-type]
        assert s["prefer_veg"] is True
        assert s["cart"] == []
        assert s["current_address"] is None
        assert len(s["search_results"]) == 1
        assert s["search_results"][0]["dish"] == "Veg Biryani"

    def test_select_option_confirm_hostel_change_to_office_yes_keeps_veg(self):
        from app.agent.graph import default_state, run_turn
        from app.db.models import DietType

        veg_listing = self._fake_listing(1, "Veg Biryani", "Shreyas", DietType.veg)

        class FakeDB:
            def get(self, model, pk):
                return veg_listing

        state = default_state(language="en-IN")
        state["current_dish"] = "veg biryani"
        state["prefer_veg"] = True
        state["search_results"] = [
            {
                "listing_id": 1,
                "platform": "swiggy",
                "dish": "Veg Biryani",
                "restaurant": "Shreyas",
                "grand_total": 187.5,
                "delivery_time_minutes": 25,
                "rating": 4.3,
            }
        ]
        s1 = run_turn(state, "first", db=FakeDB())  # type: ignore[arg-type]
        assert "Deliver to Hostel?" in s1["response_text"]
        s2 = run_turn(s1, "Office", db=FakeDB())  # type: ignore[arg-type]
        assert "Deliver to Office?" in s2["response_text"]
        s3 = run_turn(s2, "yes", db=FakeDB())  # type: ignore[arg-type]
        assert s3["current_address"] == "Office"
        assert s3["prefer_veg"] is True
        assert len(s3["cart"]) == 1
        assert s3["cart"][0]["dish_name"] == "Veg Biryani"

    def test_add_paneer_searches_instead_of_incrementing_existing_cart(self, monkeypatch):
        from app.agent.graph import default_state, run_turn
        from app.db.models import DietType
        from app.pricing.engine import calculate_total
        import app.agent.nodes as nodes_mod

        paneer_bp = calculate_total(self._fake_listing(2, "Paneer Butter Masala", "Spice Garden", DietType.veg), 1)
        monkeypatch.setattr(nodes_mod, "search_and_rank", lambda *a, **kw: ([paneer_bp], []))

        state = default_state(language="en-IN")
        state["current_address"] = "Hostel"
        state["cart"] = [
            {
                "listing_id": 1,
                "platform": "swiggy",
                "dish_name": "Veg Biryani",
                "restaurant_name": "Shreyas",
                "quantity": 1,
                "grand_total_paise": 18750,
                "breakdown": {},
                "person_name": None,
            }
        ]
        s1 = run_turn(state, "add paneer", db=None)  # type: ignore[arg-type]
        assert s1["cart"][0]["dish_name"] == "Veg Biryani"
        assert s1["cart"][0]["quantity"] == 1
        assert s1["search_results"][0]["dish"] == "Paneer Butter Masala"

    def test_cross_restaurant_asks_replace_and_keeps_cart_until_yes(self):
        from app.agent.graph import default_state, run_turn
        from app.db.models import DietType

        other_listing = self._fake_listing(2, "Paneer Butter Masala", "Spice Garden", DietType.veg)

        class FakeDB:
            def get(self, model, pk):
                return other_listing

        state = default_state(language="en-IN")
        state["current_address"] = "Hostel"
        state["cart"] = [
            {
                "listing_id": 1,
                "platform": "swiggy",
                "dish_name": "Veg Biryani",
                "restaurant_name": "Shreyas",
                "quantity": 1,
                "grand_total_paise": 18750,
                "breakdown": {},
                "person_name": None,
            }
        ]
        state["search_results"] = [
            {
                "listing_id": 2,
                "platform": "swiggy",
                "dish": "Paneer Butter Masala",
                "restaurant": "Spice Garden",
                "grand_total": 187.5,
                "delivery_time_minutes": 25,
                "rating": 4.3,
            }
        ]
        s1 = run_turn(state, "first", db=FakeDB())  # type: ignore[arg-type]
        assert s1["pending_question"]["type"] == "replace_cart"
        assert s1["cart"][0]["restaurant_name"] == "Shreyas"

        s2 = run_turn(s1, "yes", db=FakeDB())  # type: ignore[arg-type]
        assert s2["pending_question"] is None
        assert len(s2["cart"]) == 1
        assert s2["cart"][0]["restaurant_name"] == "Spice Garden"

    @pytest.mark.parametrize("phrase", ["confirm order", "कन्फर्म ऑर्डर", "चेकआउट"])
    def test_confirm_order_and_phonetic_devanagari_readback(self, phrase: str):
        from app.agent.graph import default_state, run_turn

        state = default_state(language="mr-IN")
        state["current_address"] = "Hostel"
        state["cart"] = [
            {
                "listing_id": 1,
                "platform": "swiggy",
                "dish_name": "Veg Biryani",
                "restaurant_name": "Shreyas",
                "quantity": 1,
                "grand_total_paise": 18750,
                "breakdown": {},
                "person_name": None,
            }
        ]
        s = run_turn(state, phrase, db=None)  # type: ignore[arg-type]
        assert s["pending_confirmation"] is True
        assert "Hostel" in s["response_text"]

    @pytest.mark.parametrize(
        "phrase,expected_idx",
        [("second", 1), ("सेकंड", 1), ("फर्स्ट", 0), ("थर्ड", 2)],
    )
    def test_phonetic_ordinals(self, phrase: str, expected_idx: int):
        from app.agent.llm import ConversationContext, _rule_based_extract

        r = _rule_based_extract(phrase, ConversationContext(session_id="x", turn_history=[]))
        assert r.intent == "select_result"
        assert r.result_index == expected_idx

    @pytest.mark.parametrize("qty,expected_paise", [(1, 34100), (2, 68200), (3, 102300), (10, 341000)])
    def test_exact_integer_paise_arithmetic(self, qty: int, expected_paise: int):
        from app.pricing.engine import cart_line_total_paise

        assert cart_line_total_paise(34100, qty) == expected_paise

