# MealMate AI – Voice-First Multilingual Food Ordering & Campus Dabba Assistant

A voice-first food ordering and Campus Dabba meal-subscription assistant for India. Speak or type in **English, Hindi, Marathi, Hinglish, or Marathlish** to browse **simulated** Swiggy restaurant options, subscribe to all-inclusive Campus Dabba weekly plans with phone-based cross-device identity, inspect the live **Judge Trace Drawer**, and place a **demo** order after explicit confirmation.

> **All simulated restaurants, dishes, prices, and Campus Dabba plans are mock/demo data. No real order or payment ever takes place (`place_food_order` is intentionally excluded).**

---

## Quick Start (One-Command Keyless Boot)

Run with Docker Compose (no `.env` or API keys required — starts both the `app` FastAPI+SPA container on port 3000 and the `db` `pgvector/pgvector:pg16` Postgres service):

```bash
docker compose up --build
```

Then open **http://localhost:3000**.

Or run the pre-built image:

```bash
docker run --rm -p 3000:3000 7parth/mealmate:latest
```

> Note: `7parth/mealmate:latest` is built for `linux/arm64` (Apple Silicon / ARM64). On `amd64` / x86_64 hosts, use `docker compose up --build`.

---

## Key Features

- **Zero-Scroll Voice Orb & Storefront UI (`/assistant`)**: Menu-first storefront (`StorefrontMenuGrid`), animated `VoiceOrb`, morphing corner action card with `GhostCursorLayer`, and `"heard: <original>"` + one-tap `Undo` (`skip_asr_correction`) for transparent ASR edits.
- **Catalog-Grounded ASR Post-Correction**: Two-stage pipeline combining Web Speech `maxAlternatives=5` N-best rescoring (with dialogue priors) and `~O(1)` SymSpell + script-aware phonetic retrieval (English + Devanagari transliteration) + weighted interval scheduling DP.
- **Tiered-Autonomy LLM Planner + Deterministic Policy Gate (`USE_LLM_PLANNER`)**: Typed Pydantic tools across `T0` (read), `T1` (reversible cart edits), and `T2` (irreversible/money/address requiring explicit confirmation + voice read-back), with untrusted-content sanitization, circuit breakers, PII-redacted logs, and a collapsible **Judge Trace Drawer**.
- **Campus Dabba Mode**: Weekly all-inclusive meal plans, demo credit balance, campus drop-point picker, weekly menu voting, and squad invite codes.
- **Optional Live Swiggy MCP & `DEMO_MODE=1` Replay**: OAuth 2.1 PKCE integration for `get_addresses`, `search_restaurants`, `search_menu`, `update_food_cart`, and `get_food_cart` only (`place_food_order` never exposed). Set `DEMO_MODE=1` to replay saved MCP fixtures offline under a `"Demo replay"` badge.
- **Keyless Fallbacks**: Missing API keys never crash the app — browser Web Speech API, browser `speechSynthesis`, rule-based slot extraction, and local SQLite/seed fallbacks activate automatically with visible UI notices.

---

## Optional Environment Variables

Create a `.env` file (see `.env.example`, never commit `.env`) to enable optional cloud providers or modes:

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql://mealmate:mealmate@db:5432/mealmate` (in Compose) / local SQLite | Postgres (`pgvector/pgvector:pg16` in `docker-compose.yml` or Neon) URL for semantic router, Dabba, auth, and recommender |
| `LLM_PROVIDER` | `none` | Optional `groq` or `sarvam` provider |
| `GROQ_API_KEY` | unset | Optional Groq Whisper STT / LLM slot & planner provider |
| `GEMINI_API_KEY` | unset | Optional Gemini Flash planner / ASR selector (`google.genai`) |
| `SARVAM_API_KEY` | unset | Optional Sarvam Saaras v4 STT & Bulbul TTS |
| `USE_LLM_PLANNER` | `0` | Enable tiered-autonomy LLM planner (`1` requires a real LLM key; falls back to rule-based otherwise) |
| `DEMO_MODE` | `0` | Set `1` to replay saved Swiggy MCP fixtures offline (`"Demo replay"` badge) |
| `ENABLE_DEV_AUDIO_LOG` | `0` | Set `1` on localhost only to enable dev audio collection under gitignored `local_recordings/` |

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

## Verification & Evaluation

```powershell
# Backend unit, security, ASR, NLU, and planner tests (keyless)
cd backend
$env:LLM_PROVIDER='none'
.\.venv\Scripts\python.exe -m pytest app/agent/planner/test_planner.py app/api/test_asr_security.py app/agent/test_asr_corrector.py app/agent/test_multilingual_nlu.py app/mcp/test_mcp_addresses.py -v

# ASR dev / frozen-test / template-shift evaluations
.\.venv\Scripts\python.exe -m app.agent.eval.run_ablations_and_errors
.\.venv\Scripts\python.exe -m app.agent.eval.template_shift_check

# Planner k=8 paired & adversarial evaluation
.\.venv\Scripts\python.exe -m app.agent.planner.eval_planner

# Frontend production build
cd ..\frontend
npm run build
```

---

## Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Zustand, GSAP
- **Backend**: Python 3.11, FastAPI, SQLAlchemy, Alembic, `psycopg`
- **Voice & AI**: Web Speech API (`mr-IN`, `hi-IN`, `en-IN`), Catalog-Grounded SymSpell + Phonetic DP Corrector, FastEmbed + `pgvector` Semantic Router, optional Groq / Gemini / Sarvam providers
- **Pricing**: Deterministic integer-paise engine (`app/pricing/engine.py`)
