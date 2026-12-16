"""Browseable simulated Swiggy menu catalog and direct storefront cart actions."""

from __future__ import annotations

import json
import uuid
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.agent.graph import default_state
from app.agent.state import CartItemState, ConversationState
from app.db.models import (
    ConversationSession,
    DietType,
    Dish,
    Platform,
    PlatformListing,
    Restaurant,
    SessionStatus,
)
from app.db.session import get_db
from app.pricing.engine import calculate_total, haversine_km

router = APIRouter(prefix="/menu", tags=["menu"])


class MenuCartActionRequest(BaseModel):
    session_id: Optional[str] = None
    action: Literal["add", "inc", "dec", "remove", "replace", "clear"]
    listing_id: Optional[int] = None
    quantity: int = 1


def _serialize_catalog_item(
    listing: PlatformListing,
    distance_km: Optional[float],
) -> dict[str, Any]:
    bp = calculate_total(listing, 1, distance_km=distance_km)
    dish: Dish = listing.dish
    rest: Restaurant = dish.restaurant
    data = bp.to_rupees()
    data.update(
        {
            "listing_id": listing.id,
            "dish_id": dish.id,
            "restaurant_id": rest.id,
            "cuisine": rest.cuisine,
            "locality": rest.locality,
            "description": dish.description or "",
            "diet_type": dish.diet_type.value,
            "spice_level": dish.spice_level.value,
        }
    )
    return data


def _format_cart_out(cart: list[CartItemState]) -> list[dict[str, Any]]:
    return [
        {
            "listing_id": item["listing_id"],
            "platform": item["platform"],
            "dish_name": item["dish_name"],
            "restaurant_name": item["restaurant_name"],
            "quantity": item["quantity"],
            "grand_total_rupees": round(item["grand_total_paise"] / 100, 2),
            "breakdown": item["breakdown"],
            "person_name": item.get("person_name"),
        }
        for item in cart
    ]


