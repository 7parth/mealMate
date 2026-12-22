# MealMate AI – Voice-First Multilingual Food Ordering & Campus Dabba Assistant

A voice-first food ordering and Campus Dabba meal-subscription assistant for India. Speak or type in **English, Hindi, Marathi, Hinglish, or Marathlish** to browse **simulated** Swiggy restaurant options, build **multi-restaurant carts** (*"Orders will be separately delivered"*), subscribe to all-inclusive Campus Dabba weekly plans with demo phone OTP identity, inspect the live **Judge Trace & Action Logs Drawer**, and place a **demo** order after explicit confirmation.

> **All simulated restaurants, dishes, prices, and Campus Dabba plans are mock/placeholder data. No real order or payment ever takes place (`place_food_order` is intentionally excluded).**

---

## Screenshots

### Assistant Storefront & Morphing AI Voice Orb (`/assistant`)
![MealMate AI Assistant Storefront](docs/screenshots/assistant.png)

### Landing Experience (`/`)
![MealMate AI Landing Page](docs/screenshots/landing.png)

---

## Case Solution Deck

- **[MealMate AI Case Solution (PDF)](docs/MealMate_AI_Case_Solution.pdf)** — 10-slide 16:9 deck backed by anonymous student survey research (*N = 35*).

---

## Quick Start (One-Command Keyless Boot)

Run with Docker Compose (no `.env` or API keys required — starts both the `app` FastAPI+SPA container on port 3000 and the `db` `pgvector/pgvector:pg16` Postgres service):

```bash
docker compose up --build
```

Then open **http://localhost:3000**.

