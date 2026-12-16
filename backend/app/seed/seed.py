"""Seed script — idempotent.

Inserts 8 restaurants and 40 dishes (5 per restaurant) with per-platform
listings on Swiggy (demo) only.

All money values are in paise (1 INR = 100 paise).

Run directly:  python -m app.seed.seed
Or via Docker: called from the backend entrypoint after alembic upgrade head.
"""

from __future__ import annotations

import sys
import os

# Allow running as a script from the backend/ directory
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from app.db.models import Base, Dish, DietType, Platform, PlatformListing, Restaurant, SpiceLevel
from app.db.session import SessionLocal, engine


# ── Helper ─────────────────────────────────────────────────────────────────────

def paise(rupees: float) -> int:
    """Convert rupees (float) to integer paise."""
    return round(rupees * 100)


def gst(item_paise: int) -> int:
    """5% GST on food items (rounded to nearest paise)."""
    return round(item_paise * 0.05)


# ── Raw data ───────────────────────────────────────────────────────────────────
# Format per restaurant:
#   name, cuisine, rating_tenths, locality
#
# Format per dish:
#   name, description, diet_type, spice_level, base_price_rupees
#
# Platform listing deltas (applied on top of base price):
#   swiggy_price_rupees, zomato_price_rupees,
#   swiggy_delivery, zomato_delivery,       <- delivery fee rupees
#   swiggy_platform, zomato_platform,       <- platform fee rupees
#   swiggy_packaging, zomato_packaging,     <- packaging rupees
#   swiggy_coupon, zomato_coupon,           <- coupon discount rupees
#   swiggy_time, zomato_time               <- delivery minutes

