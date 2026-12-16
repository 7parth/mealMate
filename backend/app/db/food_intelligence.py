"""Food Intelligence structured culinary, dietary, nutrition, and pairing metadata.

Follows Swiggy Bytes Food Intelligence + ACM RecSys constraint verification:
keeps deterministic Jain / No-Onion-Garlic / calorie / protein / meal-slot / pairing
tags without modifying core SQLAlchemy schema or requiring external paid APIs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class DishIntelligence:
    meal_slots: tuple[str, ...]
    jain_safe: bool
    no_onion_garlic_safe: bool
    calories: int
    protein_g: int
    mood_tags: tuple[str, ...]
    pairs_with: tuple[str, ...] = ()
    alpha_prior: float = 3.0   # Beta prior successes (conversions)
    beta_prior: float = 12.0   # Beta prior failures (non-clicks)


# Curated per-dish intelligence covering all seeded Swiggy dishes
DISH_INTELLIGENCE: dict[str, DishIntelligence] = {
    # Spice Garden (North Indian)
    "Butter Chicken": DishIntelligence(("lunch", "dinner"), False, False, 520, 31, ("comfort", "rich", "creamy", "high_protein"), ("Garlic Naan", "Plain Roti"), 7.0, 14.0),
    "Dal Makhani": DishIntelligence(("lunch", "dinner"), False, False, 390, 15, ("comfort", "creamy", "filling"), ("Garlic Naan", "Plain Roti"), 5.5, 13.0),
    "Paneer Tikka": DishIntelligence(("snacks", "dinner"), False, False, 340, 22, ("high_protein", "tandoori", "smoky", "light"), ("Garlic Naan", "Raita"), 6.0, 13.0),
    "Paneer Butter Masala": DishIntelligence(("lunch", "dinner"), True, True, 440, 18, ("comfort", "creamy", "rich"), ("Garlic Naan", "Plain Roti"), 6.5, 13.0),
    "Veg Biryani": DishIntelligence(("lunch", "dinner"), False, False, 420, 12, ("aromatic", "filling", "spicy"), ("Raita", "Filter Coffee"), 7.0, 12.0),
    "Chicken Biryani": DishIntelligence(("lunch", "dinner"), False, False, 540, 28, ("aromatic", "filling", "high_protein", "spicy"), ("Raita",), 8.0, 13.0),
    "Garlic Naan": DishIntelligence(("lunch", "dinner"), False, False, 240, 6, ("bread", "side", "crispy"), ("Butter Chicken", "Paneer Butter Masala", "Dal Makhani"), 5.0, 12.0),

    # Dosa Delight (South Indian)
    "Masala Dosa": DishIntelligence(("breakfast", "snacks", "lunch"), False, False, 320, 8, ("crispy", "light", "classic", "quick_bite"), ("Filter Coffee", "Idli Sambar"), 8.5, 12.0),
    "Idli Sambar": DishIntelligence(("breakfast", "snacks"), True, True, 220, 9, ("light", "steamed", "healthy", "comfort"), ("Medu Vada", "Filter Coffee"), 7.0, 12.0),
    "Medu Vada": DishIntelligence(("breakfast", "snacks"), True, True, 290, 8, ("crispy", "savory", "quick_bite"), ("Idli Sambar", "Filter Coffee"), 5.5, 12.0),
    "Uttapam": DishIntelligence(("breakfast", "snacks", "dinner"), False, False, 310, 9, ("light", "filling", "savory"), ("Filter Coffee",), 4.5, 12.0),
    "Filter Coffee": DishIntelligence(("breakfast", "snacks"), True, True, 90, 3, ("refreshing", "beverage", "energizing", "quick_bite"), ("Masala Dosa", "Idli Sambar", "Medu Vada"), 7.5, 11.0),
    "Poha": DishIntelligence(("breakfast", "snacks"), True, False, 240, 6, ("light", "healthy", "quick_bite", "comfort"), ("Filter Coffee", "Masala Chai"), 6.5, 11.0),

    # Dragon Wok (Chinese)
    "Veg Hakka Noodles": DishIntelligence(("snacks", "dinner"), False, False, 430, 10, ("street_style", "wok", "filling"), ("Spring Rolls",), 5.5, 13.0),
    "Chicken Manchurian": DishIntelligence(("snacks", "dinner"), False, False, 410, 24, ("spicy", "tangy", "high_protein"), ("Veg Hakka Noodles",), 5.0, 13.0),
    "Spring Rolls": DishIntelligence(("snacks", "dinner"), False, False, 280, 6, ("crispy", "quick_bite", "light"), ("Veg Hakka Noodles", "Hot and Sour Soup"), 4.5, 12.0),
    "Schezwan Fried Rice": DishIntelligence(("lunch", "dinner"), False, False, 460, 11, ("spicy", "filling", "wok"), ("Paneer Crispy", "Spring Rolls"), 5.5, 13.0),
    "Hot and Sour Soup": DishIntelligence(("snacks", "dinner"), False, False, 150, 5, ("light", "warm", "comfort", "healthy"), ("Spring Rolls", "Veg Hakka Noodles"), 4.0, 11.0),
    "Chicken Fry": DishIntelligence(("snacks", "dinner"), False, False, 380, 29, ("spicy", "crispy", "high_protein"), ("Chicken Fried Rice",), 6.0, 13.0),
    "Chicken Fried Rice": DishIntelligence(("lunch", "dinner"), False, False, 490, 23, ("filling", "wok", "high_protein"), ("Chicken Fry", "Chicken Manchurian"), 6.0, 13.0),
    "Paneer Crispy": DishIntelligence(("snacks", "dinner"), False, False, 390, 18, ("crispy", "spicy", "high_protein"), ("Veg Hakka Noodles", "Schezwan Fried Rice"), 5.5, 12.0),

    # Pizza Palazzo (Italian)
    "Margherita Pizza": DishIntelligence(("snacks", "lunch", "dinner"), True, True, 560, 21, ("cheesy", "comfort", "classic"), ("Garlic Bread",), 6.5, 13.0),
    "Pepperoni Pizza": DishIntelligence(("dinner", "snacks"), False, False, 650, 27, ("cheesy", "rich", "filling"), ("Garlic Bread", "Tiramisu"), 5.0, 14.0),
    "Pasta Arrabbiata": DishIntelligence(("lunch", "dinner"), False, False, 440, 13, ("spicy", "tangy", "comfort"), ("Garlic Bread",), 4.5, 12.0),
    "Garlic Bread": DishIntelligence(("snacks", "dinner"), False, False, 260, 7, ("crispy", "side", "cheesy", "quick_bite"), ("Margherita Pizza", "Pasta Arrabbiata"), 5.5, 12.0),
    "Tiramisu": DishIntelligence(("snacks", "dinner"), False, False, 340, 6, ("sweet", "dessert", "rich"), ("Pepperoni Pizza", "Pasta Arrabbiata"), 4.5, 12.0),

    # Rolls & Wraps (Street Food)
    "Egg Frankie": DishIntelligence(("breakfast", "snacks", "dinner"), False, False, 360, 17, ("quick_bite", "high_protein", "street_style"), ("Masala Chai",), 6.0, 12.0),
    "Paneer Frankie": DishIntelligence(("snacks", "lunch", "dinner"), False, False, 380, 16, ("quick_bite", "filling", "street_style"), ("Masala Chai",), 7.0, 12.0),
    "Chicken Kathi Roll": DishIntelligence(("snacks", "lunch", "dinner"), False, False, 420, 25, ("high_protein", "quick_bite", "spicy"), ("Masala Chai",), 6.5, 12.0),
    "Aloo Tikki Wrap": DishIntelligence(("snacks", "lunch"), True, True, 340, 8, ("crispy", "budget", "quick_bite"), ("Masala Chai",), 6.0, 11.0),
    "Plain Roti": DishIntelligence(("lunch", "dinner"), True, True, 110, 4, ("light", "side", "healthy"), ("Paneer Butter Masala", "Dal Makhani", "Butter Chicken"), 4.5, 11.0),
    "Masala Chai": DishIntelligence(("breakfast", "snacks"), True, True, 85, 2, ("refreshing", "warm", "beverage", "quick_bite"), ("Poha", "Aloo Tikki Wrap", "Paneer Frankie"), 8.0, 11.0),

    # Thali House (Gujarati)
    "Gujarati Thali": DishIntelligence(("lunch", "dinner"), True, True, 620, 19, ("balanced", "filling", "comfort", "healthy"), ("Shrikhand", "Dhokla"), 7.5, 12.0),
    "Dhokla": DishIntelligence(("breakfast", "snacks"), True, True, 180, 7, ("light", "steamed", "healthy", "quick_bite"), ("Masala Chai", "Khandvi"), 7.0, 11.0),
    "Khandvi": DishIntelligence(("breakfast", "snacks"), True, True, 170, 7, ("light", "healthy", "steamed"), ("Dhokla", "Masala Chai"), 5.0, 11.0),
    "Undhiyu": DishIntelligence(("lunch", "dinner"), False, True, 350, 10, ("traditional", "comfort", "rich"), ("Plain Roti", "Shrikhand"), 4.5, 12.0),
    "Shrikhand": DishIntelligence(("lunch", "snacks", "dinner"), True, True, 240, 7, ("sweet", "dessert", "cooling"), ("Gujarati Thali", "Undhiyu"), 5.5, 11.0),
    "Dal Khichdi": DishIntelligence(("lunch", "dinner"), True, True, 330, 13, ("light", "comfort", "healthy", "easy_digest"), ("Raita", "Dhokla"), 6.8, 11.0),

    # Burger Barn (American)
    "Classic Veg Burger": DishIntelligence(("snacks", "lunch", "dinner"), False, False, 410, 12, ("crispy", "quick_bite", "comfort"), ("French Fries", "Milkshake"), 6.0, 12.0),
    "Chicken Burger": DishIntelligence(("snacks", "lunch", "dinner"), False, False, 470, 25, ("high_protein", "quick_bite", "crispy"), ("French Fries", "Milkshake"), 6.5, 13.0),
    "French Fries": DishIntelligence(("snacks", "dinner"), True, True, 310, 4, ("crispy", "side", "quick_bite"), ("Classic Veg Burger", "Chicken Burger", "Milkshake"), 6.5, 11.0),
    "Chicken Wings": DishIntelligence(("snacks", "dinner"), False, False, 420, 29, ("high_protein", "spicy", "crispy"), ("French Fries", "Milkshake"), 5.5, 13.0),
    "Milkshake": DishIntelligence(("snacks", "breakfast"), True, True, 290, 8, ("sweet", "refreshing", "beverage"), ("French Fries", "Classic Veg Burger"), 5.5, 12.0),
    "Grilled Chicken Protein Bowl": DishIntelligence(("lunch", "dinner"), False, False, 430, 38, ("high_protein", "healthy", "light", "balanced"), ("Milkshake",), 6.5, 11.0),

    # Biryani Express (Hyderabadi)
    "Hyderabadi Dum Biryani": DishIntelligence(("lunch", "dinner"), False, False, 560, 28, ("aromatic", "spicy", "filling", "high_protein"), ("Raita",), 7.5, 13.0),
    "Mutton Biryani": DishIntelligence(("lunch", "dinner"), False, False, 610, 30, ("rich", "aromatic", "filling", "high_protein"), ("Raita",), 6.0, 13.0),
    "Raita": DishIntelligence(("lunch", "dinner"), True, True, 95, 5, ("cooling", "light", "side", "healthy"), ("Veg Biryani", "Chicken Biryani", "Paneer Biryani", "Hyderabadi Dum Biryani"), 6.5, 11.0),
    "Haleem": DishIntelligence(("lunch", "dinner"), False, False, 490, 26, ("rich", "high_protein", "comfort"), ("Raita",), 5.0, 12.0),
    "Paneer Biryani": DishIntelligence(("lunch", "dinner"), True, False, 440, 19, ("aromatic", "high_protein", "filling"), ("Raita",), 7.0, 12.0),
}


def get_dish_intelligence(
    dish_name: str,
    diet_type: str = "veg",
    spice_level: str = "medium",
    cuisine: str = "",
) -> DishIntelligence:
    """Return curated Food Intelligence for known dishes or safe deterministic defaults."""
    if dish_name in DISH_INTELLIGENCE:
        return DISH_INTELLIGENCE[dish_name]

    is_veg = diet_type == "veg"
    # Infer safe fallback slots by cuisine/name when unmapped
    lower = dish_name.lower()
    slots: tuple[str, ...] = ("lunch", "dinner")
    if any(k in lower for k in ("dosa", "idli", "vada", "poha", "coffee", "chai", "paratha", "uttapam")):
        slots = ("breakfast", "snacks", "lunch")
    elif any(k in lower for k in ("roll", "frankie", "fries", "shake", "wings", "dhokla")):
        slots = ("snacks", "dinner")

    jain = is_veg and not any(k in lower for k in ("garlic", "onion", "aloo", "potato", "masala", "biryani", "schezwan"))
    return DishIntelligence(
        meal_slots=slots,
        jain_safe=jain,
        no_onion_garlic_safe=jain,
        calories=350,
        protein_g=14 if not is_veg or "paneer" in lower or "dal" in lower else 8,
        mood_tags=("comfort", spice_level) if spice_level else ("comfort",),
    )


def ist_meal_slot(hour_ist: int) -> str:
    """Map IST hour (0-23) to Indian meal slot."""
    if 6 <= hour_ist < 11:
        return "breakfast"
    if 11 <= hour_ist < 16:
        return "lunch"
    if 16 <= hour_ist < 19:
        return "snacks"
    return "dinner"


def matches_allergens_and_diet(
    intel: DishIntelligence,
    diet_type: str,
    veg_only: bool = False,
    jain: bool = False,
    no_onion_garlic: bool = False,
) -> bool:
    if (veg_only or jain or no_onion_garlic) and diet_type != "veg":
        return False
    if jain and not intel.jain_safe:
        return False
    if no_onion_garlic and not intel.no_onion_garlic_safe:
        return False
    return True


def spice_rank(level: str) -> int:
    return {"mild": 1, "medium": 2, "hot": 3, "very_hot": 4}.get((level or "medium").lower(), 2)


def normalize_list(values: Iterable[str] | None) -> list[str]:
    return [str(v).strip().lower() for v in (values or []) if str(v).strip()]
