# =============================================================================
# Frontend Dockerfile — Next.js 14 TypeScript
# =============================================================================
FROM node:20-alpine AS base
WORKDIR /app

# ── Dependencies layer ──────────────────────────────────────────────────────
FROM base AS deps
COPY package.json package-lock.json* ./
RUN npm ci

# ── Application layer ────────────────────────────────────────────────────────
FROM deps AS app
COPY . .

EXPOSE 3000
