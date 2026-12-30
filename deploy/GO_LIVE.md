# Go-live checklist

What to do, in order, to move Followthrough from a laptop to a real server. Everything in this
folder has been rehearsed locally (the whole stack started, HTTPS in front, every route
answering), but not yet run on a public domain.

## What you need first

| Item | Notes |
|---|---|
| A domain | Two names on it: one for tracking and the API (for example `t.yourdomain.com`), one for the dashboard (`app.yourdomain.com`). |
| A server | Any Linux machine with Docker, 2 GB of memory or more, ports 80 and 443 open. |
| A production Google OAuth client | Separate from the development one. |
| The extension's ID | The 32-letter ID of the packaged extension (see step 6). |
| Optional: a Google Safe Browsing API key | Turns on the reputation check for link destinations. |

## 1. Point the domain at the server

Create two DNS `A` records, for the tracking name and the dashboard name, both pointing at the
server's address. Wait until both resolve. Certificates are issued on first start and fail if
the names do not resolve yet.

The tracking name is permanent: it is written into every tracked email. Changing it later
breaks the links and images in emails already sent.

## 2. Fill in the settings

```sh
cd deploy
cp env.production.example .env
```

Fill in every value. In particular:

- Generate **new** keys. Do not copy them from a development `.env`.
- Keep a copy of `TOKEN_KEY` and `RECIPIENT_ENC_KEY` somewhere safe and separate from the
  server. Losing `TOKEN_KEY` breaks every tracked link; losing `RECIPIENT_ENC_KEY` makes
  stored recipient addresses and Gmail access unreadable.

## 3. Set up Google sign-in

In the production OAuth client, add this Authorized redirect URI:

```
https://<TRACK_DOMAIN>/v1/auth/google/callback
```

While the Google app is in "Testing" mode, every beta user must be added as a test user, sees
an "unverified app" warning, and has to reconnect Gmail every 7 days.

## 4. Start

```sh
docker compose -f docker-compose.prod.yml --env-file .env up -d --build
docker compose -f docker-compose.prod.yml ps
```

`migrate` should show as exited with code 0; everything else as up. The API refuses to start
if the environment is unsafe (dev login on, a non-https address, no extension ID).

## 5. Check it from outside

| Check | Expected |
|---|---|
| `https://<TRACK_DOMAIN>/healthz` | `{"status":"ok"}` |
| `https://<TRACK_DOMAIN>/p/test.png` | A 70-byte PNG |
| `https://<TRACK_DOMAIN>/r/test` | A plain "link unavailable" page, status 404 |
| `POST https://<TRACK_DOMAIN>/v1/auth/dev-login` | 404 |
| `https://<APP_DOMAIN>/` | Redirects to the sign-in page |
| Sign in on the dashboard | Lands on Overview |

## 6. Build the extension for production

```sh
API_BASE=https://<TRACK_DOMAIN> DASHBOARD_BASE=https://<APP_DOMAIN> docker compose run --rm extension
```

Package `extension/dist`, note its ID, put the ID in `ALLOWED_EXTENSION_IDS` in `.env`, and
restart the API (`docker compose -f docker-compose.prod.yml --env-file .env up -d api`).

## 7. Before inviting anyone

- **Inbox test.** From a Gmail account, send the same email twice to another inbox, once
  tracked and once not. Both must land in the inbox. A tracked email on a shared tunnel
  address went to spam in testing; a new domain is also treated with suspicion at first, so
  send a small number of real emails for some days before the beta.
- **End-to-end test.** Tracked send, recipient open after one minute, link click, Undo Send,
  viewing your own Sent copy. The dashboard should show exactly those.
- **Backups.** `docker compose -f docker-compose.prod.yml logs backup` shows a backup written.
  The backups live on the same server as the database, so copy the `backups` volume somewhere
  else on a schedule. Try one restore (command at the top of `backup.sh`) before relying on it.
- **Abuse contact.** Publish an address for abuse reports.

## Day-to-day

```sh
# Update to a new version
git pull && docker compose -f docker-compose.prod.yml --env-file .env up -d --build

# Logs
docker compose -f docker-compose.prod.yml logs -f api

# Switch tracking off for an abusive account (and back on)
docker compose -f docker-compose.prod.yml exec api python -m scripts.set_tracking --email user@example.com --off "reason"
docker compose -f docker-compose.prod.yml exec api python -m scripts.set_tracking --email user@example.com --on
```

### Locations

The dashboard shows the country and region of link clicks. That needs a lookup file
(DB-IP City Lite, free, about 130 MB). Download it once after the first start, and again
every month, then restart the API so it opens the new file:

```sh
docker compose -f docker-compose.prod.yml --env-file .env run --rm --user root api python -m scripts.update_geoip
docker compose -f docker-compose.prod.yml --env-file .env restart api
```

Without the file everything still works; emails just show no location. The licence
(CC BY 4.0) asks for the "IP Geolocation by DB-IP" credit, which is already on the
dashboard card and the privacy page. Do not remove it.

## Not covered yet

- Monitoring and alerts when something fails.
- Copying backups off the server automatically.
- Running on more than one server.
