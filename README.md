# Email Engagement Platform

Product scope and rules: [prd_document.md](prd_document.md).

## Layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI API, SQLAlchemy models, Alembic migrations, tests |
| `extension/` | Gmail Chrome extension (Manifest V3, TypeScript) |
| `dashboard/` | Next.js site: public pages (landing, pricing, privacy, report abuse) and the signed-in dashboard under `/dashboard` |
| `deploy/` | Production deployment: compose file, HTTPS proxy, backups, [go-live checklist](deploy/GO_LIVE.md) |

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
docker compose run --rm backend python -m scripts.sweep   # housekeeping, once (it also runs every 5 minutes)
```

Abuse off switch for one account (stops new tracking, pauses its links, pixels record nothing):

```sh
docker compose run --rm backend python -m scripts.set_tracking --email user@example.com --off "reason"
docker compose run --rm backend python -m scripts.set_tracking --email user@example.com --on
```

Limits and the destination block list are settings: `FREE_MONTHLY_LIMIT` (100), `PRO_MONTHLY_LIMIT`,
`HOURLY_SEND_LIMIT` (20) and `BLOCKED_LINK_DOMAINS` (a JSON list such as `["bad.example"]`).
Setting `SAFE_BROWSING_API_KEY` turns on the Google Safe Browsing check for link destinations.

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
The popup links to the dashboard at `DASHBOARD_BASE` (default `http://localhost:3000`).

## Dashboard

The website where a sender sees what happened to their tracked emails.

```
docker compose --profile dashboard up -d dashboard
```

Then open <http://localhost:3000> for the public pages, or <http://localhost:3000/dashboard> and sign in
with Google (the same account as in the extension).

- Public pages live in `app/(marketing)/`; prices and plan features are in `lib/site.ts`.
- "Join the beta" saves to the `beta_signups` table. List them with
  `docker compose run --rm backend python -m scripts.beta_signups` (`--remove EMAIL` deletes one).
- `CONTACT_EMAIL` (optional) is shown on the Privacy and Report-abuse pages.
- Locations (country and region of link clicks) need a lookup file that is not in git:
  `docker compose run --rm backend python -m scripts.update_geoip`, then restart the backend.
  Without it the dashboard simply shows no locations.

- The browser only talks to the dashboard. The dashboard passes requests to the API and keeps the
  session token in an httpOnly cookie, so the token never reaches page scripts.
- Sign-in ends with the API sending a one-time code to `DASHBOARD_URL/auth/complete`
  (`DASHBOARD_URL` is a backend setting, default `http://localhost:3000`).
- `API_BASE` (repo-root `.env`) is the API address the browser is sent to for Google sign-in.
  It must match the backend's `PUBLIC_BASE_URL`.
- Checks: `docker compose --profile dashboard run --rm --no-deps dashboard sh -c "npm install && npm run typecheck && npm test && npm run build"`

Only events classified `observed` count towards states and numbers. Everything else stays
visible in a message's timeline, labelled as not counted.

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
