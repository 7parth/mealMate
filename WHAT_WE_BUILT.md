# MealMate AI — What We Built

A voice-first, multilingual food ordering assistant for India (**English**, **Hindi**, **Marathi**, plus **Hinglish / Marathlish**) with simulated Swiggy restaurant pricing, explicit demo-order confirmation, and optional live Swiggy MCP search & cart preview.

> **Important:** All simulated orders and demo checkouts place **no real order or payment**. Even in optional Live Swiggy MCP mode, `place_food_order` is never exposed or called — checkout remains simulated.

---

## 1. Architecture Overview

- **Backend (`backend/`)**: Python 3.11 + FastAPI + SQLAlchemy (defaults to local SQLite `mealmate.db` for zero-config startup; optional Postgres via `DATABASE_URL`).
- **Frontend (`frontend/`)**: React + TypeScript + Vite + Tailwind CSS + Zustand (`useMealMateStore.ts`) + GSAP ScrollTrigger (`LandingPage.tsx`).
- **Keyless / Offline-First**: Boots and runs with zero API keys; optional keys unlock Groq/Sarvam/OpenAI/Anthropic/Gemini LLM intent extraction, FastEmbed semantic fallback, and Sarvam TTS/STT.

---

## 2. Core Features Built

### A. Multilingual NLU & Grounded NLG (`backend/app/agent/`, `backend/app/lang/`)
1. **Language Lexicon Foundation (`backend/app/lang/`)**:
   - Separate parity-checked lexicons for English (`en.py`), Hindi (`hi.py`), Marathi (`mr.py`), and Romanized Hinglish/Marathlish (`hinglish.py`) covering yes/no/cancel, confirm/checkout, ordinals (`1st`–`5th`), add/remove/undo, dietary tags, and localized replies.
2. **Groq & Multi-Provider JSON-Mode NLU (`llm.py`, `config.py`)**:
   - Supports `LLM_PROVIDER=auto | groq | sarvam | openai | anthropic | gemini | none`.
   - `auto` selects **Groq** (`llama-3.3-70b-versatile`, `response_format={"type": "json_object"}`) when `GROQ_API_KEY` is set, and falls back to offline mode when keyless.
   - Passes compact session context (`current_address`, `pending_question`, `cart`, `shown_options`) to disambiguate short follow-ups (`"hostel"`, `"office"`, `"yes"`, `"confirm"`).
   - Fixed the Sarvam LLM branch to use the official `sarvamai` SDK (`SarvamAI.chat.completions` with `api_subscription_key`).
