"""Hybrid 3-stage personalized dish recommender.

Merges proven food RecSys patterns:
  1. ACM RecSys Symbolic Constraint Gate (100% safe Veg / Jain / No-Onion-Garlic / Spice / Budget filtering)
  2. Uber Eats Two-Tower Semantic Taste Vector (FastEmbed 384-d)
  3. DoorDash Contextual UCB1 Bandit + IST Meal-Slot Prior + Swiggy FOOD NET Cart Pairing
  4. Maximal Marginal Relevance (MMR) diversity re-ranking + explainable reason pills
"""

from __future__ import annotations

import logging
import math
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session, joinedload

from app.db.food_intelligence import (
    DishIntelligence,
    get_dish_intelligence,
    ist_meal_slot,
    matches_allergens_and_diet,
    normalize_list,
    spice_rank,
)
from app.db.models import Dish, Platform, PlatformListing, Restaurant
from app.db.recommender_repo import RecommenderRepo, recommender_repo
from app.pricing.engine import calculate_total, haversine_km
from app.seed.seed import RESTAURANT_COORDS

logger = logging.getLogger(__name__)

_IST = timezone(timedelta(hours=5, minutes=30))
_EVENT_WEIGHTS = {
    "order_confirmed": 3.0,
    "add_to_cart": 1.6,
    "search_click": 1.1,
    "view_breakdown": 0.65,
    "dismiss": -1.2,
}

_EMBED_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
_EMBEDDER: Any = None
_EMBEDDER_FAILED = False
_DISH_VEC_CACHE: dict[int, list[float]] = {}
_QUERY_VEC_CACHE: dict[str, list[float]] = {}


def _get_embedder() -> Any:
    global _EMBEDDER, _EMBEDDER_FAILED
    if _EMBEDDER is not None:
        return _EMBEDDER
    if _EMBEDDER_FAILED:
        return None
    if os.getenv("DISABLE_EMBEDDINGS", "0") == "1" or os.getenv("DISABLE_ROUTER_WARMUP", "0") == "1":
        _EMBEDDER_FAILED = True
        return None
    try:
        from fastembed import TextEmbedding

        _EMBEDDER = TextEmbedding(model_name=_EMBED_MODEL_NAME)
        return _EMBEDDER
    except Exception as exc:
        logger.warning("Recommender FastEmbed unavailable; using attribute similarity fallback: %s", exc)
        _EMBEDDER_FAILED = True
        return None


def _embed_texts(texts: list[str]) -> Optional[list[list[float]]]:
    embedder = _get_embedder()
    if embedder is None or not texts:
        return None
    try:
        return [[float(x) for x in vec] for vec in embedder.embed(texts)]
    except Exception as exc:
        logger.warning("FastEmbed batch inference failed: %s", exc)
        return None


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


def _normalize_vec(v: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in v))
    if norm <= 0.0:
        return v
    return [x / norm for x in v]


@dataclass
class RecommendationContext:
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    veg_only: bool = False
    jain: bool = False
    no_onion_garlic: bool = False
    max_budget_rupees: Optional[float] = None
    max_spice: Optional[str] = None
    favorite_cuisines: list[str] = field(default_factory=list)
    craving_query: Optional[str] = None
    meal_slot: Optional[str] = None
    cart_dish_names: list[str] = field(default_factory=list)
    cart_listing_ids: set[int] = field(default_factory=set)
    lat: Optional[float] = None
    lng: Optional[float] = None
    limit: int = 4
    diversity_lambda: float = 0.72
    use_embeddings: bool = True
    record_impressions: bool = False


def _dish_descriptor(dish: Dish, rest: Restaurant, intel: DishIntelligence) -> str:
    return (
        f"{dish.name} | {rest.cuisine} | {dish.description or ''} | "
        f"{dish.diet_type.value} | {dish.spice_level.value} | "
        f"{' '.join(intel.mood_tags)} | {' '.join(intel.meal_slots)}"
    )


