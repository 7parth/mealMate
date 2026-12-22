# ── Stage 1: Build React + Vite frontend ───────────────────────────────────
FROM node:20-slim AS web

WORKDIR /build/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# ── Stage 2: Python FastAPI runtime serving API + built SPA ────────────────
FROM python:3.11-slim AS run

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=web /build/frontend/dist ./public

RUN mkdir -p /app/storage

ENV PORT=3000 \
    PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////app/storage/mealmate.db \
    LLM_PROVIDER=none

EXPOSE 3000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:3000/api/health')"

CMD ["sh", "-c", "alembic upgrade head && python -m app.seed.seed && python -m app.db.bootstrap && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-3000}"]
