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

## Testing with real Gmail (temporary public address)

Gmail and recipients cannot reach `localhost`, so real opens and clicks need a public address.
For local testing, a tunnel gives the API a temporary one. It changes every time the tunnel starts.

1. In `backend/.env`, set `DEV_LOGIN_ENABLED=false`. The dev login must never be reachable publicly.
2. Start the tunnel and read its address:
   `docker compose --profile tunnel up -d tunnel` then `docker compose logs tunnel | grep trycloudflare`
3. In `backend/.env`, set `PUBLIC_BASE_URL` to that address, then `docker compose up -d backend`.
4. Rebuild the extension for it: `docker compose run --rm -e API_BASE=<address> extension`, then reload the extension.
5. In Google Cloud, add `<address>/v1/auth/google/callback` to the OAuth client's redirect URIs (needed to sign in).

Stop it with `docker compose --profile tunnel stop tunnel`. Tracked links and pixels made with
an old address stop working once the address changes, so use this for tests only.

## Secrets

`.env` files and `client_secret_*.json` are git-ignored. Never commit them.