@router.get("")
def get_menu_catalog(
    diet: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    max_budget: Optional[float] = Query(default=None),
    q: Optional[str] = Query(default=None),
    lat: Optional[float] = Query(default=None),
    lng: Optional[float] = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = (
        db.query(PlatformListing)
        .join(Dish, PlatformListing.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .options(joinedload(PlatformListing.dish).joinedload(Dish.restaurant))
        .filter(
            PlatformListing.platform == Platform.swiggy,
            PlatformListing.is_available.is_(True),
            Dish.is_available.is_(True),
        )
        .all()
    )

    all_cuisines = sorted({r.dish.restaurant.cuisine for r in rows})
    q_norm = (q or "").strip().lower()
    diet_norm = (diet or "").strip().lower()
    cuisine_norm = (cuisine or "").strip().lower()

    items: list[dict[str, Any]] = []
    for listing in rows:
        dish = listing.dish
        rest = dish.restaurant
        if diet_norm in (DietType.veg.value, DietType.non_veg.value):
            if dish.diet_type.value != diet_norm:
                continue
        if cuisine_norm and cuisine_norm != "all":
            if rest.cuisine.lower() != cuisine_norm:
                continue
        if q_norm:
            haystack = f"{dish.name} {dish.description or ''} {rest.name} {rest.cuisine}".lower()
            if q_norm not in haystack:
                continue

        dist: Optional[float] = None
        rest_lat = getattr(rest, "lat", None)
        rest_lng = getattr(rest, "lng", None)
        if lat is not None and lng is not None and rest_lat is not None and rest_lng is not None:
            dist = round(haversine_km(lat, lng, rest_lat, rest_lng), 1)

        serialized = _serialize_catalog_item(listing, distance_km=dist)
        if max_budget is not None and max_budget > 0 and serialized["grand_total"] > max_budget:
            continue
        items.append(serialized)

    # Sort default catalog by rating desc, then delivery time asc, then grand_total asc
    items.sort(key=lambda it: (-it["rating"], it["delivery_time_minutes"], it["grand_total"]))

    # "Picked for you" highlights best value-rated dishes (up to 4 diverse restaurants)
    picked: list[dict[str, Any]] = []
    seen_rests: set[str] = set()
    value_sorted = sorted(
        items,
        key=lambda it: (
            -(it["rating"] * 20 + (15 if it["coupon_discount"] > 0 else 0) - it["grand_total"] * 0.05),
            it["delivery_time_minutes"],
        ),
    )
    for it in value_sorted:
        if it["restaurant"] not in seen_rests:
            picked.append(it)
            seen_rests.add(it["restaurant"])
        if len(picked) >= 4:
            break
    if len(picked) < 4:
        picked_ids = {p["listing_id"] for p in picked}
        for it in value_sorted:
            if it["listing_id"] not in picked_ids:
                picked.append(it)
                picked_ids.add(it["listing_id"])
            if len(picked) >= 4:
                break

    return {
        "platform": "swiggy",
        "simulated": True,
        "cuisines": all_cuisines,
        "items": items,
        "picked_for_you": picked,
    }


@router.post("/cart")
def menu_cart_action(
    body: MenuCartActionRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    sid = body.session_id or str(uuid.uuid4())
    db_session = db.get(ConversationSession, sid)
    if not db_session:
        if body.session_id:
            raise HTTPException(status_code=404, detail="Session not found")
        init_state = default_state(session_id=sid, language="en-IN")
        db_session = ConversationSession(
            id=sid,
            language="en-IN",
            status=SessionStatus.active,
            state_json=json.dumps(init_state),
        )
        db.add(db_session)
        db.commit()

    raw = json.loads(db_session.state_json) if db_session.state_json else {}
    base = dict(default_state(session_id=sid, language=db_session.language or "en-IN"))
    base.update(raw)
    state = ConversationState(**base)

    prev_cart = list(state.get("cart", []))
    cart_history = list(state.get("cart_history", []))
    pending_question = state.get("pending_question")
    conflict: Optional[dict[str, Any]] = None

    if body.action == "clear":
        new_cart: list[CartItemState] = []
        if prev_cart:
            cart_history = (cart_history + [prev_cart])[-10:]
        pending_question = None
    else:
        if body.listing_id is None:
            raise HTTPException(status_code=400, detail="listing_id is required")
        listing = (
            db.query(PlatformListing)
            .options(joinedload(PlatformListing.dish).joinedload(Dish.restaurant))
            .filter(PlatformListing.id == body.listing_id)
            .first()
        )
        if not listing or not listing.is_available or not listing.dish.is_available:
            raise HTTPException(status_code=404, detail="Listing not available")

        rest_name = listing.dish.restaurant.name
        qty_delta = max(1, min(10, int(body.quantity or 1)))
        existing_idx = next(
            (i for i, c in enumerate(prev_cart) if c["listing_id"] == listing.id and not c.get("person_name")),
            None,
        )

        if body.action in ("add", "replace"):
            if (
                body.action == "add"
                and prev_cart
                and prev_cart[0]["restaurant_name"] != rest_name
            ):
                conflict = {
                    "type": "replace_cart",
                    "listing_id": listing.id,
                    "quantity": qty_delta,
                    "current_restaurant": prev_cart[0]["restaurant_name"],
                    "new_item": listing.dish.name,
                    "new_restaurant": rest_name,
                }
                new_cart = prev_cart
                pending_question = conflict
            else:
                if body.action == "replace" and prev_cart and prev_cart[0]["restaurant_name"] != rest_name:
                    working_cart: list[CartItemState] = []
                    existing_idx = None
                else:
                    working_cart = prev_cart

                if existing_idx is not None:
                    new_qty = min(10, working_cart[existing_idx]["quantity"] + qty_delta)
                    bp = calculate_total(listing, new_qty)
                    merged: CartItemState = {
                        **working_cart[existing_idx],
                        "quantity": bp.quantity,
                        "grand_total_paise": bp.grand_total_paise,
                        "breakdown": bp.to_rupees(),
                    }
                    new_cart = (
                        working_cart[:existing_idx] + [merged] + working_cart[existing_idx + 1 :]
                    )
                else:
                    bp = calculate_total(listing, qty_delta)
                    item: CartItemState = {
                        "listing_id": listing.id,
                        "platform": bp.platform.value,
                        "dish_name": bp.dish_name,
                        "restaurant_name": bp.restaurant_name,
                        "quantity": bp.quantity,
                        "grand_total_paise": bp.grand_total_paise,
                        "breakdown": bp.to_rupees(),
                        "person_name": None,
                    }
                    new_cart = working_cart + [item]
                cart_history = (cart_history + [prev_cart])[-10:]
                pending_question = None

        elif body.action == "inc":
            if existing_idx is None:
                return menu_cart_action(
                    MenuCartActionRequest(
                        session_id=sid, action="add", listing_id=listing.id, quantity=1
                    ),
                    db=db,
                )
            new_qty = min(10, prev_cart[existing_idx]["quantity"] + 1)
            bp = calculate_total(listing, new_qty)
            merged = {
                **prev_cart[existing_idx],
                "quantity": bp.quantity,
                "grand_total_paise": bp.grand_total_paise,
                "breakdown": bp.to_rupees(),
            }
            new_cart = prev_cart[:existing_idx] + [merged] + prev_cart[existing_idx + 1 :]
            cart_history = (cart_history + [prev_cart])[-10:]
            pending_question = None

        elif body.action == "dec":
            if existing_idx is None:
                new_cart = prev_cart
            else:
                cur_qty = prev_cart[existing_idx]["quantity"]
                if cur_qty <= 1:
                    new_cart = prev_cart[:existing_idx] + prev_cart[existing_idx + 1 :]
                else:
                    bp = calculate_total(listing, cur_qty - 1)
                    merged = {
                        **prev_cart[existing_idx],
                        "quantity": bp.quantity,
                        "grand_total_paise": bp.grand_total_paise,
                        "breakdown": bp.to_rupees(),
                    }
                    new_cart = prev_cart[:existing_idx] + [merged] + prev_cart[existing_idx + 1 :]
                cart_history = (cart_history + [prev_cart])[-10:]
            pending_question = None

        elif body.action == "remove":
            new_cart = [c for c in prev_cart if c["listing_id"] != listing.id]
            if len(new_cart) != len(prev_cart):
                cart_history = (cart_history + [prev_cart])[-10:]
            pending_question = None

    if not conflict:
        state["cart"] = new_cart
        state["cart_history"] = cart_history
        state["pending_confirmation"] = False
        state["confirmation_read_back"] = False
        state["pending_question"] = pending_question
    else:
        state["pending_question"] = conflict

    db_session.state_json = json.dumps(dict(state))
    db.commit()

    return {
        "session_id": sid,
        "cart": _format_cart_out(state.get("cart", [])),
        "conflict": conflict,
        "pending_question_type": (state.get("pending_question") or {}).get("type"),
        "grand_total_rupees": round(
            sum(c["grand_total_paise"] for c in state.get("cart", [])) / 100, 2
        ),
    }