### Cloud Deployment (Split Stack)
- **Frontend (Vercel):** Import the repo with Root Directory `frontend` (`vercel.json` SPA rewrites included). No env vars required initially; set `VITE_API_URL=https://<your-backend>.onrender.com/api` once the backend is live.
- **Backend (Render):** Root Directory `backend`, Build `pip install -r requirements.txt`, Start `alembic upgrade head && python -m app.seed.seed && python -m app.db.bootstrap && uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `DATABASE_URL` (Neon Postgres), `ALLOWED_ORIGINS` (your Vercel URL), and `DISABLE_WHISPER_WARMUP=1` on 512 MB free instances.

---

## Key Features

- **Zero-Scroll Voice Orb & Storefront UI (`/assistant`)**: Menu-first storefront (`StorefrontMenuGrid`), dynamic IST `Picked For You` rail, animated `VoiceOrb`, morphing corner **Ask AI** bubble (`GhostCursorLayer`), and explicit separation of **AI Action Flow** vs. instant manual clicks (`+ ADD`, `Undo`, `Confirm`, `Cancel`).
- **Swiggy-Style Multi-Restaurant Cart**: Order from multiple restaurants in a single cart with summary pills, *"Orders will be separately delivered"* grouping, per-item quantity controls, and a one-click **`Cart (N) · ₹Total ↓`** jump pill when options appear.
- **Guided 6-Step Onboarding Tour**: Interactive spotlight walkthrough across **Language → Corner AI Button → Voice Orb → Settings Gear → Delivery Address → Simulated vs Live Swiggy MCP** in English, Hindi, and Marathi.
- **Dual Speech Input & Echo-Safe Barge-In**: Browser Web Speech API (`mr-IN`, `hi-IN`, `en-IN`) by default or optional primary **Local Whisper (`faster-whisper` `small`, int8 CPU)** with dish-name `initial_prompt`, 8-second timeout fallback, and post-speech cooldown to prevent TTS self-interruption.
- **Catalog-Grounded ASR Post-Correction**: SymSpell + script-aware phonetic retrieval (English + Devanagari transliteration) + weighted interval scheduling DP, with `"heard: <original>"` + one-tap `Undo` (`skip_asr_correction`).
- **Mode-Scoped LLM Planner + `pgvector` Semantic Router**: 384-dim `paraphrase-multilingual-MiniLM-L12-v2` router (`pgvector` HNSW, 910 exemplars) paired with an optional `USE_LLM_PLANNER=1` planner (`gemini-3.5-flash-lite` / Groq) enforcing `T0` (read), `T1` (reversible), and `T2` (explicit read-back + confirmation) policy gates.
- **Campus Dabba Mode (Demo Placeholder Pricing)**: Weekly all-inclusive meal plans, carry-forward demo credits, campus drop-point picker, weekly menu voting, squad invite codes, and keyless **demo OTP** sign-in.
- **Optional Live Swiggy MCP & `DEMO_MODE=1` Replay**: OAuth 2.1 PKCE integration for `get_addresses`, `search_restaurants`, `search_menu`, `update_food_cart`, and `get_food_cart` only (`place_food_order` never exposed), with quick-search browse chips and smart `"lowest price"` / `"add it"` handling.
- **Structured Logging & Judge Trace Drawer**: PII-redacted backend logs (`GET /api/logs`) + frontend **Action Logs** tab inside the collapsible **Judge Trace Drawer**.

---

## Documentation

All project docs live in [`docs/`](docs/):

- [Case Solution Deck (PDF)](docs/MealMate_AI_Case_Solution.pdf)
- [What We Built](docs/WHAT_WE_BUILT.md)
- [NLU Optimization](docs/NLU_OPTIMIZATION.md)
- [Campus Dabba Implementation](docs/DABBA_IMPLEMENTATION.md)
- [Audit Report](docs/AUDIT_REPORT.md)
- [Codebase Audit](docs/CODEBASE_AUDIT.md)
- [Setup Notes](docs/ANTIGRAVITY-SETUP.md)

---

## Environment Variables

See [`.env.example`](.env.example) for all options (never commit `.env`):

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql://mealmate:mealmate@db:5432/mealmate` (Compose) / SQLite | Postgres (`pgvector`) URL for semantic router, Dabba, auth, and recommender |
| `ALLOWED_ORIGINS` | `localhost:3000, localhost:5173` | Comma-separated CORS origins (e.g. your Vercel frontend URL) |
| `LLM_PROVIDER` | `none` | `auto`, `groq`, `gemini`, `sarvam`, `openai`, `anthropic`, or `none` |
| `GEMINI_API_KEY` | unset | Optional Gemini Flash planner (`GEMINI_PLANNER_MODEL`, default `gemini-3.5-flash-lite`) & NLU (`GEMINI_MODEL`) |
| `GROQ_API_KEY` | unset | Optional Groq Whisper STT / LLM provider |
| `SARVAM_API_KEY` | unset | Optional Sarvam Saaras v4 STT & Bulbul v4 Flash TTS |
| `USE_LLM_PLANNER` | `0` | Enable tiered-autonomy `T0/T1/T2` LLM planner (`1` requires a real LLM key) |
| `LOCAL_WHISPER_MODEL` | `small` | `base`, `small`, or `medium` (`int8` CPU) |
| `WHISPER_CACHE_DIR` | unset | Model download directory (`/app/storage/whisper_models` in Docker) |
| `DISABLE_WHISPER_WARMUP` | `0` | Set `1` on low-RAM hosts (e.g. Render Free 512 MB) |
| `DEMO_MODE` | `0` | Set `1` to replay saved Swiggy MCP fixtures offline |
| `ENABLE_FILE_LOGS` | `0` | Set `1` to persist structured backend logs to `storage/mealmate_events.log` |
| `VITE_API_URL` | `/api` | Frontend (Vercel) override pointing to deployed backend `/api` |

---

## Local Development (Without Docker)

```powershell
# Backend
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

---

## Verification

```powershell
# Backend unit, planner, NLU, ASR, and MCP tests
cd backend
$env:LLM_PROVIDER='none'
.\.venv\Scripts\python.exe -m pytest app/agent/planner/test_planner.py app/api/test_asr_security.py app/agent/test_asr_corrector.py app/agent/test_multilingual_nlu.py app/mcp/test_mcp_addresses.py -v

# Frontend production build
cd ..\frontend
npm run build
```

---

## Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Zustand + Zundo undo, GSAP
- **Backend**: Python 3.11, FastAPI, SQLAlchemy, Alembic, Pydantic v2, `psycopg`
- **Voice & AI**: Web Speech API (`mr-IN`, `hi-IN`, `en-IN`), `faster-whisper`, SymSpell + Phonetic DP Corrector, FastEmbed + `pgvector` Semantic Router, optional Gemini / Groq / Sarvam providers
- **Pricing**: Deterministic integer-paise engine (`backend/app/pricing/engine.py`)
