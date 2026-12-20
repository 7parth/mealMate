"""Unit tests for Catalog-Grounded N-Best + Phonetic ASR Error Correction."""

from __future__ import annotations

from app.agent.asr_corrector import CatalogPhoneticIndex


SAMPLE_CATALOG = [
    "Veg Biryani",
    "Chicken Biryani",
    "Paneer Tikka",
    "Masala Dosa",
    "Veg Burger",
    "Hakka Noodles",
    "Butter Chicken",
    "Dal Makhani",
]


def test_phonetic_grounding_fixes_homophones_from_catalog():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)

    assert idx.resolve("Which Biryani") == "veg biryani"
    assert idx.resolve("wedge biryani under 200") == "veg biryani under 200"
    assert idx.resolve("witch burger please") == "veg burger please"
    assert idx.resolve("masala those") == "masala dosa"
    assert idx.resolve("panini tikka") == "paneer tikka"


def test_phonetic_grounding_does_not_rewrite_conversational_phrases():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)

    assert idx.resolve("which one is best") == "which one is best"
    assert idx.resolve("show me options under 200") == "show me options under 200"
    assert idx.resolve("confirm order please") == "confirm order please"


def test_nbest_rescoring_promotes_catalog_hypothesis():
    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)

    corrected = idx.resolve(
        "order pitch biryani",
        alternatives=["order pitch biryani", "order veg biryani", "order rich biryani"],
    )
    assert corrected == "order veg biryani"


def test_devanagari_and_mixed_script_phonetics():
    from app.agent.phonetics import phonetic_encode, script_of

    assert script_of("व्हेज बिर्याणी") == "devanagari"
    assert script_of("व्हेज बिर्याणी under 200") == "mixed"
    assert phonetic_encode("व्हेज बिर्याणी") != ""

    idx = CatalogPhoneticIndex(SAMPLE_CATALOG)
    assert idx.resolve("व्हेज बिर्याणी") == "veg biryani"
    assert idx.resolve("व्हेज बिर्याणी under 200") == "veg biryani under 200"
    assert idx.resolve("मसाला डोसा") == "masala dosa"
