# True Value AI Sales Copilot (fictional demo) — single local image: FastAPI app + built React SPA + Chromium for PDFs.
# Build context is the repository root (see compose.yaml).

FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npx vite build

FROM python:3.12-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /uvx /bin/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv PATH="/opt/venv/bin:$PATH" PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --frozen --no-dev --no-install-project
# Chromium + its system libraries for one-page PDF rendering. Fonts are embedded by the app (Noto, OFL).
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 \
 && playwright install --with-deps chromium && rm -rf /var/lib/apt/lists/*
COPY backend/ ./
COPY --from=web /web/dist /app/frontend/dist
RUN useradd --create-home --uid 10001 app && mkdir -p /data/media && chown -R app /data/media
USER app
EXPOSE 8000
# Migrations are idempotent; seeding is a separate, explicit step (scripts/reset-seed.ps1).
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=127.0.0.1"]
