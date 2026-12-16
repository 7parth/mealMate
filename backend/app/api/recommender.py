"""Personalized dish recommendation and food-event feedback endpoints."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.api.auth import get_optional_user
from app.db.auth_repo import auth_repo
from app.db.food_intelligence import ist_meal_slot
from app.db.models import ConversationSession, Dish, PlatformListing
from app.db.recommender_repo import recommender_repo
from app.db.session import get_db
from app.pricing.recommender import RecommendationContext, recommend_dishes

router = APIRouter(prefix="/recommendations", tags=["recommendations"])
_IST = timezone(timedelta(hours=5, minutes=30))


class FoodEventIn(BaseModel):
    session_id: str
    event_type: Literal["view_breakdown", "add_to_cart", "order_confirmed", "search_click", "dismiss"]
    listing_id: int
    dish_name: Optional[str] = None
    cuisine: Optional[str] = None
    diet_type: Optional[str] = None
    price_paise: Optional[int] = None
    meal_slot: Optional[str] = None


@router.get("")
def get_recommendations(
    session_id: Optional[str] = Query(default=None),
    craving: Optional[str] = Query(default=None),
    veg_only: Optional[bool] = Query(default=None),
    jain: Optional[bool] = Query(default=None),
    no_onion_garlic: Optional[bool] = Query(default=None),
    max_budget: Optional[float] = Query(default=None),
    spice_level: Optional[str] = Query(default=None),
    favorite_cuisines: Optional[str] = Query(default=None),
    meal_slot: Optional[str] = Query(default=None),
    lat: Optional[float] = Query(default=None),
    lng: Optional[float] = Query(default=None),
    limit: int = Query(default=4, ge=1, le=12),
    claims: Optional[dict[str, Any]] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user_id = claims.get("sub") if claims else None
    stored_prefs: dict[str, Any] = {}
    if user_id:
        try:
            prof = auth_repo.get_user_profile(user_id)
            if prof and isinstance(prof.get("preferences"), dict):
                stored_prefs = prof["preferences"]
        except Exception:
            stored_prefs = {}

    cart_dish_names: list[str] = []
    cart_listing_ids: set[int] = set()
    if session_id:
        db_session = db.get(ConversationSession, session_id)
        if db_session and db_session.state_json:
            try:
                raw_state = json.loads(db_session.state_json)
                for item in raw_state.get("cart", []):
                    if item.get("dish_name"):
                        cart_dish_names.append(str(item["dish_name"]))
                    if item.get("listing_id"):
                        cart_listing_ids.add(int(item["listing_id"]))
            except Exception:
                pass

    resolved_veg = veg_only if veg_only is not None else bool(stored_prefs.get("vegOnly", False))
    resolved_jain = jain if jain is not None else bool(stored_prefs.get("jain", False))
    resolved_nog = (
        no_onion_garlic
        if no_onion_garlic is not None
        else bool(stored_prefs.get("noOnionGarlic", False))
    )
    resolved_budget = (
        max_budget
        if max_budget is not None
        else (
            float(stored_prefs["defaultBudget"])
            if isinstance(stored_prefs.get("defaultBudget"), (int, float))
            else None
        )
    )
    resolved_spice = (
        spice_level
        if spice_level is not None
        else (str(stored_prefs["spiceLevel"]) if stored_prefs.get("spiceLevel") else None)
    )
    resolved_cuisines = (
        [c.strip() for c in favorite_cuisines.split(",") if c.strip()]
        if favorite_cuisines is not None
        else list(stored_prefs.get("favoriteCuisines", []) or [])
    )

    ctx = RecommendationContext(
        user_id=user_id,
        session_id=session_id,
        veg_only=resolved_veg,
        jain=resolved_jain,
        no_onion_garlic=resolved_nog,
        max_budget_rupees=resolved_budget,
        max_spice=resolved_spice,
        favorite_cuisines=resolved_cuisines,
        craving_query=craving,
        meal_slot=meal_slot,
        cart_dish_names=cart_dish_names,
        cart_listing_ids=cart_listing_ids,
        lat=lat,
        lng=lng,
        limit=limit,
        record_impressions=True,
    )
    return recommend_dishes(db, ctx)


@router.post("/event")
def record_food_event(
    body: FoodEventIn,
    claims: Optional[dict[str, Any]] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    dish_name = body.dish_name or ""
    cuisine = body.cuisine or ""
    diet_type = body.diet_type or "veg"
    price_paise = body.price_paise or 0

    if not dish_name:
        listing = (
            db.query(PlatformListing)
            .options(joinedload(PlatformListing.dish).joinedload(Dish.restaurant))
            .filter(PlatformListing.id == body.listing_id)
            .first()
        )
        if not listing:
            raise HTTPException(status_code=404, detail="Listing not found")
        dish_name = listing.dish.name
        cuisine = listing.dish.restaurant.cuisine
        diet_type = listing.dish.diet_type.value
        price_paise = listing.item_price_paise

    slot = body.meal_slot or ist_meal_slot(datetime.now(_IST).hour)
    ok = recommender_repo.log_event(
        user_id=claims.get("sub") if claims else None,
        session_id=body.session_id,
        event_type=body.event_type,
        listing_id=body.listing_id,
        dish_name=dish_name,
        cuisine=cuisine,
        diet_type=diet_type,
        price_paise=price_paise,
        meal_slot=slot,
    )
    return {"recorded": ok, "meal_slot": slot}
