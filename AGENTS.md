# MealMate AI: agent instructions

A voice-first food ordering assistant for India. The user speaks or types (Marathi, Hindi or English), the app understands the request, browses SIMULATED Swiggy restaurant options and final prices, and prepares a DEMO order after explicit confirmation. No real order or payment ever happens. All restaurant, dish and price data is mock data and must be labelled "simulated".

Prototype scope: request -> Swiggy restaurant results with final prices -> modify cart -> confirm -> demo order number. Out of scope for now: Zomato comparison, group ordering, Supabase, login, real payments.

## Hard constraints (graded; never break them)

1. `docker compose up --build` from a fresh clone starts everything with ONE command. No `.env` file and no secret keys may be needed to start.
2. The app is served on host port 3000 (`ports: - 3000:3000`) and shows the MealMate main screen, never a default server page. The server binds to `0.0.0.0`.
3. A missing API key must never crash the app. The feature falls back to its keyless mode and the UI shows a small "key not set, offline mode" notice.
4. `.env.example` has placeholder values only. `.env` is gitignored. Never commit or hardcode real keys.
5. Public GitHub repo. At least 300 lines of real application code written during the hackathon. No lightly edited starter template. Small, frequent commits.
6. No external database. Seed data lives in `data/*.json`. Demo orders go to a JSON file in a Docker volume.
7. Never scrape or call real Swiggy. Never add a dependency that needs a paid account just to boot.

## Layout (single container)

- `frontend/`: React + Vite + Tailwind. Built in the Dockerfile and copied into `backend/public`.
- `backend/`: Node 20 + Express. Serves the UI and the API (`/api/chat`, `/api/search`, `/api/price`, `/api/cart`, `/api/order`, `/api/health`). `backend/src/ai/` holds intent, speech-to-text and text-to-speech providers plus the rule-based fallback. Keep `ai/` behind a clean interface so it can become its own service at the finale.
- `data/`: restaurants, dishes, platform prices, fees, coupons (JSON).
- Root: `Dockerfile`, `docker-compose.yml`, `.env.example`, `README.md`.

## Fallback chains

- Speech to text: browser Web Speech API (`mr-IN`, `hi-IN`, `en-IN`), then Groq Whisper if `GROQ_API_KEY` is set. A text box and tappable example prompts are ALWAYS visible.
- Intent: Groq LLM returning JSON validated by a schema, else the rule-based parser. The rule-based parser must work with zero keys.
- Voice output: Sarvam Bulbul if `SARVAM_API_KEY` is set, else browser `speechSynthesis`. Cache audio for repeated phrases.

## Behaviour rules

- The LLM only returns structured intent JSON. Prices, totals, ranking and cart are computed by deterministic, unit-tested code.
- Final price = food + delivery + packaging + platform fee + tax - discount.
- `/api/order` rejects any request without `confirm: true`.
- Spoken replies: short sentences, native script, no emojis or markdown.
- Prefer free open-source libraries and as few dependencies as possible.

## Skills (load on demand; they hold the detailed how-tos)

`mealmate-docker-keyless`, `mealmate-price-engine`, `mealmate-intent-parser`, `mealmate-voice-pipeline`, `mealmate-submission-check`.

## Commands

- Run everything: `docker compose up --build`
- Backend tests: `cd backend && npm test`
- Frontend build: `cd frontend && npm run build`

## Done means

Fresh clone + `docker compose up --build` + no `.env` -> http://localhost:3000 shows the app, `/api/health` is OK, and a typed "veg biryani under 200" returns Swiggy results with ranked options and a working demo-order flow. No secrets anywhere in the repo.
