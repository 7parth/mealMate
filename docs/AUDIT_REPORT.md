# MealMate AI — Swiggy Hackathon Audit Report

> **Hackathon Problem Statement & Judging Criteria**: Not found in `README.md` or the repository (`unverified`). Per `AGENTS.md`, the prototype scope is a voice-first food ordering assistant for India supporting Marathi, Hindi, and English over **simulated** Swiggy options and Campus Dabba meal plans, preparing a **demo** order after explicit confirmation with zero real orders or payments and keyless `docker compose up --build` boot.

---

## 1. Feature Inventory

| Feature / Intent / Screen | Implementation | Status | Evidence |
|---|---|---|---|
| **Landing Page (`/`)** | `frontend/src/pages/LandingPage.tsx` | **Working end-to-end** | Static GSAP showcase + CTA to `/assistant` |
| **Menu-First Storefront (`/assistant`)** | `StorefrontMenuGrid.tsx`, `GET /menu/*`, `POST /menu/cart` | **Working end-to-end** | Verified in `frontend` Vite build (`3.20s–4.82s`) |
| **Zero-Scroll Voice Orb & Corner Action Card** | `VoiceOrb.tsx`, `MorphingAssistantBubble.tsx`, `AssistantPage.tsx` | **Working end-to-end** | Optimistic bubble, `"heard: <original>"` + `Undo` (`skip_asr_correction`), `GhostCursorLayer` |
| **Simulated Food Ordering (`search`, `add_to_cart`, `add_more`, `double_qty`, `remove_item`, `remove_one`, `undo`, `read_cart`, `confirm_order`, `cancel`, `set_address`, `select_result`, `list_options`, `order_status`, `vague_query`)** | `backend/app/agent/graph.py`, `pricing/engine.py`, `api/chat.py`, `api/orders.py` | **Working end-to-end** (simulated catalog & demo orders) | `test_multilingual_nlu.py`, `test_mcp_addresses.py` pass |
| **Hybrid Recommendation Engine ("Picked for you")** | `005_recommender.sql`, `recommender_repo.py`, `api/recommender.py` | **Partial / unverified live DB** | Wired in backend & UI; live Neon DB queries not re-run in this audit |
| **Phone OTP Login & Cross-Device Preferences** | `003_users.sql`, `004_auth.sql`, `auth_repo.py`, `api/auth.py` | **Partial** | Demo OTP flow (no SMS gateway); requires `DATABASE_URL` |
| **Campus Dabba (`subscribe_plan`, `check_credits`, `view_menu`, `vote_menu`, `set_drop_point`, `join_squad`)** | `002_dabba.sql`, `dabba_repo.py`, `api/dabba.py`, `components/dabba/*` | **Partial** (demo-only, mocked/seed kitchens & plans) | Seeded kitchens/plans in `seed_dabba.py`; live DB persistence unverified in this offline run |
| **Live Swiggy MCP (Search, Addresses, Cart Preview)** | `backend/app/mcp/swiggy_client.py`, `api/swiggy_mcp.py` | **Partial / unverified live** | OAuth 2.1 PKCE implemented; `swiggy_client.is_connected() == False` locally |
| **Real Checkout / Payments / Zomato Comparison** | Out of scope (`AGENTS.md`) | **Mocked / Disabled** | `place_food_order` intentionally excluded; all orders are demo-only |

---

## 2. Swiggy MCP

- **Live Staging `tools/list`**: **unverified** (`swiggy_client.is_connected()` returned `False` — no active Swiggy OAuth token in this environment, so `session.list_tools()` against `https://mcp.swiggy.com/food` could not be executed).
- **Tools Our Client Uses** (`backend/app/mcp/swiggy_client.py`, `_ALLOWED_FOOD_TOOLS`):
  - `get_addresses`
  - `search_restaurants`
  - `search_menu`
  - `update_food_cart`
  - `get_food_cart`
- **Tools Not Used / Excluded**:
  - `place_food_order`, `confirm_order`, and any payment/checkout/non-food MCP servers (`instamart`, `dineout`).
- **Why `place_food_order` Is Not Exposed**:
  - Hard safety rule in `AGENTS.md` and `swiggy_client.py`: no real orders or payments may ever occur in the prototype.
