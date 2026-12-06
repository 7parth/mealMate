"""Idempotent demo seed for Campus Dabba kitchens, drop points, and meal plans."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

import psycopg
from dotenv import load_dotenv

CAMPUS_KITCHENS = [
    ("kit_iitb_annapurna", "Annapurna Campus Kitchen", "IIT Bombay Hostel Zone", "verified", True),
    ("kit_iitb_sahyadri", "Sahyadri Tiffin Co.", "IIT Bombay Hostel Zone", "verified", True),
    ("kit_iitb_powai_home", "Powai Homestyle Dabba", "IIT Bombay Hostel Zone", "verified", True),
    ("kit_iimb_mess_spice", "Mess Road Spice Kitchen", "IIM Bangalore Mess Road", "verified", True),
    ("kit_iimb_south_bowl", "Bengaluru Tiffin Works", "IIM Bangalore Mess Road", "verified", True),
    ("kit_iimb_homely", "Homely Dabba Collective", "IIM Bangalore Mess Road", "verified", True),
]

DROP_POINTS = [
    ("dp_iitb_gate2", "IIT Bombay Hostel Zone", "Hostel Gate 2", "12:30:00", "13:00:00"),
    ("dp_iitb_library", "IIT Bombay Hostel Zone", "Library Block", "12:30:00", "13:00:00"),
    ("dp_iitb_canteen", "IIT Bombay Hostel Zone", "Main Canteen", "19:30:00", "20:00:00"),
    ("dp_iimb_mess", "IIM Bangalore Mess Road", "Mess Road", "12:30:00", "13:00:00"),
    ("dp_iimb_block_b", "IIM Bangalore Mess Road", "Academic Block B", "12:30:00", "13:00:00"),
    ("dp_iimb_hostel1", "IIM Bangalore Mess Road", "Hostel Gate 1", "19:30:00", "20:00:00"),
]

WEEK_MENU_NORTH = {
    "monday": ["Palak Paneer + 3 Roti + Dal", "Aloo Gobhi + Rice"],
    "tuesday": ["Masala Bhindi + 3 Roti + Dal", "Jeera Rice + Raita"],
    "wednesday": ["Chole Bhature", "Veg Pulao + Boondi Raita"],
    "thursday": ["Dal Makhani + 3 Roti", "Kadai Paneer + Jeera Rice"],
    "friday": ["Rajma Chawal", "Paneer Bhurji + 3 Roti"],
}

WEEK_MENU_HOMESTYLE = {
    "monday": ["Paneer Bhurji + 3 Roti", "Dal Tadka + Rice"],
    "tuesday": ["Aloo Paratha + Curd", "Moong Dal Khichdi"],
    "wednesday": ["Veg Kolhapuri + 3 Roti", "Dal Rice"],
    "thursday": ["Chana Masala + Jeera Rice", "Mix Veg + Roti"],
    "friday": ["Rajma Chawal + Papad", "Dal Fry + Rice"],
}

MEAL_PLANS = [
    ("plan_iitb_lunch_55", "kit_iitb_annapurna", "lunch", 5500, 5, WEEK_MENU_NORTH, True),
    ("plan_iitb_dinner_60", "kit_iitb_sahyadri", "dinner", 6000, 5, WEEK_MENU_HOMESTYLE, True),
    ("plan_iitb_lunch_65", "kit_iitb_powai_home", "lunch", 6500, 5, WEEK_MENU_HOMESTYLE, True),
    ("plan_iimb_lunch_55", "kit_iimb_mess_spice", "lunch", 5500, 5, WEEK_MENU_NORTH, True),
    ("plan_iimb_dinner_60", "kit_iimb_south_bowl", "dinner", 6000, 5, WEEK_MENU_HOMESTYLE, True),
    ("plan_iimb_lunch_65", "kit_iimb_homely", "lunch", 6500, 5, WEEK_MENU_NORTH, True),
]


def _get_dsn(dsn: Optional[str] = None) -> str:
    if dsn:
        return dsn
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
    url = (
        os.environ.get("VECTOR_DATABASE_URL")
        or os.environ.get("NEON_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
        or ""
    ).strip()
    if not url:
        raise RuntimeError(
            "DATABASE_URL is required (or set NEON_DATABASE_URL / VECTOR_DATABASE_URL to override)"
        )
    return url


def seed_dabba(dsn: Optional[str] = None) -> dict[str, int]:
    """Run 002_dabba.sql and seed kitchens, drop points, and meal plans idempotently."""
    conninfo = _get_dsn(dsn)
    mig_path = Path(__file__).resolve().parent / "migrations" / "002_dabba.sql"
    sql = mig_path.read_text(encoding="utf-8")

    with psycopg.connect(conninfo, autocommit=False, prepare_threshold=None) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            cur.executemany(
                """
                INSERT INTO campus_kitchens (id, name, campus_zone, hygiene_badge, active)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                CAMPUS_KITCHENS,
            )
            cur.executemany(
                """
                INSERT INTO drop_points (id, campus_zone, label, delivery_window_start, delivery_window_end)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                DROP_POINTS,
            )
            cur.executemany(
                """
                INSERT INTO meal_plans (id, kitchen_id, meal_type, price_per_meal_paise, days_per_week, menu_json, all_inclusive)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                [
                    (pid, kid, mtype, price, days, json.dumps(menu), all_inc)
                    for pid, kid, mtype, price, days, menu, all_inc in MEAL_PLANS
                ],
            )
        conn.commit()

        counts: dict[str, int] = {}
        for tbl in ("campus_kitchens", "drop_points", "meal_plans"):
            row = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()
            counts[tbl] = int(row[0]) if row else 0
    return counts


if __name__ == "__main__":
    print(seed_dabba())