3. **Offline Semantic Fallback (`semantic_nlu.py`)**:
   - Uses `fastembed` (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` ONNX) as a keyless fallback when deterministic rules return `unknown`, rescuing paraphrased EN/HI/MR/Hinglish queries without PyTorch.
4. **Deterministic Rule & Safety Guards (`llm.py`, `graph.py`)**:
   - Budget parsing (`"150 के अंदर"`, `"₹200 च्या आत"`, `"under 200"`, Devanagari numerals `०–९`) with raw numbers stripped from dish search keywords.
   - Quantity extraction (`1–10`) for `"add N X"` / `"चार बिरयानी ऐड कीजिए"` to increment existing cart items immediately without re-searching.
   - `"more options"` / `"other options"` / `"इतर पर्याय"` routed to `list_options` instead of adding option 1.
   - Bare `"confirm"` triggers order read-back (`node_readback_cart`), while final order placement still requires explicit confirmation after read-back.
5. **Grounded Human-Like NLG (`llm.py`, `nodes.py`)**:
   - `node_search` / `_format_results` replaces emoji itemized receipts with concise, natural 1–2 sentence summaries in EN/HI/MR (all-in total + ETA + prompt to add or compare on screen), optionally phrased by `verbalize_search_reply()` with a strict numeric grounding guard.

### B. Deterministic Pricing, Cart & Session Flow (`backend/app/pricing/`, `backend/app/agent/graph.py`)
- **Single Source of Truth (`engine.py`, `nodes.py`)**: Option cards always display unit prices (`quantity=1`); quantity scaling and total breakdowns (`food + delivery + platform fee + packaging + tax - coupon`) are computed deterministically.
- **Persistent Session State (`graph.py`, `state.py`, `api/sessions.py`, `api/chat.py`)**: Preserves `cart`, `cart_history` (for `undo`), `search_results`, `current_address`, `pending_question`, `pending_confirmation`, and `language` across turns.
- **Cross-Restaurant Protection**: Adding an item from a different restaurant asks `"Replace cart / Keep"` before modifying the cart.
- **Known-Address Validation**: Demo mode accepts only saved/aliased labels (`Hostel`, `Home`, `Office`) with `"Deliver to X? Say yes"` confirmation, repairs invalid stored addresses, and never saves food phrases as addresses.

### C. Optional Live Swiggy MCP Mode (`backend/app/mcp/`, `backend/app/api/swiggy_mcp.py`, `frontend/src/utils/liveMcpHelper.ts`)
- **OAuth 2.1 (PKCE + DCR) & Streamable HTTP Client (`swiggy_client.py`)**: Whitelists `get_addresses`, `search_restaurants`, `get_restaurant_menu`, `search_menu`, `update_food_cart`, `get_food_cart`, and `flush_food_cart`.
- **MCP Address Flow (`address_flow.py`)**:
  - Fetches & caches account addresses and `resolution.defaultAddressId` per session (`get_addresses`).
  - Displays `"Delivering to: <label>, <address>"` in the live cart header and confirms the address once during read-back.
  - Shows account address chips when no default is selected (never local Demo chips), handles `"change address"` / `"office"` / `"दुसरा पत्ता"` via label/alias/phonetic/fuzzy matching, rejects free-text addresses, and re-runs search/cart checks after address changes.
  - Explicit **`Live Swiggy`** vs **`Demo`** mode badge in the UI; checkout remains explicitly labelled as simulated demo checkout.

### D. Voice Pipeline & Full Multilingual Frontend (`frontend/src/`)
- **Voice Input & Output (`AssistantPage.tsx`, `backend/app/api/sarvam.py`)**:
  - Single `voiceState` (`idle | listening | thinking | speaking`) driving the mic button (`Mic`, `Loader2`, `Volume2`), pulse ring, status banner, and `Stop` control (no duplicate `"Speaking..."` text or erroneous `MicOff`).
  - TTS via Sarvam Bulbul v4 Flash (`/api/sarvam/speak`, cached in-memory) with automatic fallback to browser `speechSynthesis` and a safety timeout (`Math.max(3000, text.length * 90 + 3000)`).
  - Barge-in interruption, 15s silence check, and `0.75x` / `1x` speech speed toggle persisted in `useMealMateStore.ts` (`localStorage`).
- **Full UI i18n (`frontend/src/i18n.ts`)**: Complete `en-IN`, `hi-IN`, and `mr-IN` translations (94 keys per language), including per-language suggestion chips, fee breakdown labels, cart/checkout modal, and interactive `SpotlightTour`.
- **Stale Option Collapsing**: Older option lists in the chat log collapse to a dimmed one-line `"Outdated options"` summary; side-panel option cards clear once added to cart.
- **Landing Page (`LandingPage.tsx`, `BurgerComposition.tsx`)**: GSAP ScrollTrigger 10-layer exploded burger animation with proper layer z-ordering (`top-bun` behind `tomato`, `lettuce`, and `sauce`) and aligned ingredient callouts.

---

## 3. Backend API Surface (`backend/app/main.py`)

All routes are available both directly and under `/api`:
- `GET /health` (`/api/health`) — returns `{"status": "ok", "llm_provider": ...}`
- `POST /sessions` — create/resume session
- `POST /chat` — run conversational turn
- `POST /orders`, `GET /orders` — demo order creation & history
- `POST /sarvam/transcribe`, `POST /sarvam/speak` — optional Sarvam STT & TTS
- `GET /swiggy-mcp/status`, `GET /swiggy-mcp/auth/start`, `GET /swiggy-mcp/auth/callback`, `POST /swiggy-mcp/auth/logout`
- `GET /swiggy-mcp/addresses`, `POST /swiggy-mcp/addresses/select`, `POST /swiggy-mcp/addresses/match`
- `POST /swiggy-mcp/search`, `POST /swiggy-mcp/cart/add`, `GET /swiggy-mcp/cart`, `POST /swiggy-mcp/cart/flush`

---

## 4. Running & Testing Locally

- **Backend (`backend/`)**:
  ```powershell
  .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
  ```
- **Frontend (`frontend/`)**:
  ```powershell
  npm run dev      # dev server
  npm run build    # production build (tsc && vite build)
  ```
- **Backend Tests (`backend/`, keyless mode)**:
  ```powershell
  $env:LLM_PROVIDER='none'
  .\.venv\Scripts\python.exe -m pytest app/agent/test_multilingual_nlu.py app/agent/test_hindi_run_fixes.py app/mcp/test_mcp_addresses.py -q
  ```