- **What It Would Take to Enable `place_food_order` in Staging Behind T2 Confirmation**:
  1. Add `"place_food_order"` to `_ALLOWED_FOOD_TOOLS` in `swiggy_client.py` behind an explicit environment gate (e.g., `SWIGGY_STAGING_CHECKOUT=1` pointing to a staging MCP URL, never prod).
  2. Add a `place_live_swiggy_order` `T2` tool in `planner/tools.py` + `policy.py` requiring `explicit_user_confirm=True` against a pending deterministic confirmation card (`items`, `quantities`, `total_paise`, `address_id`, voice read-back) and an authenticated user-scoped OAuth token.
  3. Enforce idempotency keys and `MAX_ORDER_PAISE` / rate limits before calling `call_food_tool("place_food_order", ...)`.

---

## 3. Campus Dabba

- **Tables (`backend/app/db/migrations/002_dabba.sql`)**:
  - `campus_kitchens`, `drop_points`, `meal_plans`, `subscriptions`, `dabba_credits`, `dabba_squads`, `menu_votes`.
- **Flows**:
  - **Plans**: View lunch/dinner weekly plans (`all_inclusive=True`, ₹55–₹65/meal, legacy fees zeroed in `compute_total(mode="dabba")`), select plan, confirm demo subscription.
  - **Credits**: Top-up demo credits (`+ Top up ₹110`) and track `balance_paise` / `meals_remaining`.
  - **Drop Points**: Pick campus pickup point + 30-min window (`Hostel Gate 2`, `Library Block`, `Main Canteen`, `Mess Road`, `Academic Block B`, `Hostel Gate 1`).
  - **Menu Voting & Squads**: Vote on weekly menu items (`menu_votes`) and join/create squads via invite code (`dabba_squads`).
- **Real Data vs. Seed Data**:
  - All 6 `CAMPUS_KITCHENS`, 6 `DROP_POINTS`, `WEEK_MENU_NORTH`, `WEEK_MENU_HOMESTYLE`, and 6 `MEAL_PLANS` in `backend/app/db/seed_dabba.py` are **demo seed data**. User-created `subscriptions`, `dabba_credits`, `dabba_squads`, and `menu_votes` rows in Neon Postgres are persisted session/user state (**live DB execution unverified** in this offline audit).

---

## 4. Voice and Languages

- **Supported Languages**: `en-IN` (English / Indian-English), `hi-IN` (Hindi + Hinglish), `mr-IN` (Marathi + Marathlish).
- **ASR Paths**:
  1. **Browser Web Speech API** (`SpeechRecognition` / `webkitSpeechRecognition`, `maxAlternatives=5`): Primary keyless path.
  2. **Groq Whisper (`whisper-large-v3-turbo`)** (`GroqWhisperAsrProvider`, `POST /api/asr/transcribe`): Scoped `<=224`-token spoken-style catalog biasing `prompt`; triggered via `MediaRecorder` fallback when Chrome confidence `< 0.60` (requires `GROQ_API_KEY` — **currently unset**).
  3. **Local Whisper (`faster-whisper`)** (`LocalWhisperAsrProvider`): Optional lazy-loaded local fallback (`ASR_PROVIDER=local_whisper`, `faster_whisper` **not installed** in `backend/.venv`).
  4. **Sarvam Saaras v4 (`saaras:v4`, `codemix` mode)** (`SarvamAsrProvider`, `/sarvam/transcribe`): Optional Indic STT/TTS path (requires `SARVAM_API_KEY` — **unverified live**).
- **ASR Post-Correction Metrics** (synthetic 502-utterance gold set + 50 unseen template-shift patterns):
  - **Dev (`N=252`)**: Overall WER `0.0511`, Translit WER `0.0072`, Entity Recall `1.0000`, Entity Precision `1.0000`, Clean False-Edit `0.0000`, p95 `4.560 ms`.
  - **Frozen Test (`N=250`)**: Overall WER `0.0505`, Translit WER `0.0084`, Entity Recall `1.0000`, Entity Precision `1.0000`, Clean False-Edit `0.0000`, p95 `8.491 ms`.
  - **Template-Shift (`N=50`)**: Overall WER `0.0284`, Entity Recall `0.9524`, Entity Precision `0.9756`, Clean False-Edit `0.1000`, p95 `7.767 ms`.
- **Real-Audio Test Status**: **unverified** (0 real microphone recordings collected in `local_recordings/` yet; `svarah.jsonl`, `lahaja.jsonl`, and `hingcos.jsonl` are not present under `external/`).

---

## 5. Planner and Policy

