# Campus Dabba — Implementation & Architecture Guide

Campus Dabba is MealMate AI's voice-first, multilingual (English, Hindi, Marathi, Hinglish, Marathlish) campus meal subscription product. Rather than spinning up a separate application, Campus Dabba lives inside a `mode: "food_order" | "dabba"` branch of the existing MealMate agent, pricing engine, and React UI.

---

## 1. Architecture Overview

```mermaid
flowchart TD
    UI["React UI (AssistantPage + DabbaModeToggle)"]
    UI -->|"/api/chat (mode, dabba_state)"| Graph["Agent Graph (graph.py)"]
    UI -->|"/api/dabba/* (14 REST endpoints)"| API["FastAPI Dabba Router (api/dabba.py)"]

    Graph --> Safety{"Deterministic Safety Bypasses<br/>(confirm_dabba_subscribe, select_plan,<br/>select_drop_point, join_squad)"}
    Safety -->|"Match"| DabbaNodes["Dabba Nodes (graph.py)"]
    Safety -->|"No Match"| Norm["normalize_code_mixed()"]
    Norm --> Router["SemanticRouter (NeonVectorStore + MiniLM-L12-v2, 384-d)"]

    Router -->|"subscribe_plan / view_menu / vote_menu /<br/>check_credits / set_drop_point / join_squad /<br/>switch_to_dabba / switch_to_food"| DabbaNodes
    Router -->|"food_order intents"| FoodNodes["Food Order Nodes (nodes.py)"]

    DabbaNodes --> Pricing["Pricing Engine: compute_total(mode='dabba')"]
    DabbaNodes --> Repo["Neon Dabba Repository (dabba_repo.py)"]
    API --> Repo
    Repo --> Neon[("Neon Postgres<br/>campus_kitchens, drop_points, meal_plans,<br/>subscriptions, dabba_credits, dabba_squads, menu_votes")]
```

### Key Files
- **NLU & Eval**: `backend/app/lang/exemplars.json` (612 exemplars), `backend/app/agent/eval_set.json` (546 held-out utterances), `backend/app/lang/normalize.py`, `backend/app/agent/llm.py` (`extract_invite_code`, `match_drop_point`, `extract_vote_item`).
- **Database & Seed**: `backend/app/db/migrations/002_dabba.sql`, `backend/app/db/seed_dabba.py`, `backend/app/db/dabba_repo.py`.
- **Pricing & Safety**: `backend/app/pricing/engine.py` (`DabbaPriceBreakdown`, `compute_total`), `backend/app/agent/nodes.py` (`assert_no_fee_language`).
- **Agent & API**: `backend/app/agent/state.py`, `backend/app/agent/graph.py`, `backend/app/api/dabba.py`, `backend/app/main.py`.
- **Frontend**: `frontend/src/types.ts`, `frontend/src/api.ts`, `frontend/src/store/useMealMateStore.ts`, `frontend/src/i18n.ts`, `frontend/src/pages/AssistantPage.tsx`, `frontend/src/components/dabba/*` (8 components).

---

## 2. All-Inclusive Pricing Guarantee

On-demand food delivery apps break down food, delivery, packaging, platform fee, and GST at checkout. Campus Dabba locks an **all-inclusive integer-paise price** up front:

- `compute_total(items=None, mode="dabba", plan=plan, credits_balance_paise=0)` returns `DabbaPriceBreakdown` with:
  - `all_inclusive=True`
  - `total_paise = price_per_meal_paise * days_per_week` (all integer paise; zero floats)
  - Legacy fee fields (`food_paise`, `delivery_paise`, `platform_fee_paise`, `packaging_paise`, `tax_paise`, `coupon_paise`) all set to `0`
  - `included_components` (`kitchen_share_paise`, `logistics_paise`, `packaging_paise`, `tax_paise`) computed deterministically for internal audit and the opt-in `"What's included?"` expandable sheet (`DabbaCheckoutSheet.tsx`), **never** shown in plan card headlines or checkout totals.
- **NLG Guard (`assert_no_fee_language`)**: Every Dabba response is checked against regex rules forbidding rupee fee amounts (`₹17.58 platform fee`) or extra GST claims (`5% GST extra`), while allowing reassuring phrases (`all-inclusive`, `no hidden fees`).

### Enforcement Tests (`backend/app/agent/test_dabba.py`)
1. `test_dabba_price_is_locked`: Asserts `all_inclusive=True`, zero legacy fee fields, integer paise math, and `sum(included_components.values()) == total_paise`.
2. `test_dabba_nlg_rejects_fee_amounts`: Asserts reassuring copy passes and deliberate `"₹17.58 platform fee"` / `"5% GST extra"` raises `AssertionError` in `dabba` mode.
3. `test_dabba_nlg_reassures`: Asserts live Dabba plan-listing NLG includes all-inclusive / no-hidden-fees reassurance and passes `assert_no_fee_language`.

---

## 3. Mode Branch vs. Two Apps

- **Session State (`ConversationState`)**: Adds `mode: Literal["food_order", "dabba"]` (default `"food_order"`) and `dabba_state: DabbaState` alongside `cart`.
- **State Preservation**: Switching between `food_order` and `dabba` (via voice intents `switch_to_dabba` / `switch_to_food` or the header `DabbaModeToggle`) preserves both `cart` and `dabba_state` independently (`test_dabba_mode_switch_preserves_state`).
- **Frontend Store (`usePrefsStore`)**: Persists `mode` and `dabbaState` separately from `useCartStore`.

---

## 4. Milk Run Logistics

