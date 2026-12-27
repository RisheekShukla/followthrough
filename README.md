# Email Engagement Platform

Product scope and rules: [prd_document.md](prd_document.md).

## Layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI API, SQLAlchemy models, Alembic migrations, tests |
| `extension/` | Gmail Chrome extension (Days 3–4) |
| `dashboard/` | Next.js dashboard (Day 5) |

## Local setup

Everything runs in Docker; nothing needs to be installed on the host besides Docker.

1. Copy `backend/.env.example` to `backend/.env` and fill in the keys (the file explains how).
2. Create a repo-root `.env` with the path to the Google OAuth client JSON:
   `GOOGLE_CLIENT_FILE=./client_secret_<id>.json`
3. Start the stack: `docker compose up -d --build`

The API is at http://localhost:8000 (`/healthz`, `/docs`). Migrations run on start.

## Common commands

```sh
docker compose run --rm backend pytest -q                 # tests (uses a separate mail_test database)
docker compose run --rm backend ruff check .              # lint
docker compose run --rm backend ruff format .             # format
docker compose run --rm backend alembic revision --autogenerate -m "describe change"
docker compose run --rm backend alembic upgrade head
```

On Git Bash for Windows, prefix these with `MSYS_NO_PATHCONV=1`.

## Secrets

`.env` files and `client_secret_*.json` are git-ignored. Never commit them.
