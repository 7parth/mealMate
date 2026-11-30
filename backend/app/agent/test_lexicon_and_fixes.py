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