Instead of point-to-point courier dispatch, Campus Dabba batches deliveries to fixed campus drop points during fixed meal windows:
- **Seeded Campuses**: `IIT Bombay Hostel Zone` and `IIM Bangalore Mess Road` (6 `campus_kitchens`, 6 `drop_points`, 6 `meal_plans` priced ₹55–₹65/meal).
- **Fixed Windows**: Lunch `12:30:00–13:00:00`, Dinner `19:30:00–20:00:00`.
- **Slot Validation**: `match_drop_point()` matches user utterances against seeded drop-point labels; invalid drop points are rejected (`test_dabba_drop_point_validation`).

---

## 5. Campus Moment: Menu Voting & Squads

- **Menu Voting (`menu_votes`)**: Users view the weekly menu (`DabbaMenuWeek`) and vote on dishes via chat (`vote_menu`) or UI buttons; tallies are persisted per `(plan_id, week_start, item_key)`.
- **Squads (`dabba_squads`)**: Users can create a hostel/drop-point squad receiving a 6-character uppercase alphanumeric `invite_code` (`[A-Z0-9]{6}`) or join an existing squad via `extract_invite_code()` / `DabbaSquadPanel` (`test_dabba_squad_invite_code_format`).
- **Credits (`dabba_credits`)**: Tracks `balance_paise` and `meals_remaining` with demo top-up support (`DabbaCreditsWidget`).

---

## 6. Live MCP Fallback

- `GET /dabba/availability` returns `{"demo": true, "live_mcp": false}`.
- When the user toggles **Live Swiggy** mode in `AssistantPage.tsx`, `DabbaModeToggle` disables the Dabba button and displays the `Coming soon on Swiggy` badge.
- `ALLOWED_FOOD_TOOLS` in `backend/app/mcp/swiggy_client.py` remains untouched (`place_food_order` is never exposed or called; verified by `test_dabba_never_calls_place_food_order`).

---

## 7. What Was Not Built & Why

- **Real Payments / UPI / Swiggy Checkout**: MealMate AI is strictly a demo/prototype assistant; no real money movement or live order placement is permitted.
- **Dynamic Courier Routing**: Campus Dabba uses fixed Milk Run drop points and time windows to keep per-meal pricing locked at ₹55–₹65.
- **Kitchen Onboarding Portal**: Kitchens, drop points, and plans are seeded idempotently via `backend/app/db/seed_dabba.py` rather than an admin CMS.

### Test Rationale & Database Configuration
- **Database convention:** The vector store reads `DATABASE_URL` (with `NEON_DATABASE_URL` / `VECTOR_DATABASE_URL` as optional overrides). If a future change introduces a second Postgres database (e.g., a separate analytics DB), use `VECTOR_DATABASE_URL` for the exemplar DB to disambiguate — do not overload `DATABASE_URL`.
- On a fresh clone before `.env` is configured, `pytest` skips the live DB accuracy gates (`test_single_query_latency`, `test_nlu_accuracy_gate_against_neon`, `test_dabba_accuracy_gate_against_neon`) when `DATABASE_URL` is unset, which is expected.
- `backend/app/agent/test_dabba.py` covers 10 tests: locked pricing, NLG fee guards, NLG reassurance, MCP checkout isolation, full end-to-end Dabba conversation flow, deterministic confirmation bypass before `router.route()`, mode-switch state preservation, drop-point validation, squad invite-code format, and menu-vote toggling / one-vote-per-day enforcement. The live Neon Dabba NLU accuracy gate (`> 0.85` overall, `> 0.80` per Dabba intent) runs in `backend/app/agent/test_nlu_accuracy.py`.

---

## User Identity

- **Phone-based soft identity (no OTP for demo):** `POST /identity/claim` normalizes Indian 10-digit mobile numbers (`+91` optional) and links `session_id` to `users` via `session_user_links` (`backend/app/db/migrations/003_users.sql`, `backend/app/db/identity_repo.py`).
- **Cross-device recovery via `session_user_links`:** Claiming a phone number on a new device/session checks if the current `session_id` has zero `subscriptions` and zero `dabba_credits`. Only when the current session is empty does `IdentityRepo.claim()` migrate `subscriptions`, `dabba_credits`, `menu_votes`, and `dabba_squads.member_session_ids` from the user's prior linked sessions inside a single transaction (`test_claim_does_not_overwrite_nonempty_session`).
- **Session persistence & validation:** The frontend persists `sessionId` and `user` in `localStorage` (`mealmate-prefs-v1`), validates `GET /sessions/{id}` on mount, and sends `PATCH /sessions/{id}/language` on language switches instead of creating a new session. Body-param `/dabba/*` POST endpoints validate `session_id` against `conversation_sessions` (`404` on phantom sessions).
- **Production path:** Phone OTP (Swiggy-aligned) is the intended production upgrade. Google OAuth was considered and deferred — Swiggy itself uses phone-first identity, and Google OAuth adds redirect/consent-screen/token-verification complexity without strategic alignment.

---

## Zomato references in the codebase

- The `Platform.zomato` enum (`backend/app/db/models.py`), `"zomato"` rows in `backend/app/seed/seed.py`, `"Zomato"` in `backend/app/api/sarvam.py` STT `keyterms`, and `Platform.zomato` test cases (`backend/app/pricing/test_engine.py`, `backend/app/agent/test_agent.py`, `backend/app/agent/test_step6.py`) are **test-fixture and STT-recognition artifacts only**, not product features.
- No Zomato data is exposed in the student-facing UI (`ComparisonCard.tsx` was replaced by `CampusDabbaTeaserCard.tsx` on `LandingPage.tsx`).
- MealMate's product surface is Swiggy-first and Swiggy-only. If a future change removes the backend test fixtures, a `test_no_zomato_references_in_source` guard can be added then (not yet needed while backend fixtures retain `Platform.zomato`).
