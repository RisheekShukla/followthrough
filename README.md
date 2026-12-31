<div align="center">

<img src="dashboard/app/icon.svg" width="96" alt="Followthrough logo" />

# Followthrough

### 12 opens. Only 3 were human. 🤖🤖🤖🤖🤖🤖🤖🤖🤖 🧑🧑🧑

**Email tracking for Gmail that refuses to lie to you.**
Robots, mail servers and your own clicks get thrown out. What is left is real people.

![Python](https://img.shields.io/badge/Python-3.12-047857?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-047857?style=for-the-badge&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-18181b?style=for-the-badge&logo=nextdotjs&logoColor=white)
![Chrome](https://img.shields.io/badge/Chrome-Manifest_V3-ffc83d?style=for-the-badge&logo=googlechrome&logoColor=black)
![Postgres](https://img.shields.io/badge/Postgres-16-18181b?style=for-the-badge&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Runs_in-Docker-047857?style=for-the-badge&logo=docker&logoColor=white)

[What it does](#-what-it-does) ·
[How it works](#-how-it-works) ·
[Start in 3 steps](#-start-in-3-steps) ·
[Extension](#-the-chrome-extension) ·
[Dashboard](#-the-dashboard) ·
[Alerts](#-alerts-that-are-not-boring) ·
[Go live](deploy/GO_LIVE.md)

</div>

---

## 🤔 The problem

You send an email. Your tracker says **"Opened 12 times!"** You get excited. You follow up.

Silence. Because 9 of those "opens" were:

| Who "opened" it | Was it a person? |
|---|---|
| 🤖 A security scanner clicking every link | No |
| 📬 Gmail's servers fetching the image in advance | No |
| ☁️ A data centre somewhere | No |
| 🪞 You, looking at your own Sent folder | No (well, yes, but you don't count) |
| 🧑 The actual recipient | **Yes. This one.** |

Followthrough only counts the last row. Everything else stays visible in the timeline, labelled *not counted*, so you can see exactly what was thrown out and why.

## ✨ What it does

| | |
|---|---|
| 👁️ **Real opens** | Only opens seen from the recipient's own device count. |
| 🔗 **Real clicks** | Scanner and cloud-network clicks are filtered out. |
| 🌍 **Where** | Country and region of a click. The address itself is never stored. |
| 📊 **Dashboard** | Rings, trend bars, a donut of where every email stands, a world map. Light and dark. |
| ⏰ **Follow-ups** | Reminders for emails that were opened but went quiet. |
| 🧩 **Popup** | Your last 7 days and latest emails, one click from the Chrome toolbar. |
| 🛡️ **Guard rails** | Plan limits, do-not-track list, link safety checks, an abuse off switch. |
| 🚨 **Alerts** | The service emails you when it breaks, and when something good happens. |

## 🧠 How it works

```mermaid
flowchart LR
    You(["🧑‍💻 You, in Gmail"]) -->|write + send| Ext["🧩 Extension"]
    Ext -->|register email| API["⚙️ API"]
    API -->|pixel + tracked links| Ext
    Ext -->|email goes out| Them(["📨 Recipient"])
    Them -->|opens / clicks| API
    Robots(["🤖 Scanners, proxies"]) -.->|also 'open' it| API
    API --> Judge{"Human?"}
    Judge -->|yes| Count["✅ Counted"]
    Judge -->|no| Bin["🗑️ Shown, not counted"]
    Count --> Dash["📊 Dashboard + popup"]
    Bin --> Dash
```

Three rules the whole product is built on:

1. **Sending never waits for us.** If the API is slow or down, the email goes out untracked.
2. **Only `observed` events count.** Anything automated or uncertain stays in the timeline, labelled.
3. **Recipient privacy protections are never bypassed.** If a mail provider hides the reader, we say "hidden", not a guess.

Full scope and rules: [prd_document.md](prd_document.md).

## 🗺️ What lives where

| Path | What is inside |
|---|---|
| 🐍 `backend/` | FastAPI API, SQLAlchemy models, Alembic migrations, tests |
| 🧩 `extension/` | Gmail Chrome extension (Manifest V3, TypeScript) |
| 🖥️ `dashboard/` | Next.js site: public pages (landing, pricing, privacy, report abuse) and the signed-in dashboard under `/dashboard` |
| 🚀 `deploy/` | Production: compose file, HTTPS proxy, backups, monitor, [go-live checklist](deploy/GO_LIVE.md) |

## 🚀 Start in 3 steps

Everything runs in Docker. Nothing else to install.

```sh
# 1. Settings: copy the example and fill in the keys (the file explains how)
cp backend/.env.example backend/.env

# 2. Tell Docker where your Google OAuth client file is (repo-root .env)
echo "GOOGLE_CLIENT_FILE=./client_secret_<id>.json" > .env

# 3. Go
docker compose up -d --build
```

The API is now at <http://localhost:8000> (`/healthz`, `/docs`). Migrations run on start.

> [!TIP]
> On Git Bash for Windows, put `MSYS_NO_PATHCONV=1` in front of every `docker` command.

## 🧰 Everyday commands

```sh
docker compose run --rm backend pytest -q                 # tests (uses a separate mail_test database)
docker compose run --rm backend ruff check .              # lint
docker compose run --rm backend ruff format .             # format
docker compose run --rm backend alembic revision --autogenerate -m "describe change"
docker compose run --rm backend alembic upgrade head
docker compose run --rm backend python -m scripts.sweep   # housekeeping, once (it also runs every 5 minutes)
```

<details>
<summary>🛑 <b>Abuse off switch</b> (stop one account from tracking)</summary>

<br />

Stops new tracking, pauses its links, and its pixels record nothing:

```sh
docker compose run --rm backend python -m scripts.set_tracking --email user@example.com --off "reason"
docker compose run --rm backend python -m scripts.set_tracking --email user@example.com --on
```

</details>

<details>
<summary>🎚️ <b>Limits and link safety settings</b></summary>

<br />

| Setting | Default | What it does |
|---|---|---|
| `FREE_MONTHLY_LIMIT` | 100 | Tracked emails per month on the free plan. Past it, emails send untracked. |
| `PRO_MONTHLY_LIMIT` | 5000 | Same, for Pro. |
| `HOURLY_SEND_LIMIT` | 20 | Abuse control, applies to every plan. |
| `BLOCKED_LINK_DOMAINS` | `[]` | Destinations never tracked, as a JSON list such as `["bad.example"]`. |
| `SAFE_BROWSING_API_KEY` | empty | Set it to turn on the Google Safe Browsing check for link destinations. |

</details>

## 🧩 The Chrome extension

Build it (this also runs the type check and tests):

```sh
docker compose run --rm extension
```

Then load it:

1. Open `chrome://extensions` and switch on **Developer mode** (top right).
2. Click **Load unpacked** and choose the `extension/dist` folder.
3. Click the Followthrough icon in the toolbar and **Sign in with Google**. This also connects Gmail.
4. Reload any open Gmail tab.

After changing extension code, build again and press the reload arrow on the extension's card.

| Build setting | Default | What it points at |
|---|---|---|
| `API_BASE` | `http://localhost:8000` | The backend the extension talks to |
| `DASHBOARD_BASE` | `http://localhost:3000` | Where the popup's links open |

Example: `API_BASE=https://your-host docker compose run --rm extension`

## 📊 The dashboard

```sh
docker compose --profile dashboard up -d dashboard
```

| Open this | To see |
|---|---|
| <http://localhost:3000> | The public pages |
| <http://localhost:3000/dashboard> | The signed-in dashboard (same Google account as the extension) |

<details>
<summary>📌 <b>Good to know</b></summary>

<br />

- Public pages live in `app/(marketing)/`; prices and plan features are in `lib/site.ts`.
- "Join the beta" saves to the `beta_signups` table. List them with
  `docker compose run --rm backend python -m scripts.beta_signups` (`--remove EMAIL` deletes one).
- `CONTACT_EMAIL` (optional) is shown on the Privacy and Report-abuse pages.
- Locations need a lookup file that is not in git:
  `docker compose run --rm backend python -m scripts.update_geoip`, then restart the backend.
  Without it the dashboard simply shows no locations.
- The browser only talks to the dashboard. The dashboard passes requests to the API and keeps the
  session token in an httpOnly cookie, so the token never reaches page scripts.
- Sign-in ends with the API sending a one-time code to `DASHBOARD_URL/auth/complete`
  (`DASHBOARD_URL` is a backend setting, default `http://localhost:3000`).
- `API_BASE` (repo-root `.env`) is the API address the browser is sent to for Google sign-in.
  It must match the backend's `PUBLIC_BASE_URL`.
- Checks: `docker compose --profile dashboard run --rm --no-deps dashboard sh -c "npm install && npm run typecheck && npm test && npm run build"`

</details>

## 🚨 Alerts that are not boring

A small monitor watches the service and emails whoever runs it. It is loud about problems, happy about good news, and sends one summary a day.

| When | You get |
|---|---|
| The API, database or dashboard stops answering | 🚨 *"Arre! The API just fainted"* |
| It comes back | 🫀 *"We're back, baby: The API is alive"* |
| An error nobody planned for | 💥 *"Something went boom: KeyError"* |
| No fresh backup, or the disk is filling up | 🧯 *"Backup went missing. Future-you is nervous"* |
| Someone joins the beta | 🎉 *"Ding ding! 2 new people want in"* |
| A milestone is passed | 🚀 *"MILESTONE: 1,000 emails tracked. Mithai time"* |
| Every morning | 🔥 *"People are READING. Good day"* or 🦗 *"Quiet day. Suspiciously quiet"* |

```sh
# See every alert as an HTML file, no mail account needed:
docker compose run --rm backend python -m scripts.monitor --preview ./alert-previews

# Send one sample of each to your inbox (needs ALERT_EMAIL_TO and SMTP_HOST set):
docker compose run --rm backend python -m scripts.monitor --test
```

Alerts never contain recipient addresses, email subjects, tracking links or IP addresses.
Setting it up for production: [GO_LIVE.md, "Alerts"](deploy/GO_LIVE.md).

## 🌐 Testing with real Gmail

Gmail and recipients cannot reach `localhost`, so real opens and clicks need a public address.
A tunnel gives the API a temporary one.

```mermaid
flowchart LR
    R(["📨 Recipient's mail app"]) --> CF["☁️ Public tunnel address"]
    CF -->|"line your laptop opened"| T["🚇 tunnel"]
    T --> API["⚙️ API on localhost:8000"]
```

1. In `backend/.env`, set `DEV_LOGIN_ENABLED=false`.
2. Start the tunnel and read its address:
   `docker compose --profile tunnel up -d tunnel` then `docker compose logs tunnel | grep trycloudflare`
3. In `backend/.env`, set `PUBLIC_BASE_URL` to that address, then `docker compose up -d backend`.
4. Rebuild the extension for it: `docker compose run --rm -e API_BASE=<address> extension`, then reload the extension.
5. In Google Cloud, add `<address>/v1/auth/google/callback` to the OAuth client's redirect URIs (needed to sign in).

Stop it with `docker compose --profile tunnel stop tunnel`.

> [!WARNING]
> The dev login must never be reachable publicly. Keep `DEV_LOGIN_ENABLED=false` whenever a tunnel is up.

> [!NOTE]
> The address changes every time the tunnel starts. Tracked links and pixels made with an old
> address stop working, so use this for tests only.

## 🔐 Secrets

> [!CAUTION]
> `.env` files and `client_secret_*.json` are git-ignored. **Never commit them.**

---

<div align="center">

**Stop chasing ghosts.** 👻

<sub>Location data: <a href="https://db-ip.com">IP Geolocation by DB-IP</a></sub>

</div>
