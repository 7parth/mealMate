# MealMate AI – Voice-first food ordering assistant

A voice-first food ordering assistant for India. Speak or type in Marathi, Hindi, or English, browse SIMULATED Swiggy options with full price breakdowns, and place a DEMO order after explicit confirmation.

> **All restaurants, dishes and prices are simulated. No real order or payment takes place.**

## Run in one Docker command

Build and start the self-contained image (no `.env` or API keys required):

```bash
docker build -t mealmate . && docker run --rm -p 3000:3000 mealmate
```

Or using Docker Compose:

```bash
docker compose up --build
```

Then open **http://localhost:3000**.

## Optional environment variables

Create a `.env` file (see `.env.example`) or pass `-e` flags to enable optional cloud providers:

```bash
docker run --rm -p 3000:3000 \
  -e SARVAM_API_KEY=your_key \
  -e LLM_PROVIDER=sarvam \
  -e DATABASE_URL=postgresql://... \
  mealmate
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

## Stack

- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + GSAP
- **Backend**: Python 3.11 + FastAPI + SQLAlchemy + Alembic
- **Voice & AI**: Web Speech API (`mr-IN`, `hi-IN`, `en-IN`), optional Sarvam AI (STT/TTS/LLM), RapidFuzz + deterministic rule-based fallback
- **Pricing**: Deterministic integer-paise engine (`app/pricing/engine.py`)