- **Flag**: `USE_LLM_PLANNER=0` by default (falls back to Semantic Router + rule-based NLU).
- **Typed Tool List & Risk Tiers (`backend/app/agent/planner/tools.py`)**:
  - **T0 (Read/No Side Effects)**: `search_menu`, `show_cart`, `view_dabba_menu`, `check_credits`, `order_status`
  - **T1 (Reversible Edits, Undo Shown)**: `add_item`, `remove_item`, `update_quantity`, `undo_cart`, `vote_menu`
  - **T2 (Irreversible / Money / Address, Explicit Confirmation Card + Read-Back)**: `set_drop_point`, `set_address`, `subscribe_plan`, `place_order`, `cancel_order`
- **Deterministic Policy Limits (`policy.py`)**:
  - `MAX_TOOLS_PER_TURN = 3` (circuit breaker), `MAX_CART_ITEMS = 15`, `MAX_QTY_PER_ITEM = 10`, `MAX_ORDER_PAISE = 500000` (₹5,000), `MAX_TURNS_PER_MIN = 30`.
  - Entities must ground against `CatalogPhoneticIndex`; `set_address` restricted to `{home, office, hostel}`; `place_order`/`cancel_order` never trust LLM `confirm=True`.
- **Known Failure Cases**:
  - Multi-item / complex cart edits in a single utterance exceeding `MAX_TOOLS_PER_TURN = 3` hit the circuit breaker.
  - `set_drop_point` requires `ProviderItem(source="drop_point")` in the active catalog index (empty when `CampusDabbaProvider` is not selected).
- **Evaluation Numbers**:
  - **Deterministic Reference Harness (`k=8`, `eval_planner.py`)**: `pass^1 = 1.0000`, `pass^8 = 1.0000`, `wrong_action_rate = 0.0000`, `t2_without_confirmation = 0`, `adversarial_unauthorized_t1_t2 = 0`, `p95 = 0.310 ms`.
  - **Real-LLM (`USE_LLM_PLANNER=1`) Eval Numbers**: **unverified** (`GEMINI_API_KEY`, `GOOGLE_API_KEY`, and `GROQ_API_KEY` are not set in `backend/.env` or environment).

---

## 6. Demo Readiness

- **Three Most Reliable End-to-End Flows**:
  1. **Typed / Clean-Voice Simulated Search → Add → Cart → Confirm Demo Order** (deterministic pricing, integer paise, demo order ID, 37/37 backend unit tests green).
  2. **Noisy Indian-English / Mixed-Script Dish Grounding** (`"Which Biryani under 200"`, `"masala those"`, `"व्हेज बिर्याणी under 200"` → grounded in `< 9 ms` p95 with `"heard: <original>"` + `Undo`).
  3. **Zero-Scroll Voice Orb + Corner Action Card + Ghost Cursor Choreography** (verified in `frontend` production build).
- **Three Flakiest Flows**:
  1. **Live Swiggy MCP Checkout / Menu Search**: Depends on external OAuth 2.1 session (`mcp.swiggy.com`), currently disconnected (`False`).
  2. **Chrome Web Speech API in Noisy Environments / Indic Code-Mixing**: Without `GROQ_API_KEY` or `SARVAM_API_KEY`, low-confidence `MediaRecorder` fallback silently returns `503` and falls back to Chrome's raw transcript.
  3. **Semantic Router / Neon Cold Starts**: Remote Neon `pgvector` WAN round-trips (~333 ms) and scale-to-zero cold starts when `DATABASE_URL` is used.
- **What Breaks Offline or on Rate Limits**:
  - Without `DATABASE_URL` / Neon: Semantic Router accuracy gates skip; Campus Dabba / Auth / Recommender DB calls fail unless using local SQLite/seed fallback.
  - Without `GROQ_API_KEY` / `GEMINI_API_KEY` / `SARVAM_API_KEY`: Server Whisper, Sarvam TTS/STT, and LLM Planner/Selector fall back to browser Web Speech + `speechSynthesis` + rule-based slots.
- **What a Cached Fallback Would Need**:
  - Local SQLite snapshot of `exemplars`, `dishes`, `meal_plans`, and `drop_points` (already partially supported via `seed_dabba.py` fallback and `USE_LLM_PLANNER=0` deterministic path).

---

## 7. UI

