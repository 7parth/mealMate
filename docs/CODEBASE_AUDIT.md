# MealMate AI — Codebase Audit

## Section 1 — File Tree

### `backend/app/`
- `backend/app/__init__.py` — Package marker for `app`.
- `backend/app/config.py` — Pydantic `Settings` configuration loader reading `.env` and environment variables.
- `backend/app/main.py` — FastAPI entry point mounting routers under `/` and `/api`, CORS middleware, `/health`, 4-minute keepalive loop, and SPA static serving.
- `backend/app/agent/__init__.py` — Package marker for `app.agent`.
- `backend/app/agent/eval_set.json` — Held-out 546-utterance multilingual evaluation dataset for semantic router accuracy gates.
- `backend/app/agent/graph.py` — Agent turn orchestration (`default_state`, `run_turn`, deterministic safety bypasses, 3-tier confidence routing, and `node_dabba_*` handlers).
- `backend/app/agent/llm.py` — Slot extraction (`extract_slots`), optional LLM provider routing (`_resolve_llm_provider`), and Dabba slot helpers (`extract_invite_code`, `match_drop_point`, `extract_vote_item`).
- `backend/app/agent/nodes.py` — Food-order conversation nodes (`node_search`, `node_add_to_cart`, `node_confirm`, etc.) and `assert_no_fee_language` NLG guard.
- `backend/app/agent/semantic_nlu.py` — Legacy FastEmbed semantic matcher fallback.
- `backend/app/agent/semantic_router.py` — `SemanticRouter` embedding queries with FastEmbed and routing via `VectorStoreBase.search_similar`.
- `backend/app/agent/state.py` — `ConversationState`, `CartItemState`, and `GroupMemberState` TypedDict definitions.
- `backend/app/agent/test_agent.py` — Food-order agent integration tests against `SessionLocal`.
- `backend/app/agent/test_bugfixes.py` — Regression tests for food-order conversation fixes.
- `backend/app/agent/test_dabba.py` — Campus Dabba unit, flow, safety, and menu-voting tests.
- `backend/app/agent/test_hindi_run_fixes.py` — Regression tests for Hindi/Hinglish NLU and response behavior.
- `backend/app/agent/test_lexicon_and_fixes.py` — Unit tests for slot lexicons and normalization fixes.
- `backend/app/agent/test_multilingual_location.py` — Tests for multilingual address/location extraction.
- `backend/app/agent/test_multilingual_nlu.py` — Unit tests for Groq/Sarvam JSON NLU, grounded verbalizer, and FastEmbed fallback.
- `backend/app/agent/test_nlu_accuracy.py` — Semantic router unit tests, latency benchmark, and live Neon accuracy gates.
- `backend/app/agent/test_session_flow.py` — Multi-turn session state flow tests.
- `backend/app/agent/test_step6.py` — End-to-end step-6 food-order tests.
- `backend/app/api/__init__.py` — Package marker for `app.api`.
- `backend/app/api/chat.py` — `POST /chat` endpoint rehydrating `ConversationSession`, calling `run_turn`, and returning `ChatResponse`.
- `backend/app/api/dabba.py` — FastAPI `/dabba/*` router (14 endpoints for plans, subscriptions, credits, menu, voting, drop points, squads).
- `backend/app/api/orders.py` — `GET /orders` and `GET /orders/{order_id}` demo order history endpoints.
- `backend/app/api/sarvam.py` — `POST /sarvam/transcribe` (Saaras v4 STT) and `POST /sarvam/speak` (Bulbul v4 Flash TTS with in-memory cache).
- `backend/app/api/sessions.py` — `POST /sessions`, `GET /sessions/{session_id}`, and `DELETE /sessions/{session_id}` endpoints.
- `backend/app/api/swiggy_mcp.py` — `/swiggy-mcp/*` OAuth 2.1 + search/cart proxy endpoints.
- `backend/app/db/__init__.py` — Package marker for `app.db`.
- `backend/app/db/dabba_repo.py` — Neon Postgres `psycopg_pool` repository for all Campus Dabba tables.
- `backend/app/db/models.py` — SQLAlchemy ORM models (`Restaurant`, `Dish`, `PlatformListing`, `ConversationSession`, `CartItem`, `DemoOrder`).
- `backend/app/db/seed_dabba.py` — Idempotent seeder running `002_dabba.sql` and populating 6 kitchens, 6 drop points, and 6 meal plans.
- `backend/app/db/session.py` — SQLAlchemy engine, `SessionLocal`, and `get_db()` dependency.
- `backend/app/db/vector_store.py` — `NeonVectorStore` (`pgvector` + `ConnectionPool`), `_resolve_database_url()`, and `seed_exemplars()`.
- `backend/app/db/vector_store_base.py` — Abstract `VectorStoreBase` interface.
- `backend/app/lang/__init__.py` — Language helper exports and `reply_text`.
- `backend/app/lang/en.py` — English slot lexicons and reply templates.
- `backend/app/lang/exemplars.json` — 612-row multilingual exemplar bank across 23 intents and 5 languages.
- `backend/app/lang/hi.py` — Hindi slot lexicons and reply templates.
- `backend/app/lang/hinglish.py` — Hinglish slot lexicons.
- `backend/app/lang/mr.py` — Marathi slot lexicons and reply templates.
- `backend/app/lang/normalize.py` — `normalize_code_mixed()` phrase-level Hinglish/Marathlish verb-frame normalizer.
- `backend/app/mcp/__init__.py` — Package marker for `app.mcp`.
- `backend/app/mcp/address_flow.py` — Swiggy MCP saved-address matching and checkout read-back state machine.
- `backend/app/mcp/swiggy_client.py` — Swiggy MCP OAuth 2.1 PKCE + Streamable HTTP client with `ALLOWED_FOOD_TOOLS`.
- `backend/app/mcp/test_mcp_addresses.py` — Unit tests for Swiggy MCP address selection and read-back behavior.
- `backend/app/pricing/__init__.py` — Package marker for `app.pricing`.
- `backend/app/pricing/engine.py` — Deterministic paise pricing (`calculate_total`, `search_and_rank`, `calculate_group_order`, `compute_total`).
- `backend/app/pricing/test_engine.py` — Unit tests for `calculate_total`, `search_and_rank`, and `calculate_group_order`.
- `backend/app/seed/__init__.py` — Package marker for `app.seed`.
- `backend/app/seed/seed.py` — Pune restaurant/dish/platform-listing seeder for SQLAlchemy tables.

### `backend/app/db/migrations/`
- `backend/app/db/migrations/001_exemplars.sql` — Creates `vector` extension, `exemplars` table, HNSW cosine index, and `language` index.
- `backend/app/db/migrations/002_dabba.sql` — Creates `campus_kitchens`, `drop_points`, `meal_plans`, `subscriptions`, `dabba_credits`, `dabba_squads`, `menu_votes`, and 2 indexes.

### `backend/scripts/`
- None (`backend/scripts/` does not exist).