RESTAURANTS: list[dict] = [
    {
        "name": "Spice Garden",
        "cuisine": "North Indian",
        "rating_tenths": 44,
        "locality": "Koregaon Park, Pune",
        "lat": 18.5362, "lng": 73.8938,
        "dishes": [
            {
                "name": "Butter Chicken",
                "description": "Tender chicken in a rich, creamy tomato-butter gravy.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 280,
                "listings": {
                    "swiggy": {"price": 285, "delivery": 30, "platform": 5, "packaging": 10, "coupon": 30, "time": 35},
                    "zomato": {"price": 290, "delivery": 25, "platform": 7, "packaging": 10, "coupon": 0,  "time": 40},
                },
            },
            {
                "name": "Dal Makhani",
                "description": "Slow-cooked black lentils with butter and cream.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 180,
                "listings": {
                    "swiggy": {"price": 185, "delivery": 30, "platform": 5, "packaging": 10, "coupon": 0,  "time": 35},
                    "zomato": {"price": 180, "delivery": 25, "platform": 7, "packaging": 10, "coupon": 20, "time": 40},
                },
            },
            {
                "name": "Paneer Tikka",
                "description": "Marinated cottage cheese grilled in a tandoor.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 220,
                "listings": {
                    "swiggy": {"price": 225, "delivery": 30, "platform": 5, "packaging": 10, "coupon": 0,  "time": 35},
                    "zomato": {"price": 220, "delivery": 25, "platform": 7, "packaging": 10, "coupon": 0,  "time": 40},
                },
            },
            {
                "name": "Paneer Butter Masala",
                "description": "Soft paneer cubes simmered in rich tomato-butter gravy.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 115,
                "listings": {
                    "swiggy": {"price": 115, "delivery": 15, "platform": 5, "packaging": 5, "coupon": 0, "time": 28},
                },
            },
            {
                "name": "Veg Biryani",
                "description": "Aromatic basmati rice cooked with spiced seasonal vegetables.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 155,
                "listings": {
                    "swiggy": {"price": 155, "delivery": 20, "platform": 5, "packaging": 8, "coupon": 15, "time": 32},
                },
            },
            {
                "name": "Chicken Biryani",
                "description": "Fragrant basmati rice layered with spiced chicken.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.hot,
                "base_price": 320,
                "listings": {
                    "swiggy": {"price": 325, "delivery": 30, "platform": 5, "packaging": 15, "coupon": 50, "time": 45},
                    "zomato": {"price": 330, "delivery": 25, "platform": 7, "packaging": 15, "coupon": 0,  "time": 50},
                },
            },
            {
                "name": "Garlic Naan",
                "description": "Soft leavened bread with garlic and butter.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 60,
                "listings": {
                    "swiggy": {"price": 60, "delivery": 30, "platform": 5, "packaging": 5, "coupon": 0,  "time": 35},
                    "zomato": {"price": 65, "delivery": 25, "platform": 7, "packaging": 5, "coupon": 0,  "time": 40},
                },
            },
        ],
    },
    {
        "name": "Dosa Delight",
        "cuisine": "South Indian",
        "rating_tenths": 46,
        "locality": "FC Road, Pune",
        "lat": 18.5195, "lng": 73.8378,
        "dishes": [
            {
                "name": "Masala Dosa",
                "description": "Crispy rice crepe filled with spiced potato.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 120,
                "listings": {
                    "swiggy": {"price": 125, "delivery": 20, "platform": 5, "packaging": 8, "coupon": 15, "time": 25},
                    "zomato": {"price": 120, "delivery": 20, "platform": 6, "packaging": 8, "coupon": 0,  "time": 30},
                },
            },
            {
                "name": "Idli Sambar",
                "description": "Steamed rice cakes served with lentil soup and chutneys.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 90,
                "listings": {
                    "swiggy": {"price": 90,  "delivery": 20, "platform": 5, "packaging": 8, "coupon": 0,  "time": 25},
                    "zomato": {"price": 95,  "delivery": 20, "platform": 6, "packaging": 8, "coupon": 10, "time": 30},
                },
            },
            {
                "name": "Medu Vada",
                "description": "Crispy savoury doughnuts made from urad dal.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 80,
                "listings": {
                    "swiggy": {"price": 80,  "delivery": 20, "platform": 5, "packaging": 5, "coupon": 0,  "time": 25},
                    "zomato": {"price": 85,  "delivery": 20, "platform": 6, "packaging": 5, "coupon": 0,  "time": 30},
                },
            },
            {
                "name": "Uttapam",
                "description": "Thick rice pancake topped with onions and tomatoes.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 110,
                "listings": {
                    "swiggy": {"price": 110, "delivery": 20, "platform": 5, "packaging": 8, "coupon": 0,  "time": 25},
                    "zomato": {"price": 115, "delivery": 20, "platform": 6, "packaging": 8, "coupon": 0,  "time": 30},
                },
            },
            {
                "name": "Filter Coffee",
                "description": "Traditional South Indian coffee brewed with chicory.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 50,
                "listings": {
                    "swiggy": {"price": 50,  "delivery": 20, "platform": 5, "packaging": 5, "coupon": 0,  "time": 20},
                    "zomato": {"price": 55,  "delivery": 20, "platform": 6, "packaging": 5, "coupon": 0,  "time": 25},
                },
            },
            {
                "name": "Poha",
                "description": "Light flattened rice tempered with mustard seeds, peanuts and lemon.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 60,
                "listings": {
                    "swiggy": {"price": 60, "delivery": 15, "platform": 5, "packaging": 5, "coupon": 10, "time": 18},
                },
            },
        ],
    },
    {
        "name": "Dragon Wok",
        "cuisine": "Chinese",
        "rating_tenths": 41,
        "locality": "Viman Nagar, Pune",
        "lat": 18.5679, "lng": 73.9143,
        "dishes": [
            {
                "name": "Veg Hakka Noodles",
                "description": "Stir-fried noodles with fresh vegetables.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 160,
                "listings": {
                    "swiggy": {"price": 165, "delivery": 35, "platform": 6, "packaging": 12, "coupon": 20, "time": 40},
                    "zomato": {"price": 160, "delivery": 30, "platform": 8, "packaging": 12, "coupon": 0,  "time": 35},
                },
            },
            {
                "name": "Chicken Manchurian",
                "description": "Crispy fried chicken tossed in spicy manchurian sauce.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.hot,
                "base_price": 220,
                "listings": {
                    "swiggy": {"price": 225, "delivery": 35, "platform": 6, "packaging": 12, "coupon": 0,  "time": 40},
                    "zomato": {"price": 220, "delivery": 30, "platform": 8, "packaging": 12, "coupon": 25, "time": 35},
                },
            },
            {
                "name": "Spring Rolls",
                "description": "Crispy rolls stuffed with vegetables.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 140,
                "listings": {
                    "swiggy": {"price": 145, "delivery": 35, "platform": 6, "packaging": 10, "coupon": 0,  "time": 40},
                    "zomato": {"price": 140, "delivery": 30, "platform": 8, "packaging": 10, "coupon": 0,  "time": 35},
                },
            },
            {
                "name": "Schezwan Fried Rice",
                "description": "Spicy fried rice with Schezwan sauce.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.very_hot,
                "base_price": 170,
                "listings": {
                    "swiggy": {"price": 175, "delivery": 35, "platform": 6, "packaging": 12, "coupon": 0,  "time": 40},
                    "zomato": {"price": 170, "delivery": 30, "platform": 8, "packaging": 12, "coupon": 30, "time": 35},
                },
            },
            {
                "name": "Hot and Sour Soup",
                "description": "Tangy and spicy vegetable soup.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.hot,
                "base_price": 120,
                "listings": {
                    "swiggy": {"price": 120, "delivery": 35, "platform": 6, "packaging": 8,  "coupon": 0,  "time": 40},
                    "zomato": {"price": 125, "delivery": 30, "platform": 8, "packaging": 8,  "coupon": 0,  "time": 35},
                },
            },
            {
                "name": "Chicken Fry",
                "description": "Spiced crispy pan-fried chicken with curry leaves and pepper.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.hot,
                "base_price": 210,
                "listings": {
                    "swiggy": {"price": 215, "delivery": 30, "platform": 5, "packaging": 12, "coupon": 25, "time": 35},
                },
            },
            {
                "name": "Chicken Fried Rice",
                "description": "Wok-tossed basmati rice with shredded chicken, egg, and soy.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 185,
                "listings": {
                    "swiggy": {"price": 190, "delivery": 30, "platform": 5, "packaging": 10, "coupon": 20, "time": 35},
                },
            },
            {
                "name": "Paneer Crispy",
                "description": "Crunchy paneer strips tossed in sweet-spicy chili garlic glaze.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 175,
                "listings": {
                    "swiggy": {"price": 180, "delivery": 30, "platform": 5, "packaging": 10, "coupon": 20, "time": 35},
                },
            },
        ],
    },
    {
        "name": "Pizza Palazzo",
        "cuisine": "Italian",
        "rating_tenths": 43,
        "locality": "Baner, Pune",
        "lat": 18.5590, "lng": 73.7868,
        "dishes": [
            {
                "name": "Margherita Pizza",
                "description": "Classic pizza with tomato sauce, mozzarella and basil.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 299,
                "listings": {
                    "swiggy": {"price": 299, "delivery": 40, "platform": 7, "packaging": 15, "coupon": 50, "time": 45},
                    "zomato": {"price": 309, "delivery": 35, "platform": 9, "packaging": 15, "coupon": 0,  "time": 50},
                },
            },
            {
                "name": "Pepperoni Pizza",
                "description": "Loaded with pepperoni and mozzarella.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 349,
                "listings": {
                    "swiggy": {"price": 349, "delivery": 40, "platform": 7, "packaging": 15, "coupon": 0,  "time": 45},
                    "zomato": {"price": 359, "delivery": 35, "platform": 9, "packaging": 15, "coupon": 40, "time": 50},
                },
            },
            {
                "name": "Pasta Arrabbiata",
                "description": "Penne pasta in spicy tomato sauce.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.hot,
                "base_price": 220,
                "listings": {
                    "swiggy": {"price": 225, "delivery": 40, "platform": 7, "packaging": 12, "coupon": 0,  "time": 45},
                    "zomato": {"price": 220, "delivery": 35, "platform": 9, "packaging": 12, "coupon": 0,  "time": 50},
                },
            },
            {
                "name": "Garlic Bread",
                "description": "Toasted bread with garlic butter and herbs.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 120,
                "listings": {
                    "swiggy": {"price": 120, "delivery": 40, "platform": 7, "packaging": 8,  "coupon": 0,  "time": 45},
                    "zomato": {"price": 125, "delivery": 35, "platform": 9, "packaging": 8,  "coupon": 0,  "time": 50},
                },
            },
            {
                "name": "Tiramisu",
                "description": "Italian coffee-flavoured dessert.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 180,
                "listings": {
                    "swiggy": {"price": 185, "delivery": 40, "platform": 7, "packaging": 10, "coupon": 0,  "time": 45},
                    "zomato": {"price": 180, "delivery": 35, "platform": 9, "packaging": 10, "coupon": 0,  "time": 50},
                },
            },
        ],
    },
    {
        "name": "Rolls & Wraps",
        "cuisine": "Street Food",
        "rating_tenths": 42,
        "locality": "Camp, Pune",
        "lat": 18.5146, "lng": 73.8794,
        "dishes": [
            {
                "name": "Egg Frankie",
                "description": "Spiced egg and vegetable wrapped in a roti.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 100,
                "listings": {
                    "swiggy": {"price": 100, "delivery": 25, "platform": 5, "packaging": 8, "coupon": 0,  "time": 20},
                    "zomato": {"price": 105, "delivery": 20, "platform": 6, "packaging": 8, "coupon": 0,  "time": 25},
                },
            },
            {
                "name": "Paneer Frankie",
                "description": "Spiced cottage cheese wrapped in a roti.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 90,
                "listings": {
                    "swiggy": {"price": 90,  "delivery": 25, "platform": 5, "packaging": 8, "coupon": 10, "time": 20},
                    "zomato": {"price": 95,  "delivery": 20, "platform": 6, "packaging": 8, "coupon": 0,  "time": 25},
                },
            },
            {
                "name": "Chicken Kathi Roll",
                "description": "Grilled chicken strips rolled in a paratha.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.hot,
                "base_price": 130,
                "listings": {
                    "swiggy": {"price": 135, "delivery": 25, "platform": 5, "packaging": 8, "coupon": 0,  "time": 20},
                    "zomato": {"price": 130, "delivery": 20, "platform": 6, "packaging": 8, "coupon": 15, "time": 25},
                },
            },
            {
                "name": "Aloo Tikki Wrap",
                "description": "Crispy potato patty with chutneys in a wrap.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 80,
                "listings": {
                    "swiggy": {"price": 80,  "delivery": 25, "platform": 5, "packaging": 8, "coupon": 0,  "time": 20},
                    "zomato": {"price": 85,  "delivery": 20, "platform": 6, "packaging": 8, "coupon": 0,  "time": 25},
                },
            },
            {
                "name": "Plain Roti",
                "description": "Soft whole-wheat flatbread.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 15,
                "listings": {
                    "swiggy": {"price": 15,  "delivery": 25, "platform": 5, "packaging": 5, "coupon": 0,  "time": 20},
                    "zomato": {"price": 15,  "delivery": 20, "platform": 6, "packaging": 5, "coupon": 0,  "time": 25},
                },
            },
            {
                "name": "Masala Chai",
                "description": "Hot spiced Indian tea brewed with ginger and cardamom.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 35,
                "listings": {
                    "swiggy": {"price": 35, "delivery": 15, "platform": 5, "packaging": 5, "coupon": 0, "time": 16},
                },
            },
        ],
    },
    {
        "name": "Thali House",
        "cuisine": "Gujarati",
        "rating_tenths": 45,
        "locality": "Sadashiv Peth, Pune",
        "lat": 18.5096, "lng": 73.8484,
        "dishes": [
            {
                "name": "Gujarati Thali",
                "description": "Full thali with dal, sabzi, roti, rice, papad and sweet.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 250,
                "listings": {
                    "swiggy": {"price": 255, "delivery": 30, "platform": 5, "packaging": 15, "coupon": 30, "time": 35},
                    "zomato": {"price": 250, "delivery": 25, "platform": 7, "packaging": 15, "coupon": 0,  "time": 40},
                },
            },
            {
                "name": "Dhokla",
                "description": "Steamed fermented gram-flour snack.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 90,
                "listings": {
                    "swiggy": {"price": 90,  "delivery": 30, "platform": 5, "packaging": 8, "coupon": 0,  "time": 35},
                    "zomato": {"price": 95,  "delivery": 25, "platform": 7, "packaging": 8, "coupon": 10, "time": 40},
                },
            },
            {
                "name": "Khandvi",
                "description": "Rolled gram-flour snack in a tangy yoghurt sauce.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 100,
                "listings": {
                    "swiggy": {"price": 100, "delivery": 30, "platform": 5, "packaging": 8, "coupon": 0,  "time": 35},
                    "zomato": {"price": 105, "delivery": 25, "platform": 7, "packaging": 8, "coupon": 0,  "time": 40},
                },
            },
            {
                "name": "Undhiyu",
                "description": "Mixed winter vegetables slow-cooked with spices.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 180,
                "listings": {
                    "swiggy": {"price": 185, "delivery": 30, "platform": 5, "packaging": 12, "coupon": 0,  "time": 35},
                    "zomato": {"price": 180, "delivery": 25, "platform": 7, "packaging": 12, "coupon": 20, "time": 40},
                },
            },
            {
                "name": "Shrikhand",
                "description": "Strained yoghurt dessert with saffron and cardamom.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 80,
                "listings": {
                    "swiggy": {"price": 80,  "delivery": 30, "platform": 5, "packaging": 8, "coupon": 0,  "time": 35},
                    "zomato": {"price": 85,  "delivery": 25, "platform": 7, "packaging": 8, "coupon": 0,  "time": 40},
                },
            },
            {
                "name": "Dal Khichdi",
                "description": "Comforting homestyle lentil and rice bowl tempered with ghee.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 135,
                "listings": {
                    "swiggy": {"price": 135, "delivery": 20, "platform": 5, "packaging": 8, "coupon": 15, "time": 25},
                },
            },
        ],
    },
    {
        "name": "Burger Barn",
        "cuisine": "American",
        "rating_tenths": 40,
        "locality": "Wakad, Pune",
        "lat": 18.5987, "lng": 73.7607,
        "dishes": [
            {
                "name": "Classic Veg Burger",
                "description": "Crispy veggie patty with lettuce, tomato and mayo.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 149,
                "listings": {
                    "swiggy": {"price": 149, "delivery": 45, "platform": 6, "packaging": 10, "coupon": 20, "time": 50},
                    "zomato": {"price": 155, "delivery": 40, "platform": 8, "packaging": 10, "coupon": 0,  "time": 55},
                },
            },
            {
                "name": "Chicken Burger",
                "description": "Juicy grilled chicken patty with cheese and sauces.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 189,
                "listings": {
                    "swiggy": {"price": 189, "delivery": 45, "platform": 6, "packaging": 10, "coupon": 0,  "time": 50},
                    "zomato": {"price": 195, "delivery": 40, "platform": 8, "packaging": 10, "coupon": 25, "time": 55},
                },
            },
            {
                "name": "French Fries",
                "description": "Golden crispy potato fries with dipping sauce.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 99,
                "listings": {
                    "swiggy": {"price": 99,  "delivery": 45, "platform": 6, "packaging": 8,  "coupon": 0,  "time": 50},
                    "zomato": {"price": 105, "delivery": 40, "platform": 8, "packaging": 8,  "coupon": 0,  "time": 55},
                },
            },
            {
                "name": "Chicken Wings",
                "description": "Crispy fried wings tossed in hot sauce.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.hot,
                "base_price": 229,
                "listings": {
                    "swiggy": {"price": 229, "delivery": 45, "platform": 6, "packaging": 12, "coupon": 0,  "time": 50},
                    "zomato": {"price": 235, "delivery": 40, "platform": 8, "packaging": 12, "coupon": 30, "time": 55},
                },
            },
            {
                "name": "Milkshake",
                "description": "Thick creamy milkshake in chocolate or vanilla.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 129,
                "listings": {
                    "swiggy": {"price": 129, "delivery": 45, "platform": 6, "packaging": 8,  "coupon": 0,  "time": 50},
                    "zomato": {"price": 135, "delivery": 40, "platform": 8, "packaging": 8,  "coupon": 0,  "time": 55},
                },
            },
            {
                "name": "Grilled Chicken Protein Bowl",
                "description": "Herb-grilled chicken breast with sautéed veggies and brown rice (38g protein).",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 195,
                "listings": {
                    "swiggy": {"price": 195, "delivery": 25, "platform": 5, "packaging": 10, "coupon": 20, "time": 28},
                },
            },
        ],
    },
    {
        "name": "Biryani Express",
        "cuisine": "Hyderabadi",
        "rating_tenths": 47,
        "locality": "Hadapsar, Pune",
        "lat": 18.5089, "lng": 73.9260,
        "dishes": [
            {
                "name": "Hyderabadi Dum Biryani",
                "description": "Authentic slow-cooked biryani with tender meat and aromatic rice.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.hot,
                "base_price": 380,
                "listings": {
                    "swiggy": {"price": 380, "delivery": 35, "platform": 6, "packaging": 20, "coupon": 60, "time": 50},
                    "zomato": {"price": 390, "delivery": 30, "platform": 8, "packaging": 20, "coupon": 0,  "time": 45},
                },
            },
            {
                "name": "Veg Biryani",
                "description": "Aromatic rice cooked with fresh vegetables and whole spices.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 280,
                "listings": {
                    "swiggy": {"price": 280, "delivery": 35, "platform": 6, "packaging": 15, "coupon": 0,  "time": 50},
                    "zomato": {"price": 290, "delivery": 30, "platform": 8, "packaging": 15, "coupon": 40, "time": 45},
                },
            },
            {
                "name": "Mutton Biryani",
                "description": "Rich biryani with slow-cooked mutton.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.very_hot,
                "base_price": 420,
                "listings": {
                    "swiggy": {"price": 420, "delivery": 35, "platform": 6, "packaging": 20, "coupon": 0,  "time": 55},
                    "zomato": {"price": 430, "delivery": 30, "platform": 8, "packaging": 20, "coupon": 50, "time": 50},
                },
            },
            {
                "name": "Raita",
                "description": "Cooling yoghurt with cucumbers and spices.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.mild,
                "base_price": 60,
                "listings": {
                    "swiggy": {"price": 60,  "delivery": 35, "platform": 6, "packaging": 5,  "coupon": 0,  "time": 50},
                    "zomato": {"price": 65,  "delivery": 30, "platform": 8, "packaging": 5,  "coupon": 0,  "time": 45},
                },
            },
            {
                "name": "Haleem",
                "description": "Slow-cooked wheat, lentils and meat stew.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 200,
                "listings": {
                    "swiggy": {"price": 200, "delivery": 35, "platform": 6, "packaging": 12, "coupon": 20, "time": 50},
                    "zomato": {"price": 210, "delivery": 30, "platform": 8, "packaging": 12, "coupon": 0,  "time": 45},
                },
            },
            {
                "name": "Chicken Biryani",
                "description": "Hyderabadi spiced chicken layered with saffron basmati rice.",
                "diet_type": DietType.non_veg,
                "spice_level": SpiceLevel.hot,
                "base_price": 290,
                "listings": {
                    "swiggy": {"price": 295, "delivery": 25, "platform": 6, "packaging": 12, "coupon": 20, "time": 38},
                },
            },
            {
                "name": "Paneer Biryani",
                "description": "Dum-cooked basmati rice with marinated paneer cubes.",
                "diet_type": DietType.veg,
                "spice_level": SpiceLevel.medium,
                "base_price": 175,
                "listings": {
                    "swiggy": {"price": 175, "delivery": 20, "platform": 5, "packaging": 8, "coupon": 0, "time": 35},
                },
            },
        ],
    },
]

