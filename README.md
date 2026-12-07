# MealMate AI – Voice-first food ordering assistant

A voice-first food ordering and Campus Dabba meal-subscription assistant for India. Speak or type in English, Hindi, Marathi, Hinglish, or Marathlish to browse SIMULATED Swiggy options, subscribe to all-inclusive Campus Dabba weekly plans with phone-based cross-device identity, and place a DEMO order after explicit confirmation.

> **All restaurants, dishes and prices are simulated. No real order or payment takes place.**

## Quick start (pre-built Docker image)

Run directly from Docker Hub with one command (no `.env` or API keys required):

```bash
docker run --rm -p 3000:3000 7parth/mealmate:latest
```

Then open **http://localhost:3000**.

> Note: `7parth/mealmate:latest` is built for `linux/arm64` (Apple Silicon / ARM64). On `amd64` / x86_64 hosts, build locally or via Compose below.

## Build and run from source

```bash
docker compose up --build
```

Or build and run the single container directly:

```bash
docker build -t mealmate . && docker run --rm -p 3000:3000 mealmate
```

## Optional environment variables

Create a `.env` file (see `.env.example`) or pass `-e` flags to enable optional cloud providers:

```bash
docker run --rm -p 3000:3000 \
  -e SARVAM_API_KEY=your_key \
  -e LLM_PROVIDER=sarvam \
  -e DATABASE_URL=postgresql://... \
  7parth/mealmate:latest
```

Without keys, MealMate runs in offline mode using browser Web Speech API and the deterministic rule-based intent parser backed by local SQLite storage.

## Local development (without Docker)

```bash
# Backend
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed.seed
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend (separate terminal)
cd frontend
npm install && npm run dev
```

## Verification

```bash
# Backend unit tests
cd backend && LLM_PROVIDER=none .venv/bin/python -m pytest app/pricing/test_engine.py app/agent/test_multilingual_location.py

# Frontend production build
cd frontend && npm run build
```

## Stack

- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + GSAP
- **Backend**: Python 3.11 + FastAPI + SQLAlchemy + Alembic
- **Voice & AI**: Web Speech API (`mr-IN`, `hi-IN`, `en-IN`), optional Sarvam AI (STT/TTS/LLM), RapidFuzz + deterministic rule-based fallback
- **Pricing**: Deterministic integer-paise engine (`app/pricing/engine.py`)