### `frontend/src/`
- `frontend/src/App.tsx` — Root React Router configuration (`/`, `/assistant`).
- `frontend/src/api.ts` — Typed `fetch` client targeting `import.meta.env.VITE_API_URL || '/api'`.
- `frontend/src/i18n.ts` — `UI_STRINGS` localization dictionary for `en-IN`, `hi-IN`, and `mr-IN`.
- `frontend/src/index.css` — Tailwind CSS entry and custom theme tokens.
- `frontend/src/main.tsx` — React DOM mount entry.
- `frontend/src/types.ts` — TypeScript interfaces for food-order, Swiggy MCP, and Campus Dabba APIs.
- `frontend/src/vite-env.d.ts` — Vite client environment type declarations.
- `frontend/src/components/ComparisonCard.tsx` — Landing-page card comparing Swiggy (`₹190`) vs Zomato (`₹175`, `CHEAPEST`).
- `frontend/src/components/Header.tsx` — Landing page header navigation.
- `frontend/src/components/MobileMenu.tsx` — Mobile navigation drawer.
- `frontend/src/components/ScrollDots.tsx` — Landing page section scroll dots.
- `frontend/src/components/ScrollProgress.tsx` — Landing page scroll progress bar.
- `frontend/src/components/SectionIndicator.tsx` — Landing page active section indicator.
- `frontend/src/components/SpotlightTour.tsx` — Interactive onboarding tour overlay on `AssistantPage`.
- `frontend/src/components/burger/BurgerComposition.tsx` — Animated burger layer stack on `LandingPage`.
- `frontend/src/components/dabba/DabbaCheckoutSheet.tsx` — All-inclusive plan checkout confirmation card with opt-in `"What's included?"` breakdown.
- `frontend/src/components/dabba/DabbaCreditsWidget.tsx` — Displays Dabba credit balance (`balance_paise`), `mealsRemaining`, and `+ Top up ₹110` button.
- `frontend/src/components/dabba/DabbaDropPointPicker.tsx` — Grid picker of campus `drop_points` with delivery windows.
- `frontend/src/components/dabba/DabbaMenuWeek.tsx` — Weekly menu card with vote/unvote buttons and per-dish vote tallies.
- `frontend/src/components/dabba/DabbaModeToggle.tsx` — Header toggle between `Order Food` (`food_order`) and `Campus Dabba` (`dabba`), disabled in Live Swiggy mode.
- `frontend/src/components/dabba/DabbaPlanCards.tsx` — Renders up to 3 all-inclusive Campus Dabba meal plans.
- `frontend/src/components/dabba/DabbaSquadPanel.tsx` — Create-squad button, 6-char invite-code join form, and squad member list.
- `frontend/src/components/dabba/DabbaSubscriptionCard.tsx` — Displays active/paused subscription status, meals remaining, drop point, and pause/resume button.
- `frontend/src/pages/AssistantPage.tsx` — Main voice/text assistant UI handling Web Speech API, Sarvam STT/TTS, food ordering, Live Swiggy MCP, and Campus Dabba mode.
- `frontend/src/pages/LandingPage.tsx` — GSAP scroll-driven marketing landing page.
- `frontend/src/store/useMealMateStore.ts` — Zustand stores (`usePrefsStore` with `localStorage` persistence and `useCartStore` with `zundo` temporal undo).
- `frontend/src/utils/liveMcpHelper.ts` — Client-side language/budget/dish/ordinal helpers for Live Swiggy MCP mode.

### `docs/` and Project Root
- `docs/DABBA_IMPLEMENTATION.md` — Architecture and design documentation for Campus Dabba.
- `docs/NLU_OPTIMIZATION.md` — Architecture and benchmark documentation for the SemanticRouter migration.
- `.dockerignore`, `.env`, `.env.example`, `.gitignore`, `AGENTS.md`, `ANTIGRAVITY-SETUP.md`, `docker-compose.yml`, `Dockerfile`, `FRONTEND_PROMPT.md`, `LANDING_PROMPT (1).md`, `README.md`, `WHAT_WE_BUILT.md`.
- Note: `requirements.txt` is at `backend/requirements.txt`, and `package.json` is at `frontend/package.json` (neither exists at the project root).

---

## Section 2 — Database Schema (current state)

**Live Neon query status:** UNCERTAIN — live `SELECT COUNT(*)` and `information_schema` inspection failed with `psycopg.OperationalError: failed to resolve host 'ep-floral-forest-bdnuczmd-pooler.c-8.us-east-2.aws.neon.tech': [Errno 11001] getaddrinfo failed`. All definitions below are traced directly from `backend/app/db/migrations/*.sql` and `backend/app/db/models.py`.

### Tables from `backend/app/db/migrations/001_exemplars.sql`
1. **`exemplars`** (`001_exemplars.sql:5-13`) — Live row count: UNCERTAIN (Neon unreachable).
   - Columns: `id` (`BIGSERIAL`, `PRIMARY KEY`), `text` (`TEXT`, `NOT NULL`), `intent` (`TEXT`, `NOT NULL`), `language` (`TEXT`, `NOT NULL`), `embedding` (`VECTOR(384)`, `NOT NULL`), `created_at` (`TIMESTAMPTZ`, `DEFAULT NOW()`).
   - Constraints: `CONSTRAINT exemplars_text_intent_uniq UNIQUE (text, intent)`.
   - Indexes: `exemplars_embedding_hnsw` (`USING hnsw (embedding vector_cosine_ops)`), `exemplars_language_idx` (`ON exemplars (language)`).

### Tables from `backend/app/db/migrations/002_dabba.sql`
2. **`campus_kitchens`** (`002_dabba.sql:3-9`) — Live row count: UNCERTAIN.
   - Columns: `id` (`TEXT`, `PRIMARY KEY`), `name` (`TEXT`, `NOT NULL`), `campus_zone` (`TEXT`, `NOT NULL`), `hygiene_badge` (`TEXT`, `NOT NULL`, `CHECK (hygiene_badge IN ('verified', 'pending'))`), `active` (`BOOLEAN`, `NOT NULL`, `DEFAULT TRUE`).
3. **`drop_points`** (`002_dabba.sql:11-17`) — Live row count: UNCERTAIN.
   - Columns: `id` (`TEXT`, `PRIMARY KEY`), `campus_zone` (`TEXT`, `NOT NULL`), `label` (`TEXT`, `NOT NULL`), `delivery_window_start` (`TIME`, `NOT NULL`), `delivery_window_end` (`TIME`, `NOT NULL`).
4. **`meal_plans`** (`002_dabba.sql:19-27`) — Live row count: UNCERTAIN.
   - Columns: `id` (`TEXT`, `PRIMARY KEY`), `kitchen_id` (`TEXT`, `NOT NULL`, `REFERENCES campus_kitchens(id)`), `meal_type` (`TEXT`, `NOT NULL`, `CHECK (meal_type IN ('lunch', 'dinner'))`), `price_per_meal_paise` (`INTEGER`, `NOT NULL`), `days_per_week` (`INTEGER`, `NOT NULL`, `CHECK (days_per_week BETWEEN 1 AND 7)`), `menu_json` (`JSONB`, `NOT NULL`), `all_inclusive` (`BOOLEAN`, `NOT NULL`, `DEFAULT TRUE`).
5. **`subscriptions`** (`002_dabba.sql:29-40`) — Live row count: UNCERTAIN.
   - Columns: `id` (`TEXT`, `PRIMARY KEY`), `session_id` (`TEXT`, `NOT NULL`), `plan_id` (`TEXT`, `NOT NULL`, `REFERENCES meal_plans(id)`), `drop_point_id` (`TEXT`, `NOT NULL`, `REFERENCES drop_points(id)`), `start_date` (`DATE`, `NOT NULL`), `end_date` (`DATE`, `NOT NULL`), `meals_remaining` (`INTEGER`, `NOT NULL`), `status` (`TEXT`, `NOT NULL`, `CHECK (status IN ('active', 'paused', 'cancelled'))`), `squad_id` (`TEXT`, nullable), `created_at` (`TIMESTAMPTZ`, `DEFAULT NOW()`).
   - Indexes: `subscriptions_session_idx` (`ON subscriptions (session_id)`).
6. **`dabba_credits`** (`002_dabba.sql:42-47`) — Live row count: UNCERTAIN.
   - Columns: `session_id` (`TEXT`, `PRIMARY KEY`), `balance_paise` (`INTEGER`, `NOT NULL`, `DEFAULT 0`), `meals_remaining` (`INTEGER`, `NOT NULL`, `DEFAULT 0`), `updated_at` (`TIMESTAMPTZ`, `DEFAULT NOW()`).
7. **`dabba_squads`** (`002_dabba.sql:49-55`) — Live row count: UNCERTAIN.
   - Columns: `id` (`TEXT`, `PRIMARY KEY`), `invite_code` (`TEXT`, `UNIQUE NOT NULL`), `drop_point_id` (`TEXT`, `NOT NULL`, `REFERENCES drop_points(id)`), `member_session_ids` (`JSONB`, `NOT NULL`, `DEFAULT '[]'::jsonb`), `created_at` (`TIMESTAMPTZ`, `DEFAULT NOW()`).
8. **`menu_votes`** (`002_dabba.sql:57-65`) — Live row count: UNCERTAIN.
   - Columns: `id` (`BIGSERIAL`, `PRIMARY KEY`), `session_id` (`TEXT`, `NOT NULL`), `plan_id` (`TEXT`, `NOT NULL`, `REFERENCES meal_plans(id)`), `week_start` (`DATE`, `NOT NULL`), `item_key` (`TEXT`, `NOT NULL`), `created_at` (`TIMESTAMPTZ`, `DEFAULT NOW()`).
   - Constraints: `UNIQUE (session_id, plan_id, week_start, item_key)`.
   - Indexes: `menu_votes_plan_week_idx` (`ON menu_votes (plan_id, week_start)`).

