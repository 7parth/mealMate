---
name: mealmate-docker-keyless
description: Use when creating or changing the Dockerfile, docker-compose.yml, server startup, port binding, .env.example, or when checking that MealMate starts with one command and no API keys.
---

# Docker and keyless startup for MealMate

Graders run `docker compose up` on a fresh clone with no keys and open the mapped port. If it does not start, the build is rejected.

## Dockerfile (repo root, multi-stage, Node 20)

1. Stage `web`: `FROM node:20-slim`, copy `frontend/`, `npm ci`, `npm run build` (output in `frontend/dist`).
2. Stage `run`: `FROM node:20-slim`, copy `backend/`, `npm ci --omit=dev`, copy `frontend/dist` from stage `web` into `backend/public`, copy `data/` to `/app/data`, `ENV PORT=3000`, `EXPOSE 3000`, `CMD ["node","src/server.js"]`.
3. Commit `package-lock.json` in both `frontend/` and `backend/` (`npm ci` needs it).
4. Add a `.dockerignore` (node_modules, .git, .env, dist).

## docker-compose.yml

- One service `app`: `build: .`, `ports: ["3000:3000"]`.
- Optional keys with empty defaults so nothing is required: `GROQ_API_KEY: ${GROQ_API_KEY:-}` and `SARVAM_API_KEY: ${SARVAM_API_KEY:-}`.
- Do NOT use `env_file: .env`. A missing file can make compose fail.
- Volume for orders: `orders:/app/storage` plus a top-level `volumes: orders:`.
- Healthcheck without curl (slim images lack it): `node -e "fetch('http://localhost:3000/api/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"`.

## Server rules

- `app.listen(PORT, '0.0.0.0')`, `PORT` defaults to 3000.
- Serve `public/` statically; for any non-`/api` GET return `index.html`.
- `GET /api/health` returns `{ ok: true, keys: { groq: bool, sarvam: bool } }`. Booleans only, never the keys.
- Read keys from `process.env` lazily. Missing keys switch features to fallback mode and the UI shows a small "offline mode" notice.
- Seed data loads from JSON files; orders append to `storage/orders.json` (create the folder if missing).

## `.env.example`

Placeholders only: `GROQ_API_KEY=`, `SARVAM_API_KEY=`, `PORT=3000`.

## Verify

Run the `mealmate-submission-check` skill. Never mark Docker work done until a clean `docker compose up --build` works with no `.env`.