def _ensure_dish_embeddings(
    candidates: list[tuple[PlatformListing, Dish, Restaurant, DishIntelligence]],
    use_embeddings: bool,
) -> dict[int, list[float]]:
    if not use_embeddings:
        return {}
    missing = [
        (listing.id, _dish_descriptor(dish, rest, intel))
        for listing, dish, rest, intel in candidates
        if listing.id not in _DISH_VEC_CACHE
    ]
    if missing:
        vecs = _embed_texts([txt for _, txt in missing])
        if vecs:
            for (lid, _), vec in zip(missing, vecs):
                _DISH_VEC_CACHE[lid] = vec
    return {
        listing.id: _DISH_VEC_CACHE[listing.id]
        for listing, _, _, _ in candidates
        if listing.id in _DISH_VEC_CACHE
    }


def _embed_single(text: str) -> Optional[list[float]]:
    key = text.strip().lower()
    if not key:
        return None
    if key in _QUERY_VEC_CACHE:
        return _QUERY_VEC_CACHE[key]
    vecs = _embed_texts([text])
    if not vecs:
        return None
    _QUERY_VEC_CACHE[key] = vecs[0]
    return vecs[0]


def _craving_intent_boost(craving: str, dish: Dish, rest: Restaurant, intel: DishIntelligence) -> float:
    q = (craving or "").strip().lower()
    if not q:
        return 0.0
    boost = 0.0
    if any(k in q for k in ("protein", "gym", "fitness", "muscle", "proteen")):
        if intel.protein_g >= 24:
            boost += 0.32
        elif intel.protein_g >= 17:
            boost += 0.14
    if any(k in q for k in ("light", "healthy", "halka", "halaka", "diet", "sick", "stomach")):
        if intel.calories <= 340 or "light" in intel.mood_tags or "healthy" in intel.mood_tags:
            boost += 0.28
        elif intel.calories >= 550:
            boost -= 0.15
    if any(k in q for k in ("spicy", "teekha", "tikha", "chatpata", "hot")):
        if dish.spice_level.value in ("hot", "very_hot") or "spicy" in intel.mood_tags:
            boost += 0.24
    if any(k in q for k in ("sweet", "dessert", "meetha", "mithai", "god")):
        if "sweet" in intel.mood_tags or "dessert" in intel.mood_tags:
            boost += 0.30
    if any(k in q for k in ("coffee", "tea", "chai", "drink", "beverage")):
        if "beverage" in intel.mood_tags:
            boost += 0.35
    if any(k in q for k in ("breakfast", "nashta", "morning", "subah", "sakal")):
        if "breakfast" in intel.meal_slots:
            boost += 0.25
    # Direct lexical match on dish/cuisine/tags
    hay = f"{dish.name} {rest.cuisine} {' '.join(intel.mood_tags)}".lower()
    for token in q.split():
        if len(token) >= 3 and token in hay:
            boost += 0.15
    return boost