### Tables referenced in SQLAlchemy (`backend/app/db/models.py`) — NOT in `backend/app/db/migrations/`
These 6 tables are created via SQLAlchemy (`Base.metadata.create_all`) rather than `.sql` migration files:
- `restaurants` (`models.py:62-75`): `id`, `name`, `cuisine`, `rating_tenths`, `locality`, `created_at`.
- `dishes` (`models.py:84-102`): `id`, `restaurant_id` (FK `restaurants.id`), `name`, `description`, `diet_type`, `spice_level`, `base_price_paise`, `is_available`.
- `platform_listings` (`models.py:108-137`): `id`, `dish_id` (FK `dishes.id`), `platform`, `item_price_paise`, `delivery_fee_paise`, `platform_fee_paise`, `packaging_fee_paise`, `tax_paise`, `coupon_discount_paise`, `delivery_time_minutes`, `is_available`, `UNIQUE (dish_id, platform)`.
- `conversation_sessions` (`models.py:142-163`): `id` (`String(64)`, PK), `status` (`Enum(SessionStatus)`), `language` (`String(10)`), `created_at`, `updated_at`, `state_json` (`Text`, nullable).
- `cart_items` (`models.py:168-183`): `id`, `session_id` (FK `conversation_sessions.id`), `listing_id` (FK `platform_listings.id`), `quantity`, `person_name`.
- `demo_orders` (`models.py:188-212`): `id`, `session_id` (FK `conversation_sessions.id`), `platform`, `delivery_address`, `items_total_paise`, `delivery_fee_paise`, `platform_fee_paise`, `packaging_fee_paise`, `tax_paise`, `discount_paise`, `grand_total_paise`, `status`, `created_at`.

---

## Section 3 — Backend API Surface

Every router below is mounted twice in `backend/app/main.py`: directly at `/` (`lines 73-83`) and under `/api` (`lines 87-101`).

| Method | Path (also `/api/...`) | Handler function | Request body shape | Response shape | Auth required? | Touches `session_id`? |
|---|---|---|---|---|---|---|
| GET | `/health` | `health` / `api_health` (`main.py:81,96`) | None | `{"status": "ok", "llm_provider": str}` | No | No |
| POST | `/sessions` | `create_session` (`sessions.py:30`) | `{language: str = "en-IN"}` | `SessionResponse {session_id, language, status}` | No | Yes (generates UUID) |
| GET | `/sessions/{session_id}` | `get_session` (`sessions.py:54`) | None | `SessionResponse {session_id, language, status}` | No | Yes (path param) |
| DELETE | `/sessions/{session_id}` | `cancel_session` (`sessions.py:69`) | None | `{"cancelled": true}` | No | Yes (path param) |
| POST | `/chat` | `chat_turn` (`chat.py:55`) | `ChatRequest {session_id?, message, language?, simulate_platform_down?, lat?, lng?}` | `ChatResponse {session_id, lang, response_text, search_results, cart, pending_confirmation, order_placed, order_id, state_snapshot}` | No | Yes (body or auto-creates UUID) |
| GET | `/orders/{order_id}` | `get_order` (`orders.py:49`) | None | `OrderOut {id, session_id, platform, delivery_address, ...rupees, status}` | No | Yes (returns `session_id`) |
| GET | `/orders` | `list_orders` (`orders.py:57`) | Query `session_id?` | `list[OrderOut]` | No | Yes (optional filter) |
| POST | `/sarvam/transcribe` | `transcribe` (`sarvam.py:55`) | Multipart `file`, `language_code?` | `TranscribeResponse {transcript, language_code}` | `SARVAM_API_KEY` | No |
| POST | `/sarvam/speak` | `speak` (`sarvam.py:106`) | `SpeakRequest {text, language_code, speaker?, pace}` | `audio/wav` bytes | `SARVAM_API_KEY` | No |
| GET | `/swiggy-mcp/status` | `mcp_status` (`swiggy_mcp.py:56`) | None | `{"connected": bool}` | No | No |
| GET | `/swiggy-mcp/auth/start` | `auth_start` (`swiggy_mcp.py:61`) | Query `redirect_uri` | `{"authorize_url": str, "state": str}` | No | No |
| GET | `/swiggy-mcp/auth/callback` | `auth_callback` (`swiggy_mcp.py:74`) | Query `code`, `state` | `HTMLResponse` | OAuth code | No |
| POST | `/swiggy-mcp/auth/logout` | `auth_logout` (`swiggy_mcp.py:102`) | None | `{"connected": false}` | No | No |
| GET | `/swiggy-mcp/addresses` | `list_addresses` (`swiggy_mcp.py:109`) | Query `page=1`, `session_id="default"` | Swiggy MCP addresses JSON | Swiggy OAuth | Yes (`_mcp_address_sessions[session_id]`) |
| POST | `/swiggy-mcp/addresses/select` | `select_live_address` (`swiggy_mcp.py:125`) | `SelectAddressRequest {address_id, session_id="default"}` | Swiggy MCP select result | Swiggy OAuth | Yes (`body.session_id`) |
| POST | `/swiggy-mcp/addresses/match` | `match_live_address` (`swiggy_mcp.py:144`) | `MatchAddressRequest {query, session_id="default", lang, last_query?, previous_cart?}` | Address match / cart dict | Swiggy OAuth | Yes (`body.session_id`) |
| POST | `/swiggy-mcp/search` | `search_live_menu` (`swiggy_mcp.py:167`) | `SearchMenuRequest {query, address_id, restaurant_id?, veg_only?}` | Swiggy MCP search JSON | Swiggy OAuth | No |
| POST | `/swiggy-mcp/cart/add` | `add_live_cart_item` (`swiggy_mcp.py:182`) | `AddToCartRequest {restaurant_id, restaurant_name, address_id, menu_item_id, quantity=1}` | Swiggy MCP cart JSON | Swiggy OAuth | No |
| GET | `/swiggy-mcp/cart` | `get_live_cart` (`swiggy_mcp.py:202`) | Query `address_id`, `restaurant_name?` | Swiggy MCP cart JSON | Swiggy OAuth | No |
| POST | `/swiggy-mcp/cart/flush` | `flush_live_cart` (`swiggy_mcp.py:218`) | None | Swiggy MCP flush JSON | Swiggy OAuth | No |
| GET | `/dabba/availability` | `dabba_availability` (`dabba.py:52`) | None | `{"demo": true, "live_mcp": false}` | No | No |
| GET | `/dabba/plans` | `get_dabba_plans` (`dabba.py:57`) | Query `campus_zone?` | `{"plans": list[dict]}` | No | No |
| POST | `/dabba/subscribe` | `subscribe_dabba` (`dabba.py:62`) | `SubscribeRequest {session_id, plan_id, drop_point_id}` | Subscription dict | No | Yes (`body.session_id`) |
| GET | `/dabba/subscription` | `get_dabba_subscription` (`dabba.py:70`) | Query `session_id` | `{"subscription": dict \| null}` | No | Yes (`session_id` query) |
| POST | `/dabba/subscription/pause` | `pause_dabba_subscription` (`dabba.py:75`) | `PauseRequest {session_id}` | `{subscription_id, status, meals_remaining}` | No | Yes (`body.session_id`) |
| GET | `/dabba/credits` | `get_dabba_credits` (`dabba.py:83`) | Query `session_id` | `{session_id, balance_paise, meals_remaining}` | No | Yes (`session_id` query) |
| POST | `/dabba/credits/topup` | `topup_dabba_credits` (`dabba.py:88`) | `TopupRequest {session_id, amount_paise}` | `{session_id, balance_paise, meals_remaining}` | No | Yes (`body.session_id`) |
| GET | `/dabba/menu` | `get_dabba_menu` (`dabba.py:96`) | Query `plan_id`, `week_start?`, `session_id?` | `{plan_id, week_start, menu, tallies, user_votes}` | No | Yes (optional `session_id`) |
| POST | `/dabba/vote` | `vote_dabba_menu` (`dabba.py:108`) | `VoteRequest {session_id, plan_id, week_start?, item_key}` | `{plan_id, week_start, item_key, action, tallies, user_votes}` | No | Yes (`body.session_id`) |
| GET | `/dabba/drop-points` | `get_dabba_drop_points` (`dabba.py:113`) | Query `campus_zone?` | `{"drop_points": list[dict]}` | No | No |
| POST | `/dabba/drop-point/select` | `select_dabba_drop_point` (`dabba.py:118`) | `SelectDropPointRequest {session_id, drop_point_id}` | `{session_id, drop_point}` | No | Yes (`body.session_id`) |
| POST | `/dabba/squad/create` | `create_dabba_squad` (`dabba.py:126`) | `CreateSquadRequest {session_id, drop_point_id}` | `{squad_id, invite_code, drop_point_id, members}` | No | Yes (`body.session_id`) |
| POST | `/dabba/squad/join` | `join_dabba_squad` (`dabba.py:131`) | `JoinSquadRequest {session_id, invite_code}` | `{squad_id, invite_code, drop_point_id, members}` | No | Yes (`body.session_id`) |
| GET | `/dabba/squad` | `get_dabba_squad` (`dabba.py:139`) | Query `session_id` | `{"squad": dict \| null}` | No | Yes (`session_id` query) |

