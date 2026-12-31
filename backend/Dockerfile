# Two images from one file:
#   dev   (default for docker-compose.yml)  includes test tooling; source is mounted over /app
#   prod  (deploy/docker-compose.prod.yml)  runtime dependencies only, runs as a non-root user
FROM python:3.12-slim AS base

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml uv.lock ./
EXPOSE 8000


FROM base AS prod
RUN uv sync --frozen --no-dev
COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
COPY scripts ./scripts
RUN useradd --system --uid 10001 --no-create-home app \
    # The monitor keeps its memory here; a volume mounted on it inherits the owner.
    && mkdir /state && chown app /state
USER app
# Migrations are run by a separate one-off service, not here, so that several copies of the
# API can start at once. FORWARDED_ALLOW_IPS names the proxy whose client-address headers are
# trusted; it is set in the compose file.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--workers", "2"]


FROM base AS dev
RUN uv sync --frozen
COPY . .
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
