# ── Stage 1: Build frontend ────────────────────────────────────────────────
FROM node:20-slim AS web

WORKDIR /build/frontend

# Copy package.json (and lock file if it exists)
COPY frontend/package.json ./
# Copy lock file if present; npm install will create/update it
COPY frontend/package-lock.json* ./

RUN npm install

# Build
COPY frontend/ ./
RUN npm run build

# ── Stage 2: Run backend ───────────────────────────────────────────────────
FROM node:20-slim AS run

WORKDIR /app

# Copy package.json (and lock file if it exists)
COPY backend/package.json ./
COPY backend/package-lock.json* ./

RUN npm install --omit=dev

# Copy backend source
COPY backend/ ./

# Copy built frontend into backend/public
COPY --from=web /build/frontend/dist ./public

# Copy seed data
COPY data/ /app/data/

ENV PORT=3000
EXPOSE 3000

CMD ["node", "src/server.js"]