- **Dead endpoints (routes not in `main.py`):** None found — all 6 `APIRouter` modules under `backend/app/api/` (`sessions`, `chat`, `orders`, `sarvam`, `swiggy_mcp`, `dabba`) are included in `main.py`.

---

## Section 4 — Session Management (current state)

1. **Where `session_id` is generated:**
   - `backend/app/api/sessions.py:35` in `create_session()`: `session_id = str(uuid.uuid4())`.
   - `backend/app/api/chat.py:63` in `chat_turn()`: `sid = str(uuid.uuid4())` (when `body.session_id` is omitted).
   - `backend/app/agent/graph.py:71` in `default_state()`: `session_id=session_id or str(uuid.uuid4())`.
2. **Where `session_id` is stored on the frontend:**
   - React component state only in `frontend/src/pages/AssistantPage.tsx:185`: `const [sessionId, setSessionId] = useState<string | null>(null);`.
   - It is **not** persisted to `localStorage`, Zustand (`usePrefsStore` / `useCartStore`), cookies, or URL query parameters; every page reload or language change creates a brand-new `sessionId`.
3. **How `session_id` is sent to the backend:**
   - **JSON body (`session_id`):** `sendChatTurn` (`frontend/src/api.ts:55`), `selectSwiggyMcpAddress` (`api.ts:115`), `matchSwiggyMcpAddress` (`api.ts:138`), `subscribeDabba` (`api.ts:197`), `pauseDabbaSubscription` (`api.ts:226`), `topupDabbaCredits` (`api.ts:242`), `voteDabbaMenu` (`api.ts:264`), `selectDabbaDropPoint` (`api.ts:295`), `createDabbaSquad` (`api.ts:305`), `joinDabbaSquad` (`api.ts:312`). Received via Pydantic `body.session_id` in `chat.py`, `swiggy_mcp.py`, and `dabba.py`.
   - **Query parameter (`session_id`):** `getSwiggyMcpAddresses` (`api.ts:105`), `getDabbaSubscription` (`api.ts:218`), `getDabbaCredits` (`api.ts:233`), `getDabbaMenu` (`api.ts:259`), `getDabbaSquad` (`api.ts:317`). Received via `Query(...)` / query args in `swiggy_mcp.py`, `dabba.py`, and `orders.py`.
   - **URL path parameter (`/{session_id}`):** `GET /sessions/{session_id}` (`sessions.py:54`) and `DELETE /sessions/{session_id}` (`sessions.py:69`).
4. **What happens when the app loads with no `session_id`:**
   - `AssistantPage.tsx:479-531` runs `init()` on mount and on `language` change: calls `getHealth()`, then `createSession(language)` (`POST /api/sessions`), sets `setSessionId(session.session_id)`, sets the welcome message, calls `clearCartState()`, and resets `setOrderId(null)`.
5. **What happens when the app loads with a `session_id` the backend does not recognize:**
   - `GET /sessions/{session_id}` (`sessions.py:60-61`): raises HTTP `404` `"Session not found"`.
   - `POST /chat` (`chat.py:75-77`): `db.get(ConversationSession, sid)` returns `None` and raises HTTP `404` `"Session not found"`.
   - `GET /dabba/*` & `POST /dabba/*`: do **not** validate `session_id` against `conversation_sessions` — `get_subscription`, `get_credits`, `get_squad` return `null`/`0` and `subscribe`/`topup`/`vote`/`create_squad`/`join_squad` accept any arbitrary `session_id` string.
6. **Existing concept of user, account, phone, email, or identity beyond `session_id`:**
   - None in the database or app auth layer. Only Swiggy OAuth (`backend/app/mcp/swiggy_client.py` + `backend/app/api/swiggy_mcp.py:61-106`) connects an external Swiggy account via OAuth 2.1 PKCE for live address/search/cart preview. `GroupMemberState` (`state.py:31-35`) and `CartItem` (`models.py:180`) have an optional `person_name` string for group-order item attribution.
7. **Every table with a `session_id` column:**
   - `subscriptions` (`002_dabba.sql:31`): `session_id TEXT NOT NULL,`
   - `dabba_credits` (`002_dabba.sql:43`): `session_id TEXT PRIMARY KEY,`
   - `menu_votes` (`002_dabba.sql:59`): `session_id TEXT NOT NULL,`
   - `dabba_squads` (`002_dabba.sql:53`): stores `member_session_ids JSONB NOT NULL DEFAULT '[]'::jsonb` (array of `session_id` strings).
   - `cart_items` (`models.py:172-174`): `session_id: Mapped[str] = mapped_column(ForeignKey("conversation_sessions.id", ondelete="CASCADE"), nullable=False)`
   - `demo_orders` (`models.py:192-194`): `session_id: Mapped[str] = mapped_column(ForeignKey("conversation_sessions.id"), nullable=False)`
   - (`conversation_sessions.id` in `models.py:145` is `id: Mapped[str] = mapped_column(String(64), primary_key=True)`.)
8. **Backend functions that read or write `session_id`:**
   - `sessions.py:31` `create_session` — generates UUID `session_id`, inserts `ConversationSession`.
   - `sessions.py:55` `get_session` — looks up `ConversationSession` by `session_id`.
   - `sessions.py:70` `cancel_session` — marks `ConversationSession.status = cancelled`.
   - `chat.py:56` `chat_turn` — creates a `ConversationSession` if `session_id` is omitted, otherwise loads and updates `state_json` for `session_id`.
   - `orders.py:58` `list_orders` — optionally filters `DemoOrder.session_id == session_id`.
   - `swiggy_mcp.py:110` `list_addresses`, `:126` `select_live_address`, `:145` `match_live_address` — key in-memory `_mcp_address_sessions[session_id]`.
   - `graph.py:69` `default_state` — initializes `state["session_id"]`.
   - `graph.py:246,297,309,310,337,359` (`node_dabba_subscribe_confirm`, `node_dabba_vote`, `node_dabba_credits`, `node_dabba_drop_point`, `node_dabba_squad`) — passes `state["session_id"]` to `dabba_repo`.
   - `nodes.py:88,576` (`node_parse_intent`, `node_confirm`) — passes `state["session_id"]` to `ConversationContext` and writes `DemoOrder(session_id=state["session_id"], ...)`.
   - `dabba_repo.py:127` `create_subscription`, `:209` `get_subscription`, `:248` `pause_subscription`, `:266` `get_credits`, `:277` `topup_credits`, `:327` `get_menu`, `:349` `cast_vote`, `:413` `select_drop_point`, `:444` `create_squad`, `:466` `join_squad`, `:495` `get_squad` — read/write Dabba rows scoped by `session_id`.

---

## Section 5 — Frontend State (Zustand + persistence)

1. **Full interfaces in `frontend/src/store/useMealMateStore.ts`:**
   - `PrefsState` (`lines 17-41`):
     ```ts
     interface PrefsState {
       language: AppLanguage;
       usualAddress: string | null;
       savedAddresses: SavedAddress[];
       vegOnly: boolean;
       jain: boolean;
       noOnionGarlic: boolean;
       defaultBudget: number | null;
       speechRate: number;
       mode: MealMateMode;
       dabbaState: DabbaState;
       favourites: FavouriteOrder[];
       setLanguage: (language: AppLanguage) => void;
       setUsualAddress: (address: string | null) => void;
       addSavedAddress: (label: string, note?: string) => void;
       toggleVegOnly: () => void;
       toggleJain: () => void;
       toggleNoOnionGarlic: () => void;
       setDefaultBudget: (budget: number | null) => void;
       setSpeechRate: (rate: number) => void;
       setMode: (mode: MealMateMode) => void;
       toggleMode: () => void;
       setDabbaState: (patch: Partial<DabbaState>) => void;
       addFavourite: (fav: FavouriteOrder) => void;
     }
     ```
   - `CartSessionState` (`lines 152-162`):
     ```ts
     interface CartSessionState {
       cart: CartItem[];
       results: SearchResultItem[];
       pendingConfirm: boolean;
       setCartState: (
         cart: CartItem[],
         results?: SearchResultItem[],
         pendingConfirm?: boolean
       ) => void;
       clearCartState: () => void;
     }
     ```
