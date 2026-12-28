# Email Engagement Platform

Product scope and rules: [prd_document.md](prd_document.md).

## Layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI API, SQLAlchemy models, Alembic migrations, tests |
| `extension/` | Gmail Chrome extension (Manifest V3, TypeScript) |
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

## Chrome extension

Build it (also runs the type check and tests):

```sh
docker compose run --rm extension
```

Then load it in Chrome:

1. Open `chrome://extensions` and switch on **Developer mode** (top right).
2. Click **Load unpacked** and choose the `extension/dist` folder.
3. Click the Followthrough icon in the toolbar and **Sign in with Google**. This also connects Gmail.
4. Reload any open Gmail tab.

After changing extension code, run the build again and press the reload arrow on the extension's card.

To build against a different backend: `API_BASE=https://your-host docker compose run --rm extension`.

## Secrets

`.env` files and `client_secret_*.json` are git-ignored. Never commit them.