- **Screens**: `/` (`LandingPage.tsx`), `/assistant` (`AssistantPage.tsx` with `Order Food`, `Campus Dabba`, `Live Swiggy MCP`, and `Settings ⚙` views).
- **How a Judge Sees the Trace**:
  - User pill shows corrected text + subtle `heard: "<original>"` with a one-tap `Undo` button (`skip_asr_correction: true`).
  - Corner Action Card (`MorphingAssistantBubble`) + `GhostCursorLayer` show live step execution (`Heard → Understanding → Finding → Clicking + ADD`).
  - T2 confirmations present a deterministic read-back prompt/card before order placement.
  - Backend `trace_id`, planner output, and policy decisions are logged in `mealmate.planner` (`observability.py`) — **not** surfaced in a judge-facing UI drawer yet.
- **Accessibility Gaps**:
  - `VoiceOrb` and `MorphingAssistantBubble` include `aria-pressed`, `aria-live="polite"`, and `prefers-reduced-motion` (`motion-reduce`), **but** full keyboard-trap audit on modal open, WCAG contrast check on `cream/65` secondary captions over `terracotta`, and Playwright execution in CI are **unverified**.

---

## 8. Data and Privacy

- **Backend DB (`models.py`, `001`–`005` migrations)**:
  - `conversation_sessions` (session state JSON, language, status — no automatic TTL cleanup).
  - `demo_orders`, `cart_items`, `users` (`phone`, `display_name`, `preferences_json`, `last_login_at`), `session_user_links`, `otp_challenges` (`code_hash`, `expires_at`, `attempts`, `consumed`).
  - `subscriptions`, `dabba_credits`, `dabba_squads`, `menu_votes`, `user_food_events`.
- **Browser `localStorage` (`mealmate-prefs-v1`)**: `sessionId`, `user` (`id`, `phone`, `displayName`), `language`, `speechRate`, dietary toggles, saved address labels, `showActionFlow`.
- **Geolocation**: `lat`/`lng` sent in-memory per `POST /chat` request for distance ranking only; **never persisted** in DB.
- **Dev Audio Logs**: Disabled by default (`ENABLE_DEV_AUDIO_LOG=1` + localhost required); stored locally in gitignored `backend/app/agent/eval/local_recordings/`.
- **Log Redaction**: `observability.py` redacts phone numbers, emails, and `room/floor/wing` substrings in planner logs.

---

## 9. Cost and Latency per Turn

- **Keyless / Deterministic Path (`USE_LLM_PLANNER=0`, `LLM_PROVIDER=none`)**:
  - **Cost**: `$0.00 / turn`.
  - **ASR Post-Correction**: `1.4–2.0 ms` p50, `4.6–8.5 ms` p95 (measured on 250–252 utterances; `< 15 ms` p95 on 5,000 entries).
  - **Semantic Router (Neon `pgvector` WAN)**: `~333 ms` measured previously (not re-measured in this offline run).
- **Optional Cloud Paths (`unverified` live in this run due to unset keys)**:
  - Groq Whisper (`whisper-large-v3-turbo`), Gemini Flash (`gemini-2.0-flash`), or Sarvam STT/TTS (`saaras:v4` / `bulbul`): adds external API cost + ~300–900 ms network latency per call.

---

## 10. Top 10 Gaps Ranked by Effort vs. Demo Impact

| Rank | Gap | Effort | Demo Impact |
|---:|---|---|---|
| 1 | Configure `GEMINI_API_KEY` / `GROQ_API_KEY` & run live `k=8` planner + `LLM_ASR_SELECT` evals | Low | High |
| 2 | Collect `>=300` real-audio utterances across `>=5` speakers & run `label_recordings.py --split` | Medium | High |
| 3 | Connect & verify live Swiggy MCP OAuth (`tools/list` + live search/cart) in staging | Low–Med | High |
| 4 | Surface planner `trace_id` + policy tier badge (`T0`/`T1`/`T2`) in a collapsible UI inspector for judges | Low | High |
| 5 | Run Playwright UI spec (`frontend/tests/asr-ui.spec.ts`) in CI/local headless browser | Low | Medium |
| 6 | Fix the remaining `dev` `template-shift` clean false-edit (`1/10`) and `"bundi raita"` threshold | Low | Medium |
| 7 | Add automated session/OTP retention cleanup job (`expires_at` / stale sessions) | Low | Medium |
| 8 | Download Svarah / LAHAJA / HingCoS (after accepting terms) and run `do_no_harm.py` | Medium | Medium |
| 9 | Run full Neon-backed `test_nlu_accuracy.py` + `test_dabba.py` suite against live `DATABASE_URL` | Low | Medium |
| 10 | Accessibility audit (modal focus trap, `cream/65` contrast ratio, screen-reader landmarks) | Medium | Low–Med |