2. **Persisted fields & config:**
   - `usePrefsStore` persists all `PrefsState` data fields (`language`, `usualAddress`, `savedAddresses`, `vegOnly`, `jain`, `noOnionGarlic`, `defaultBudget`, `speechRate`, `mode`, `dabbaState`, `favourites`) using key `'mealmate-prefs-v1'` (`lines 138-148`):
     ```ts
     {
       name: 'mealmate-prefs-v1',
       storage: {
         getItem: (n) => {
           const v = memoryFallbackStorage.getItem(n);
           return v ? JSON.parse(v) : null;
         },
         setItem: (n, v) => memoryFallbackStorage.setItem(n, JSON.stringify(v)),
         removeItem: (n) => memoryFallbackStorage.removeItem(n),
       },
     }
     ```
   - `useCartStore` (`lines 164-179`) is wrapped in `temporal(..., { limit: 15 })` (`zundo`) and is **not** persisted to `localStorage`.
3. **`AssistantPage.tsx` mount-time logic:**
   - `lines 439-443`: Calls `getDabbaAvailability()` (`GET /api/dabba/availability`) to set `dabbaLiveMcpSupported`.
   - `lines 445-449`: When `mode === 'dabba'`, calls `loadDabbaData(sessionId)` (fetching `/dabba/plans`, `/dabba/drop-points`, `/dabba/menu`, and if `sessionId` is present, `/dabba/subscription`, `/dabba/credits`, `/dabba/squad`).
   - `lines 452-468`: Calls `getSwiggyMcpStatus()`, loads MCP addresses if connected, and attaches `window.addEventListener('message', ...)` for `swiggy-mcp-connected`.
   - `lines 479-531`: Resets mic/TTS state, calls `getHealth()`, calls `createSession(language)`, sets `sessionId`, sets greeting message, clears cart state, and resets `orderId`.
4. **Components under `frontend/src/components/dabba/`:**
   - `DabbaCheckoutSheet.tsx` — Displays the selected plan's all-inclusive total, drop point, and an opt-in `"What's included?"` breakdown toggle before subscribing.
   - `DabbaCreditsWidget.tsx` — Displays `balance_paise` in rupees, `mealsRemaining`, and a `+ Top up ₹110` button.
   - `DabbaDropPointPicker.tsx` — Renders selectable campus drop-point cards with delivery time windows.
   - `DabbaMenuWeek.tsx` — Renders weekly menu dishes by day with vote/unvote toggle buttons and tallies.
   - `DabbaModeToggle.tsx` — Header pill switching between `Order Food` and `Campus Dabba`, disabled with a badge in Live Swiggy mode.
   - `DabbaPlanCards.tsx` — Lists up to 3 Campus Dabba plans with verified-kitchen badge, per-meal price, and total price.
   - `DabbaSquadPanel.tsx` — Provides squad creation, 6-character invite-code joining, and member list display.
   - `DabbaSubscriptionCard.tsx` — Shows active/paused subscription status, meals remaining, drop point, and pause/resume toggle.
5. **Pages under `frontend/src/pages/`:**
   - `frontend/src/pages/LandingPage.tsx`
   - `frontend/src/pages/AssistantPage.tsx`

---

## Section 6 — Zomato Comparison Feature (find everything)

1. **Every file containing `zomato` (case-insensitive):**
   - `backend/app/db/models.py:45`: `zomato = "zomato"` (in `class Platform(str, enum.Enum)`).
   - `backend/app/seed/seed.py:44-49, 67, 78, 89, 120, 131, 151, 162, 173, 184, 195, 215, 226, 237, 248, 259, 279, 290, 301, 312, 323, 343, 354, 365, 376, 387, 407, 418, 429, 440, 451, 471, 482, 493, 504, 515, 535, 546, 557, 568, 579`: seeds `"zomato"` `PlatformListing` rows for all dishes.
   - `backend/app/api/sarvam.py:83`: `"Swiggy", "Zomato", "MealMate",` (in STT `keyterms` list).
   - `backend/app/agent/test_agent.py:112`: `assert "Swiggy" in resp or "Zomato" in resp`.
   - `backend/app/agent/test_agent.py:255` & `backend/app/agent/test_step6.py:203`: `state["down_platforms"] = ["swiggy", "zomato"]`.
   - `backend/app/pricing/test_engine.py:196, 198, 200, 202, 215, 292, 444, 446`: `Platform.zomato` pricing and group-order tests.
   - `frontend/src/components/ComparisonCard.tsx:24`: `ZOMATO` label in landing page preview card.
2. **Every file containing `comparison` / `compare` / `vs` (excluding trivial matches):**
   - `frontend/src/components/ComparisonCard.tsx:1,5`: `ComparisonCardProps` / `export default function ComparisonCard(...)` — static landing page card comparing Swiggy vs Zomato prices.
   - `frontend/src/pages/LandingPage.tsx:10`: `import ComparisonCard from '../components/ComparisonCard';`, `:91`: `gsap.set('.comparison-panel', ...)`, `:154`: `.to('.comparison-panel', ...)`, `:266`: `"MealMate compares the final price across delivery platforms before you decide."`, `:328-330` & `:350`: renders `<ComparisonCard />`.
   - `frontend/src/i18n.ts:272`: `title: '4. Simulated vs Live Swiggy MCP',` (tour step title).
   - `frontend/src/pages/AssistantPage.tsx:1970,2088`: JSX comments (`Simulated vs Live Swiggy MCP`, `Dabba vs Live MCP vs Simulated`).
   - `docs/DABBA_IMPLEMENTATION.md:56`: `## 3. Mode Branch vs. Two Apps`.
3. **Frontend components displaying side-by-side comparison:**
   - `frontend/src/components/ComparisonCard.tsx:14-31` (rendered on `LandingPage.tsx:330` and `LandingPage.tsx:350`):
     ```tsx
      <div className="flex items-center justify-between py-3 border-b border-charcoal/10">
        <span className="text-xs font-sans uppercase tracking-wider text-charcoal/70">
          SWIGGY
        </span>
        <span className="font-serif text-lg font-bold text-charcoal">₹190</span>
      </div>

      <div className="flex items-center justify-between py-3 bg-lettuce/10 -mx-2 px-2 rounded-xl mt-1">
        <div className="flex items-center gap-2">
          <span className="text-xs font-sans uppercase tracking-wider text-charcoal font-semibold">
            ZOMATO
          </span>
          <span className="text-[9px] font-sans bg-lettuce text-cream px-2 py-0.5 rounded-full uppercase tracking-wider font-semibold">
            CHEAPEST
          </span>
        </div>
        <span className="font-serif text-lg font-bold text-charcoal">₹175</span>
      </div>
     ```
4. **Backend endpoints returning comparison data:**
   - None found — `POST /chat` searches/ranks `PlatformListing` rows via `search_and_rank`, and no dedicated comparison endpoint exists (`backend/app/api/*.py`).
5. **i18n keys related to comparison in `frontend/src/i18n.ts`:**
   - `cheapest` (`i18n.ts:70`): `en-IN` (`line 220`): `'CHEAPEST'`, `hi-IN` (`line 395`): `'सबसे सस्ता'`, `mr-IN` (`line 570`): `'सर्वात स्वस्त'`.
   - No Zomato-specific i18n keys found (`searched frontend/src/i18n.ts with pattern compar|zomato`).
6. **Tests asserting comparison behavior:**
   - `backend/app/agent/test_agent.py:112`: asserts `"Swiggy" in resp or "Zomato" in resp`.
   - `backend/app/pricing/test_engine.py:200-217`: `test_zomato_hand_calculation` asserts Zomato fee math; `test_engine.py:444-456` (`test_mixed_platform_raises`) asserts `calculate_group_order` raises `ValueError` when mixing Swiggy and Zomato.
7. **Doc references in `docs/` and `README.md`:**
   - None found for `zomato` (`searched docs/*.md, README.md with pattern compar|zomato|cheapest`).

---

## Section 7 — Campus Dabba Flow (current state)

