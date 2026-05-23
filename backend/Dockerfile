# =============================================================================
# Backend Dockerfile
# Multi-stage build: deps layer + app layer for fast rebuilds
# =============================================================================
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# System dependencies needed by tree-sitter and git operations
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    libpq-dev \
    gcc \
    g++ \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# ── Dependencies layer ──────────────────────────────────────────────────────
FROM base AS deps
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# ── Application layer ────────────────────────────────────────────────────────
FROM deps AS app
COPY . .

# Create temp directory for job isolation
RUN mkdir -p /tmp/vibeanalytix

EXPOSE 8000