# In-memory Pune coordinates per simulated seed restaurant (used for haversine
# distance ranking when browser geolocation is provided; never stored in orders).
RESTAURANT_COORDS: dict[str, tuple[float, float]] = {
    r["name"]: (r["lat"], r["lng"])
    for r in RESTAURANTS
    if "lat" in r and "lng" in r
}


# ── Seed function ──────────────────────────────────────────────────────────────

def seed() -> None:
    db = SessionLocal()
    try:
        total_dishes = 0
        total_listings = 0

        existing_restaurants = {r.name: r for r in db.query(Restaurant).all()}

        for r_data in RESTAURANTS:
            restaurant = existing_restaurants.get(r_data["name"])
            if restaurant is None:
                restaurant = Restaurant(
                    name=r_data["name"],
                    cuisine=r_data["cuisine"],
                    rating_tenths=r_data["rating_tenths"],
                    locality=r_data["locality"],
                )
                db.add(restaurant)
                db.flush()  # get restaurant.id

            existing_dishes = {
                d.name: d
                for d in db.query(Dish).filter(Dish.restaurant_id == restaurant.id).all()
            }

            for d_data in r_data["dishes"]:
                if d_data["name"] in existing_dishes:
                    continue
                dish = Dish(
                    restaurant_id=restaurant.id,
                    name=d_data["name"],
                    description=d_data["description"],
                    diet_type=d_data["diet_type"],
                    spice_level=d_data["spice_level"],
                    base_price_paise=paise(d_data["base_price"]),
                )
                db.add(dish)
                db.flush()  # get dish.id
                total_dishes += 1

                for platform_key, ldata in d_data["listings"].items():
                    if platform_key != "swiggy":
                        continue   # Swiggy-only scope; skip other platforms
                    platform = Platform.swiggy
                    item_p = paise(ldata["price"])
                    listing = PlatformListing(
                        dish_id=dish.id,
                        platform=platform,
                        item_price_paise=item_p,
                        delivery_fee_paise=paise(ldata["delivery"]),
                        platform_fee_paise=paise(ldata["platform"]),
                        packaging_fee_paise=paise(ldata["packaging"]),
                        tax_paise=gst(item_p),
                        coupon_discount_paise=paise(ldata["coupon"]),
                        delivery_time_minutes=ldata["time"],
                    )
                    db.add(listing)
                    total_listings += 1

        db.commit()
        if total_dishes == 0:
            print("Seed data already up-to-date — skipping.")
        else:
            print(
                f"Seeded {total_dishes} new dishes and "
                f"{total_listings} Swiggy platform listings."
            )

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