1. **Dabba node functions in `backend/app/agent/graph.py`:**
   - `node_dabba_plan_list` (`line 169`): `(state, repo=None) -> dict` — Lists up to 3 plans for `_campus_zone_from_state(state)`, sets `pending_dabba_question="select_plan"`, returns `mode="dabba"` and multilingual all-inclusive reply.
   - `node_dabba_plan_select` (`line 208`): `(state, index=0, repo=None) -> dict` — Selects plan at `index` from `shown_plans`, sets `selected_plan_id` and `pending_dabba_confirmation="subscribe"`.
   - `node_dabba_subscribe_confirm` (`line 229`): `(state, repo=None) -> dict` — Creates subscription via `dabba_repo.create_subscription`, updates `subscription_id`, `drop_point_id`, and `credits_balance_paise`.
   - `node_dabba_menu_view` (`line 266`): `(state, repo=None) -> dict` — Fetches weekly menu via `dabba_repo.get_menu` and summarizes Monday/Friday items.
   - `node_dabba_vote` (`line 287`): `(state, item_key=None, repo=None) -> dict` — Records/toggles a menu vote via `dabba_repo.cast_vote`.
   - `node_dabba_credits` (`line 305`): `(state, repo=None) -> dict` — Reads `dabba_repo.get_credits` and `get_subscription`, updates `credits_balance_paise`, and replies with remaining meals and rupee balance.
   - `node_dabba_drop_point` (`line 321`): `(state, user_text, repo=None) -> dict` — Matches `user_text` with `match_drop_point()`; if matched updates `dabba_repo.select_drop_point`, otherwise sets `pending_dabba_question="select_drop_point"`.
   - `node_dabba_squad` (`line 348`): `(state, invite_code, repo=None) -> dict` — Validates 6-char alphanumeric `invite_code`, joins squad via `dabba_repo.join_squad`, or sets `pending_dabba_question="join_squad"`.
2. **`run_turn` Dabba safety bypasses, 3-tier confidence routing, and mode gate (`graph.py:419-494, 718-741`):**
   ```python
    dabba_state = dict(state.get("dabba_state") or {})
    if dabba_state.get("pending_dabba_confirmation") == "subscribe" and _is_confirm(user_message):
        early_response = node_dabba_subscribe_confirm(state, repo=dabba_repo)
    elif dabba_state.get("pending_dabba_question") == "select_plan" and _extract_result_index(user_message) is not None:
        idx = _extract_result_index(user_message) or 0
        early_response = node_dabba_plan_select(state, index=idx, repo=dabba_repo)
    elif dabba_state.get("pending_dabba_question") == "select_drop_point":
        early_response = node_dabba_drop_point(state, user_message, repo=dabba_repo)
    elif dabba_state.get("pending_dabba_question") == "join_squad":
        from app.agent.llm import extract_invite_code
        early_response = node_dabba_squad(state, extract_invite_code(user_message), repo=dabba_repo)
   ```
   ```python
        if confidence >= 0.85:
            routed_intent = route_result["intent"]
            intent = extract_slots(user_message, routed_intent, ctx)
            allergy = intent.allergy_mentioned
        elif confidence >= 0.60:
            routed_intent = route_result["intent"]
            humanized = _humanize_intent(routed_intent, lang)
            early_response = {
                "pending_question": {
                    "type": "confirm_intent",
                    "intent": routed_intent,
                    "original_query": user_message,
                },
                ...
            }
        else:
            ...
            early_response = {
                "clarification_chips": unique_chips,
                ...
            }
   ```
   And the Dabba intent dispatch (`graph.py:711-741`) routes `switch_to_dabba`, `switch_to_food`, `subscribe_plan`, `view_menu`, `vote_menu`, `check_credits`, `set_drop_point`, and `join_squad`.
3. **Functions in `backend/app/db/dabba_repo.py`:**
   - `_get_dsn` (`line 23`) — Resolves `VECTOR_DATABASE_URL` / `NEON_DATABASE_URL` / `DATABASE_URL` with `.env` fallback.
   - `_connect` (`line 45`) — Returns a connection from module-level `psycopg_pool.ConnectionPool`.
   - `_current_week_start` (`line 58`) — Computes Monday `date` of the current week.
   - `list_plans` (`line 63`) — Queries `meal_plans` joined with `campus_kitchens` and computes locked `total_paise` + `included_components`.
   - `list_drop_points` (`line 101`) — Queries `drop_points` optionally filtered by `campus_zone`.
   - `create_subscription` (`line 127`) — Inserts `subscriptions` row and upserts `dabba_credits` in a transaction.
   - `get_subscription` (`line 209`) — Fetches the latest subscription for `session_id` joined with plan/kitchen/drop-point metadata.
   - `pause_subscription` (`line 248`) — Toggles the latest subscription's `status` between `'active'` and `'paused'`.
   - `get_credits` (`line 266`) — Reads `balance_paise` and `meals_remaining` from `dabba_credits`.
   - `topup_credits` (`line 277`) — Atomically increments `balance_paise` and `meals_remaining` in `dabba_credits`.
   - `_dish_to_item_key` (`line 297`) — Normalizes a dish label into a snake_case `item_key`.
   - `_fetch_tallies_and_user_votes` (`line 302`) — Queries vote counts and current `session_id` voted `item_key`s.
   - `get_menu` (`line 327`) — Returns `menu_json`, `tallies`, and `user_votes` for `plan_id`.
   - `cast_vote` (`line 349`) — Toggles off an existing vote (unvote) or replaces any same-day vote with the new `item_key`.
   - `select_drop_point` (`line 413`) — Validates `drop_point_id` and updates the latest subscription's `drop_point_id`.
   - `_gen_invite_code` (`line 439`) — Generates a random 6-character uppercase alphanumeric code.
   - `create_squad` (`line 444`) — Inserts a `dabba_squads` row seeded with `[session_id]`.
   - `join_squad` (`line 466`) — Appends `session_id` to `member_session_ids` for matching `invite_code` and links active subscription.
   - `get_squad` (`line 495`) — Queries `dabba_squads` where `member_session_ids @> [session_id]`.
4. **Dabba state shape (`state.py:88-89` & `graph.py:97-106`):**
   - `mode: Literal["food_order", "dabba"]` (default `"food_order"`).
   - `dabba_state`:
     ```python
     {
         "selected_plan_id": None,
         "subscription_id": None,
         "credits_balance_paise": 0,
         "drop_point_id": None,
         "squad_id": None,
         "pending_dabba_question": None,
         "pending_dabba_confirmation": None,
     }
     ```
5. **Dabba-only endpoints:** All 14 routes under `/dabba/*` in `backend/app/api/dabba.py` (listed in Section 3).
6. **`compute_total(mode="dabba")` (`backend/app/pricing/engine.py:395-427`):**
   ```python
   def compute_total(
       items: Optional[list] = None,
       mode: str = "food_order",
       plan: Optional[object] = None,
       credits_balance_paise: int = 0,
   ) -> DabbaPriceBreakdown:
       """Compute price-locked Dabba total (all_inclusive=True, zero legacy fee fields) or food_order total."""
       if mode == "dabba":
           if plan is None or not _plan_attr(plan, "all_inclusive"):
               raise ValueError("Dabba mode requires an all_inclusive meal plan")
           per_meal = int(_plan_attr(plan, "price_per_meal_paise"))
           meals = int(_plan_attr(plan, "days_per_week") or (len(items) if items else 5))
           total = per_meal * meals
           kitchen_share = (total * 72) // 100
           logistics = (total * 15) // 100
           packaging = (total * 7) // 100
           tax = total - (kitchen_share + logistics + packaging)
           return DabbaPriceBreakdown(
               total_paise=total,
               all_inclusive=True,
               food_paise=0,
               delivery_paise=0,
               platform_fee_paise=0,
               packaging_paise=0,
               tax_paise=0,
               coupon_paise=0,
               included_components={
                   "kitchen_share_paise": kitchen_share,
                   "logistics_paise": logistics,
                   "packaging_paise": packaging,
                   "tax_paise": tax,
               },
           )
   ```

---

## Section 8 — NLU Layer (current state)

1. **`backend/app/lang/exemplars.json` (total: 612):**
   - **By intent:** `search`: 15, `add_to_cart`: 15, `add_more`: 15, `double_qty`: 15, `remove_item`: 15, `remove_one`: 15, `undo`: 15, `read_cart`: 15, `confirm_order`: 15, `cancel`: 15, `set_address`: 15, `select_result`: 15, `list_options`: 15, `order_status`: 15, `vague_query`: 15, `greeting`: 15, `chitchat`: 15, `subscribe_plan`: 59, `check_credits`: 60, `view_menu`: 60, `vote_menu`: 60, `set_drop_point`: 60, `join_squad`: 58.
   - **By language:** `en`: 123, `hi`: 123, `mr`: 123, `hinglish`: 123, `marathlish`: 120.