def recommend_dishes(
    db: Session,
    ctx: RecommendationContext,
    *,
    repo: RecommenderRepo = recommender_repo,
    history_override: Optional[list[dict[str, Any]]] = None,
    bandit_override: Optional[dict[int, tuple[int, int]]] = None,
) -> dict[str, Any]:
    """Run the 3-stage hybrid recommender and return ranked dishes + reason chips."""
    slot = ctx.meal_slot or ist_meal_slot(datetime.now(_IST).hour)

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

    # ── Stage 1: Hard Symbolic Constraint Gate ─────────────────────────────────
    candidates: list[tuple[PlatformListing, Dish, Restaurant, DishIntelligence, Any]] = []
    max_budget_paise = round(ctx.max_budget_rupees * 100) if ctx.max_budget_rupees and ctx.max_budget_rupees > 0 else None
    max_spice_rank = spice_rank(ctx.max_spice) if ctx.max_spice else None

    for listing in rows:
        dish = listing.dish
        rest = dish.restaurant
        intel = get_dish_intelligence(
            dish.name,
            diet_type=dish.diet_type.value,
            spice_level=dish.spice_level.value,
            cuisine=rest.cuisine,
        )

        if not matches_allergens_and_diet(
            intel,
            dish.diet_type.value,
            veg_only=ctx.veg_only,
            jain=ctx.jain,
            no_onion_garlic=ctx.no_onion_garlic,
        ):
            continue
        if max_spice_rank is not None and spice_rank(dish.spice_level.value) > max_spice_rank:
            continue

        dist: Optional[float] = None
        if ctx.lat is not None and ctx.lng is not None and rest.name in RESTAURANT_COORDS:
            r_lat, r_lng = RESTAURANT_COORDS[rest.name]
            dist = round(haversine_km(ctx.lat, ctx.lng, r_lat, r_lng), 1)

        bp = calculate_total(listing, 1, distance_km=dist)
        if max_budget_paise is not None and bp.grand_total_paise > max_budget_paise:
            continue

        candidates.append((listing, dish, rest, intel, bp))

    if not candidates:
        return {
            "meal_slot": slot,
            "items": [],
            "paired_addons": [],
            "total_eligible": 0,
        }

    # ── Stage 2: Load User History + Bandit Stats + Two-Tower Vectors ──────────
    history = (
        history_override
        if history_override is not None
        else repo.get_user_history(user_id=ctx.user_id, session_id=ctx.session_id)
    )
    bandit_map = (
        bandit_override if bandit_override is not None else repo.get_bandit_stats(slot)
    )

    dish_vecs = _ensure_dish_embeddings(
        [(l, d, r, i) for l, d, r, i, _ in candidates],
        use_embeddings=ctx.use_embeddings,
    )

    # Compute User/Context Tower embedding (Two-Tower online user vector)
    user_vec: Optional[list[float]] = None
    ordered_dish_names: dict[str, float] = {}
    ordered_listing_counts: dict[int, int] = {}
    positive_history_anchors: list[tuple[str, list[float], float]] = []
    fav_cuisines_lower = set(normalize_list(ctx.favorite_cuisines))

    if history:
        accum: Optional[list[float]] = None
        for ev in history:
            w_base = _EVENT_WEIGHTS.get(ev.get("event_type", ""), 0.5)
            decay = math.exp(-0.12 * float(ev.get("age_days", 0.0)))
            w = w_base * decay
            dname = str(ev.get("dish_name", ""))
            lid = int(ev.get("listing_id", 0))
            if ev.get("event_type") == "order_confirmed" and dname:
                ordered_listing_counts[lid] = ordered_listing_counts.get(lid, 0) + 1
                ordered_dish_names[dname] = ordered_dish_names.get(dname, 0.0) + w
            vec = dish_vecs.get(lid) if lid in dish_vecs else _embed_single(
                f"{dname} {ev.get('cuisine', '')} {ev.get('diet_type', '')}"
            )
            if vec is not None:
                if accum is None:
                    accum = [x * w for x in vec]
                else:
                    accum = [a + x * w for a, x in zip(accum, vec)]
                if w > 0 and dname:
                    positive_history_anchors.append((dname, vec, w))
        if accum is not None:
            user_vec = _normalize_vec(accum)

    if fav_cuisines_lower and ctx.use_embeddings:
        fav_vec = _embed_single(" ".join(sorted(fav_cuisines_lower)))
        if fav_vec is not None:
            if user_vec is None:
                user_vec = fav_vec
            else:
                user_vec = _normalize_vec([u + 0.55 * f for u, f in zip(user_vec, fav_vec)])

    craving_vec: Optional[list[float]] = None
    if ctx.craving_query and ctx.use_embeddings:
        craving_vec = _embed_single(ctx.craving_query)
        if craving_vec is not None:
            if user_vec is None:
                user_vec = craving_vec
            else:
                user_vec = _normalize_vec([0.45 * u + 0.85 * c for u, c in zip(user_vec, craving_vec)])

    # Collect cart items' FOOD NET pairing targets
    cart_names = [n for n in ctx.cart_dish_names if n]
    pair_targets: dict[str, str] = {}  # target_dish_lower -> source_cart_dish
    for cname in cart_names:
        c_intel = get_dish_intelligence(cname)
        for tgt in c_intel.pairs_with:
            pair_targets[tgt.lower()] = cname

    # Total impressions in this meal slot for UCB1 logarithm term
    total_slot_impressions = sum(
        max(1, imp) for imp, _ in bandit_map.values()
    ) + len(candidates) * 5

    scored_candidates: list[dict[str, Any]] = []
    for listing, dish, rest, intel, bp in candidates:
        lid = listing.id

        # 1. Semantic taste + craving score
        if user_vec is not None and lid in dish_vecs:
            cos_val = _cosine(user_vec, dish_vecs[lid])
            sem_score = max(0.0, min(1.0, (cos_val + 0.15) / 1.15))
        else:
            sem_score = 0.5

        craving_bonus = _craving_intent_boost(ctx.craving_query or "", dish, rest, intel)
        fav_bonus = 0.20 if rest.cuisine.lower() in fav_cuisines_lower else 0.0

        # 2. Time-of-day IST meal-slot prior
        if intel.meal_slots and intel.meal_slots[0] == slot:
            slot_score = 1.0
        elif slot in intel.meal_slots:
            slot_score = 0.80
        else:
            slot_score = 0.22

        # 3. DoorDash-style Contextual UCB1 Bandit score
        imp, conv = bandit_map.get(lid, (0, 0))
        eff_imp = intel.alpha_prior + intel.beta_prior + imp
        eff_conv = intel.alpha_prior + conv
        mean_ctr = eff_conv / eff_imp
        ucb_explore = math.sqrt((2.0 * math.log(total_slot_impressions + 10.0)) / eff_imp)
        ucb_score = min(1.0, mean_ctr + 0.22 * ucb_explore)

        # 4. Swiggy FOOD NET cart pairing score
        paired_source: Optional[str] = None
        d_lower = dish.name.lower()
        if lid not in ctx.cart_listing_ids:
            if d_lower in pair_targets:
                paired_source = pair_targets[d_lower]
            else:
                for cname in cart_names:
                    if cname.lower() in [p.lower() for p in intel.pairs_with]:
                        paired_source = cname
                        break
        pair_score = 1.0 if paired_source else 0.0

        # 5. Value + rating + delivery speed + proximity
        rating_norm = max(0.0, min(1.0, (bp.rating - 3.0) / 2.0))
        coupon_norm = min(1.0, (bp.coupon_discount_paise / max(1, bp.grand_total_paise)) * 4.0)
        speed_norm = max(0.0, min(1.0, 1.0 - (bp.delivery_time_minutes - 15) / 45.0))
        dist_norm = (
            max(0.0, min(1.0, 1.0 - bp.distance_km / 15.0))
            if bp.distance_km is not None
            else 0.5
        )
        value_score = 0.40 * rating_norm + 0.25 * coupon_norm + 0.25 * speed_norm + 0.10 * dist_norm

        relevance = (
            0.34 * sem_score
            + 0.24 * slot_score
            + 0.18 * ucb_score
            + 0.14 * pair_score
            + 0.10 * value_score
            + craving_bonus
            + fav_bonus
        )

        # Determine clear, truthful reason chip
        prior_orders = ordered_listing_counts.get(lid, 0)
        if paired_source:
            reason = f"Pairs with {paired_source}"
            reason_code = "pair"
        elif prior_orders > 0:
            reason = "Ordered before"
            reason_code = "reorder"
        elif ctx.craving_query and ("protein" in ctx.craving_query.lower() or "gym" in ctx.craving_query.lower()) and intel.protein_g >= 20:
            reason = f"High protein · {intel.protein_g}g"
            reason_code = "nutrition"
        elif positive_history_anchors and lid in dish_vecs and sem_score >= 0.62:
            best_anchor = max(
                positive_history_anchors,
                key=lambda a: _cosine(a[1], dish_vecs[lid]) * a[2],
            )
            if best_anchor[0].lower() != dish.name.lower():
                reason = f"Similar to {best_anchor[0]}"
                reason_code = "taste"
            else:
                reason = "Matches your taste"
                reason_code = "taste"
        elif fav_bonus > 0:
            reason = f"Favorite · {rest.cuisine}"
            reason_code = "cuisine"
        elif slot_score >= 0.99 and bp.coupon_discount_paise > 0:
            reason = f"{slot.title()} Pick · Save ₹{round(bp.coupon_discount_paise / 100)}"
            reason_code = "slot_deal"
        elif slot_score >= 0.99:
            reason = f"Top {slot.title()} Pick"
            reason_code = "slot"
        elif bp.coupon_discount_paise > 0:
            reason = f"Save ₹{round(bp.coupon_discount_paise / 100)} · ★ {bp.rating:.1f}"
            reason_code = "deal"
        else:
            reason = f"★ {bp.rating:.1f} · {bp.delivery_time_minutes} min"
            reason_code = "rating"

        item_dict = bp.to_rupees()
        item_dict.update(
            {
                "listing_id": lid,
                "dish_id": dish.id,
                "restaurant_id": rest.id,
                "cuisine": rest.cuisine,
                "locality": rest.locality,
                "description": dish.description or "",
                "diet_type": dish.diet_type.value,
                "spice_level": dish.spice_level.value,
                "calories": intel.calories,
                "protein_g": intel.protein_g,
                "jain_safe": intel.jain_safe,
                "no_onion_garlic_safe": intel.no_onion_garlic_safe,
                "meal_slots": list(intel.meal_slots),
                "mood_tags": list(intel.mood_tags),
                "reason": reason,
                "reason_code": reason_code,
                "score": round(relevance, 4),
            }
        )
        scored_candidates.append(item_dict)

    # Sort descending by raw relevance first
    scored_candidates.sort(key=lambda x: (-x["score"], x["delivery_time_minutes"], x["grand_total"]))

    # ── Stage 3: Maximal Marginal Relevance (MMR) Diversity Re-Ranking ─────────
    selected: list[dict[str, Any]] = []
    remaining = list(scored_candidates)
    target_limit = max(1, ctx.limit)
    lam = max(0.0, min(1.0, ctx.diversity_lambda))

    while remaining and len(selected) < target_limit:
        if not selected:
            pick_idx = 0
        else:
            best_mmr = -1e9
            pick_idx = 0
            for idx, cand in enumerate(remaining):
                cand_lid = cand["listing_id"]
                max_sim = 0.0
                for chosen in selected:
                    sim = 0.0
                    if cand["restaurant"] == chosen["restaurant"]:
                        sim += 0.55
                    if cand["cuisine"] == chosen["cuisine"]:
                        sim += 0.25
                    if cand_lid in dish_vecs and chosen["listing_id"] in dish_vecs:
                        sim += 0.20 * max(0.0, _cosine(dish_vecs[cand_lid], dish_vecs[chosen["listing_id"]]))
                    if sim > max_sim:
                        max_sim = sim
                mmr = lam * cand["score"] - (1.0 - lam) * max_sim
                if mmr > best_mmr:
                    best_mmr = mmr
                    pick_idx = idx
        selected.append(remaining.pop(pick_idx))

    paired_addons = [
        it for it in scored_candidates if it["reason_code"] == "pair"
    ][:3]

    if ctx.record_impressions and selected:
        repo.record_impressions([it["listing_id"] for it in selected], slot)

    return {
        "meal_slot": slot,
        "items": selected,
        "paired_addons": paired_addons,
        "total_eligible": len(scored_candidates),
    }