2. **`backend/app/agent/eval_set.json` (total: 546):**
   - **By intent:** `search`: 20, `add_to_cart`: 15, `add_more`: 15, `double_qty`: 15, `remove_item`: 15, `remove_one`: 15, `undo`: 15, `read_cart`: 15, `confirm_order`: 15, `cancel`: 15, `set_address`: 15, `select_result`: 15, `list_options`: 15, `order_status`: 15, `vague_query`: 15, `greeting`: 10, `chitchat`: 10, `subscribe_plan`: 49, `check_credits`: 49, `view_menu`: 50, `vote_menu`: 50, `set_drop_point`: 49, `join_squad`: 49.
   - **By language:** `en`: 110, `hi`: 110, `mr`: 110, `hinglish`: 110, `marathlish`: 106.
3. **`SemanticRouter.route()` (`backend/app/agent/semantic_router.py:36-64`):**
   ```python
    def route(
        self,
        query: str,
        k: int = 5,
        language: Optional[str] = None,
    ) -> dict[str, Any]:
        """Embed normalized query, run KNN search, and aggregate confidence."""
        normalized = normalize_code_mixed(query)
        if not normalized:
            return {"intent": "unknown", "confidence": 0.0, "top_k": []}

        query_vec = self._embed_query(normalized)
        neighbors = self._store.search_similar(query_vec, k=k, language=language)
        if not neighbors:
            return {"intent": "unknown", "confidence": 0.0, "top_k": []}

        top_labels = [n["intent"] for n in neighbors]
        top_scores = [float(n.get("similarity", 1.0 - float(n.get("distance", 1.0)))) for n in neighbors]

        best_label = top_labels[0]
        agreement = sum(1 for lbl in top_labels if lbl == best_label) / max(1, len(top_labels))
        confidence = float(top_scores[0] * agreement)

        top_k = [(lbl, round(score, 4)) for lbl, score in zip(top_labels, top_scores)]
        return {
            "intent": best_label,
            "confidence": round(confidence, 4),
            "top_k": top_k,
        }
   ```
4. **`_resolve_database_url()` (`backend/app/db/vector_store.py:31-36`):**
   ```python
   def _resolve_database_url() -> str:
       return (
           os.environ.get("VECTOR_DATABASE_URL")
           or os.environ.get("NEON_DATABASE_URL")
           or os.environ.get("DATABASE_URL")
           or ""
       ).strip()
   ```
5. **Tests in NLU / MCP / Dabba test files:**
   - `test_nlu_accuracy.py`: `test_exemplars_and_eval_set_coverage` (counts/leakage check), `test_normalize_code_mixed_verb_frames` (verb frame normalization), `test_semantic_router_confidence_penalizes_disagreement` (confidence penalty unit test), `test_graph_three_tier_confidence_routing` (3-tier confidence thresholds), `test_vector_store_fails_fast_without_neon_database_url` (fail-fast `RuntimeError`), `test_single_query_latency` (`< 0.5s` avg), `test_nlu_accuracy_gate_against_neon` (full 546-item gate), `test_dabba_accuracy_gate_against_neon` (6 Dabba intents gate).
   - `test_multilingual_nlu.py`: `test_auto_provider_resolves_groq_when_key_set`, `test_groq_extracts_marathi_search_with_context`, `test_marathi_confirm_order_not_overwritten_by_english_guard`, `test_groq_error_falls_back_to_rule_based`, `test_sarvam_uses_official_sdk_chat_completions`, `test_natural_format_results_has_no_emojis_and_includes_total_eta`, `test_groq_verbalizer_uses_grounded_reply_and_guards_hallucinated_price`, `test_more_options_lists_other_options_instead_of_adding`, `test_bare_confirm_triggers_readback_in_both_groq_and_rule_mode`, `test_semantic_fallback_rescues_unknown_rule_utterance`, `test_semantic_matcher_graceful_when_model_unavailable`.
   - `test_mcp_addresses.py`: `test_account_with_selected_address_shows_in_cart_and_confirms_once`, `test_account_without_selected_address_exposes_account_chips`, `test_office_switches_to_account_office_and_rechecks_cart`, `test_free_text_address_is_rejected_in_live_mcp_mode`, `test_demo_mode_keeps_local_hostel_home_office_flow`.
   - `test_dabba.py`: `test_dabba_price_is_locked`, `test_dabba_nlg_rejects_fee_amounts`, `test_dabba_nlg_reassures`, `test_dabba_never_calls_place_food_order`, `test_dabba_flow_end_to_end`, `test_dabba_confirm_bypass_fires_before_router`, `test_dabba_mode_switch_preserves_state`, `test_dabba_drop_point_validation`, `test_dabba_squad_invite_code_format`, `test_dabba_menu_vote_toggle_and_one_per_day`.
6. **Accuracy thresholds in `test_nlu_accuracy.py`:**
   - `test_single_query_latency`: `elapsed < 0.5` (`line 196`).
   - `test_nlu_accuracy_gate_against_neon`: `overall > 0.85`, `marathi > 0.75`, `hinglish > 0.80` (`lines 228-230`).
   - `test_dabba_accuracy_gate_against_neon`: `overall > 0.85` (`line 278`), each Dabba intent `> 0.80` (`line 280`).
7. **Confidence aggregation logic (`semantic_router.py:55-57`):**
   ```python
   best_label = top_labels[0]
   agreement = sum(1 for lbl in top_labels if lbl == best_label) / max(1, len(top_labels))
   confidence = float(top_scores[0] * agreement)
   ```

---

## Section 9 — Configuration and Environment

1. **`.env.example` in full:**
   ```dotenv
   # ── Database (Neon Serverless Postgres + pgvector) ────────────────────────────
   # Primary Postgres connection string used by the app, Campus Dabba, and SemanticRouter.
   DATABASE_URL=postgresql://user:password@ep-xxx-pooler.region.aws.neon.tech/neondb?sslmode=require
   # Optional overrides; DATABASE_URL is used if these are unset.
   # NEON_DATABASE_URL=
   # VECTOR_DATABASE_URL=

   # ── Sarvam AI ─────────────────────────────────────────────────────────────────
   SARVAM_API_KEY=

   # ── LLM (optional — leave blank for keyless semantic router + deterministic slots)
   # Supported providers: auto | groq | openai | anthropic | gemini | sarvam | none
   LLM_PROVIDER=auto
   GROQ_API_KEY=
   OPENAI_API_KEY=
   ANTHROPIC_API_KEY=
   GEMINI_API_KEY=

   # ── App ───────────────────────────────────────────────────────────────────────
   BACKEND_PORT=8000
   FRONTEND_PORT=3000
   SECRET_KEY=change-this-to-a-random-string
   ```
2. **`os.getenv` / `os.environ` calls in `backend/app/`:**
   - `backend/app/db/vector_store.py:33-35`: `VECTOR_DATABASE_URL`, `NEON_DATABASE_URL`, `DATABASE_URL` — vector store DSN resolution.
   - `backend/app/db/dabba_repo.py:25-27,33-35`: `VECTOR_DATABASE_URL`, `NEON_DATABASE_URL`, `DATABASE_URL` — Campus Dabba DSN resolution.
   - `backend/app/db/seed_dabba.py:62-64`: `VECTOR_DATABASE_URL`, `NEON_DATABASE_URL`, `DATABASE_URL` — Campus Dabba seeder DSN resolution.
   - `backend/app/agent/test_nlu_accuracy.py:163-165,172-174`: `VECTOR_DATABASE_URL`, `NEON_DATABASE_URL`, `DATABASE_URL` — skips live DB tests if unset.
   - `backend/app/main.py:39`: `PYTEST_CURRENT_TEST`, `DISABLE_KEEPALIVE` — disables Neon keepalive loop during tests or when opted out.
   - All other env vars (`SARVAM_API_KEY`, `LLM_PROVIDER`, `GROQ_API_KEY`, `GROQ_MODEL`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `SECRET_KEY`, `BACKEND_PORT`, `DATABASE_URL`) are loaded via `pydantic-settings` in `backend/app/config.py:17-38`.
3. **Required vs optional to boot:**
   - **Required (fails fast on `vector_store` import if all three unset):** `DATABASE_URL` (or `NEON_DATABASE_URL` / `VECTOR_DATABASE_URL`). Note: `main.py` itself does not import `vector_store` at module load; it is lazy-loaded on first `run_turn()` via `get_semantic_router()`.
   - **Optional:** `LLM_PROVIDER`, `GROQ_API_KEY`, `GROQ_MODEL`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `SARVAM_API_KEY`, `SECRET_KEY`, `BACKEND_PORT`, `DISABLE_KEEPALIVE`.
4. **`backend/requirements.txt`:**
   - `fastapi>=0.135.0`, `uvicorn[standard]>=0.32.1`, `sqlalchemy==2.0.36`, `alembic==1.14.0`, `psycopg2-binary==2.9.10`, `pydantic>=2.10.3`, `pydantic-settings>=2.6.1`, `sarvamai>=0.1.50`, `langchain-core>=0.3`, `langgraph>=0.2`, `langchain-openai>=0.2`, `langchain-anthropic>=0.3`, `langchain-google-genai>=2.0`, `python-dotenv==1.0.1`, `httpx>=0.27.0`, `python-multipart>=0.0.9`, `mcp>=1.0.0`, `rapidfuzz>=3.9.0`, `fastembed>=0.5.0`, `psycopg[binary]>=3.2.0`, `psycopg-pool>=3.2.0`, `pgvector>=0.3.6`, `pytest==8.3.4`, `pytest-asyncio==0.24.0`.
5. **`frontend/package.json` `dependencies`:**
   - `@fontsource/inter`: `^5.1.0`, `@fontsource/playfair-display`: `^5.1.0`, `gsap`: `^3.12.5`, `lucide-react`: `^0.400.0`, `react`: `^18.3.1`, `react-dom`: `^18.3.1`, `react-router-dom`: `^6.24.1`, `zundo`: `^2.3.0`, `zustand`: `^5.1.0`.

---

## Section 10 — Test Suite Status (current, read-only)

Pure-unit tests run in this audit (`LLM_PROVIDER='none'`): **59 passed, 0 failed** (`56` across `test_nlu_accuracy.py` non-DB + `test_multilingual_nlu.py` + `test_mcp_addresses.py` + `pricing/test_engine.py` in `1.66s`; `3` pure-unit tests in `test_dabba.py` in `1.59s`).

| Test file | Test name | Type | Last known status |
|---|---|---|---|
| `app/agent/test_dabba.py` | `test_dabba_price_is_locked` | unit | PASSED (verified in this audit) |
| `app/agent/test_dabba.py` | `test_dabba_nlg_rejects_fee_amounts` | unit | PASSED (verified in this audit) |
| `app/agent/test_dabba.py` | `test_dabba_never_calls_place_food_order` | unit | PASSED (verified in this audit) |
| `app/agent/test_dabba.py` | `test_dabba_nlg_reassures` | integration | REQUIRES DATABASE_URL — not run |
| `app/agent/test_dabba.py` | `test_dabba_flow_end_to_end` | integration | REQUIRES DATABASE_URL — not run |
| `app/agent/test_dabba.py` | `test_dabba_confirm_bypass_fires_before_router` | integration | REQUIRES DATABASE_URL — not run |
| `app/agent/test_dabba.py` | `test_dabba_mode_switch_preserves_state` | integration | REQUIRES DATABASE_URL — not run |
| `app/agent/test_dabba.py` | `test_dabba_drop_point_validation` | integration | REQUIRES DATABASE_URL — not run |
| `app/agent/test_dabba.py` | `test_dabba_squad_invite_code_format` | integration | REQUIRES DATABASE_URL — not run |
| `app/agent/test_dabba.py` | `test_dabba_menu_vote_toggle_and_one_per_day` | integration | REQUIRES DATABASE_URL — not run |
| `app/agent/test_nlu_accuracy.py` | `test_exemplars_and_eval_set_coverage` | unit | PASSED (verified in this audit) |
| `app/agent/test_nlu_accuracy.py` | `test_normalize_code_mixed_verb_frames` | unit | PASSED (verified in this audit) |
| `app/agent/test_nlu_accuracy.py` | `test_semantic_router_confidence_penalizes_disagreement` | unit | PASSED (verified in this audit) |
| `app/agent/test_nlu_accuracy.py` | `test_graph_three_tier_confidence_routing` | unit | PASSED (verified in this audit) |
| `app/agent/test_nlu_accuracy.py` | `test_vector_store_fails_fast_without_neon_database_url` | unit | REQUIRES DATABASE_URL — deselected in unit run (`not neon`) |
| `app/agent/test_nlu_accuracy.py` | `test_single_query_latency` | accuracy-gate | REQUIRES DATABASE_URL — not run |
| `app/agent/test_nlu_accuracy.py` | `test_nlu_accuracy_gate_against_neon` | accuracy-gate | REQUIRES DATABASE_URL — not run |
| `app/agent/test_nlu_accuracy.py` | `test_dabba_accuracy_gate_against_neon` | accuracy-gate | REQUIRES DATABASE_URL — not run |
| `app/agent/test_multilingual_nlu.py` | All 11 tests (`TestOption1GroqJsonNlu`, `TestGroundedVerbalizer`, `TestOption2FastEmbedFallback`) | unit | PASSED (verified in this audit) |
| `app/mcp/test_mcp_addresses.py` | All 5 tests | unit | PASSED (verified in this audit) |
| `app/pricing/test_engine.py` | All 35 tests | unit | PASSED (verified in this audit) |
| `app/agent/test_agent.py`, `test_bugfixes.py`, `test_hindi_run_fixes.py`, `test_lexicon_and_fixes.py`, `test_multilingual_location.py`, `test_session_flow.py`, `test_step6.py` | Legacy food-order tests | unit / integration | Not run in this audit |

---

## Section 11 — Known Gaps and Open Questions

1. **Missing module imports:** None observed during pytest collection of `test_dabba.py`, `test_nlu_accuracy.py`, `test_multilingual_nlu.py`, `test_mcp_addresses.py`, and `pricing/test_engine.py`.
2. **Dead endpoints / missing handlers:** None found in `backend/app/main.py` or `backend/app/api/*.py`.
3. **Missing table columns vs migrations:** None found in `001_exemplars.sql` or `002_dabba.sql`. Note that SQLAlchemy tables (`restaurants`, `dishes`, `platform_listings`, `conversation_sessions`, `cart_items`, `demo_orders`) have no `.sql` migration file under `backend/app/db/migrations/`.
4. **TODO / FIXME comments:** None found across `backend/app/` or `frontend/src/`.
5. **Places where `session_id` might be missing or unvalidated:**
   - `frontend/src/api.ts:103,111,138` default `sessionId = 'default'` if omitted in Swiggy MCP calls.
   - `backend/app/api/dabba.py` endpoints (`subscribe_dabba`, `get_dabba_subscription`, `get_dabba_credits`, `vote_dabba_menu`, `create_dabba_squad`, `join_squad`, `get_squad`) accept any `session_id` without checking `conversation_sessions`.
   - `frontend/src/pages/AssistantPage.tsx:504` generates a new `sessionId` on every mount/language switch (`useState<string | null>(null)`), so reloading the page loses the active session.
6. **Inconsistencies between `.env.example` and `os.getenv` / `config.py`:**
   - `backend/app/config.py:27` defines `groq_model: str = "llama-3.3-70b-versatile"` (`GROQ_MODEL`) and `backend/app/main.py:39` reads `DISABLE_KEEPALIVE`; neither `GROQ_MODEL` nor `DISABLE_KEEPALIVE` appears in `.env.example`.
7. **UNCERTAIN flags:**
   - `UNCERTAIN`: Live Neon table list, constraints, and `SELECT COUNT(*)` row counts could not be verified in this audit because Neon hostname resolution failed (`[Errno 11001] getaddrinfo failed`).

---

## Section 12 — One-Paragraph Summary

MealMate AI is a FastAPI + React/TypeScript voice-first food-ordering and campus-meal-subscription demo supporting English, Hindi, Marathi, Hinglish, and Marathlish. User utterances enter `POST /chat` (backed by SQLAlchemy `ConversationSession` state and an ephemeral frontend `sessionId` created on page load), pass deterministic safety bypasses for confirmations/ordinals/addresses, and are routed by a FastEmbed + Neon `pgvector` `SemanticRouter` (`612` exemplars, `546` held-out eval queries) into either `mode="food_order"` (simulated Swiggy/Zomato dish search and cart pricing in integer paise, plus optional OAuth-connected Live Swiggy MCP search/cart preview) or `mode="dabba"` (Campus Dabba all-inclusive weekly meal plans, drop points, credit balances, menu voting with per-day toggling, and 6-character-code squads stored in Neon Postgres). Pricing arithmetic is isolated in `backend/app/pricing/engine.py` (`calculate_total` for food orders, `compute_total(mode="dabba")` for all-inclusive Dabba plans), while NLG fee-amount leakage is blocked by `assert_no_fee_language`. The React frontend (`LandingPage` with `ComparisonCard` and `AssistantPage` with 8 Dabba components) persists user preferences and `dabbaState` in `localStorage` (`mealmate-prefs-v1`) and uses browser Web Speech API or Sarvam AI endpoints for speech-to-text and text-to-speech.
