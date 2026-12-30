# Product Requirements Document (v2.2 — Amended after review)
## Email Engagement & Growth Intelligence Platform

**Product owner:** Risheek (decision owner)  
**Working model:** Risheek (decisions) + Architecture/Review + Claude (implementation & testing)  
**Market:** India-first, globally extensible  
**Delivery target:** 7-day functional private-beta MVP sprint, Gmail only (public release is a separate milestone)  
**Status:** v2.2 approved on 2026-12-27 (v2.1 plus Sent-copy cleaning in the beta); Days 1–5 and Day 6 part 1 built; public website (landing, pricing in US dollars, beta sign-up) built  

---

## 1. Product Vision & Positioning

Build an independent, **analytics-first email engagement SaaS** for **Gmail and Outlook**. Users enable tracking inside their normal compose window, send through their existing mailbox, and view engagement in a unified dashboard. We are **not** building a new email client or a full CRM in the MVP.

**Product promise:** Understand what happens after you send an email, prioritize follow-ups, and discover which communication approaches produce better outcomes.

**Differentiation:** Open tracking alone is a commodity. Our defensible value is **outcome analytics** (which emails get replies, meetings and wins) built on honest signals. Reply detection is therefore the first priority after the beta, not a later add-on.

### The Hybrid Signal Strategy (Why We Don't Rely on Pixels Alone)
Because Apple Mail Privacy Protection (MPP), Gmail's image proxy, and corporate security scanners distort simple pixel tracking, we use a **Hybrid Signal Model**:

1. **Open Pixel (Supporting Signal):** Records image-load requests honestly with confidence labels (`observed`, `likely_automated`, `uncertain`) instead of faking read confirmation.
2. **Smart Link Tracking (Strongest Automatic Signal in P0):** Redirects eligible HTTPS links (`GET /r/{opaque_token}`), applies conservative scanner/bot filtering, and captures real browser intent. Many one-to-one emails contain no links, so this signal is strong when present but not universal.
3. **Replies and Outcomes (Primary Signal Overall):** In P0 the sender records replies and outcomes manually. In P1, mailbox sync detects them automatically.
4. **Mailbox Sync & Hosted Document Viewer (P1/P2):**
   - **Mailbox Sync (P1, first priority):** Authorized Gmail API / Microsoft Graph integration for real sent confirmations, replies, bounces, and response latency.
   - **Hosted Proposal/Deck Viewer (P2):** Optional DocSend-style hosted link for pitch decks and proposals where email proxies cannot interfere (always offering a toggle to send normal attachments for NDAs, contracts, or strict enterprise clients).

---

## 2. Core Guardrails (Non-Negotiables)

- **Failure-safe sending:** If the tracking API is unreachable or a user hits their monthly quota, ordinary untracked emails must still send normally without altering drafts or blocking delivery. Existing safe tracked links should keep resolving even after subscription downgrades.
- **Data minimization by default:** Do not store full email bodies or attachments, do not collect GPS coordinates or device fingerprints, and do not persist raw IP addresses. IP address and user agent are used **in memory at request time** for scanner classification and coarse region; only the derived classification, reason and region are stored. Deeper features (e.g., AI context reading) stay optional/opt-in in later phases.
- **No proxy bypassing:** Accept email client privacy protections, keep Google/Microsoft OAuth scopes minimal, and avoid spyware-like patterns that jeopardize store reviews. The one Gmail mailbox permission in P0 is the one needed for Sent-copy cleaning (Section 4.2); it is used for nothing else.
- **Safe redirects only:** `GET /r/{opaque_token}` must only resolve the exact web address (`http` or `https`) that the sender registered and the server validated and stored—never accept arbitrary redirect URLs from request parameters. The tracking link itself is always `https`.
- **Redirector abuse controls:** The shared tracking domain must not become a phishing-laundering tool. See Section 5.
- **Tenant isolation:** Every management API query must be scoped by authenticated workspace membership. Never expose email addresses, subjects, or recipient identity in public tracking URLs.

---

## 3. Scope & Release Priorities

### P0 — 7-Day Private Beta MVP (Gmail only)
- User auth, single workspace, and account disconnect/deletion controls.
- Sender-controlled **Gmail Chrome extension (Manifest V3)** for **one-to-one HTML compose**, distributed by private sideload/unlisted install.
- Tracking toggle, link tracking toggle, duplicate-injection protection, and graceful fallback when tracking is off or unsupported (plain text/group emails).
- **Sender self-open suppression** (Section 4.2), including **Sent-copy cleaning** through the Gmail API. The Google app stays in testing mode for the beta: up to 100 named test users, no Google review needed, and users reconnect every 7 days.
- Open tracking pixel (`GET /p/{opaque_token}.png`) and safe HTTPS link redirect (`GET /r/{opaque_token}`) with link eligibility rules and abuse controls (Section 5).
- Basic automated/scanner filtering and honest confidence labels.
- Unified responsive **Next.js dashboard**: overview metrics (with explicit denominators), message list, message timeline, hybrid engagement states, and manual outcomes/follow-up reminders.
- Plan quota enforced from a manually set plan flag. **No payment integration in P0.**
- Sender-managed do-not-track list (recipients/domains that are never tracked).
- **Started in parallel:** Google OAuth verification and security assessment for the restricted Gmail scopes. It is not needed for the beta (testing mode covers it) but is required before public release and removes the 7-day reconnect.

### P1 — Next Release (in priority order)
1. Authorized Gmail API mailbox sync (confirmed sent status, replies, bounces, response latency).
2. **Outlook Web add-in (Office.js)** for one-to-one HTML compose, then Microsoft Graph mailbox sync.
3. Free/Pro billing with signed, idempotent webhooks.
4. Automated follow-up queue and CSV export.
5. Outlook desktop compatibility testing.

### P2 — Expansion
- Custom tracking domains (for enterprise trust and deliverability).
- Hosted Document/Proposal Viewer (with "Allow PDF Download" toggle).
- Campaigns, personalization, A/B testing, team workspaces.
- Calendar/CRM integrations, public API/webhooks, optional opt-in AI follow-up drafts.

---

## 4. Message States, Sending and Self-Opens

### 4.1 Dashboard states
Every tracked message maps to one of four states. Scanner noise is a classification of an **event**, not a state of a message: events classified as automated are excluded from state calculation, notifications and metrics, and remain visible in the timeline with their label.

1. **Full Signal (High Confidence):** Open signal + scanner-filtered link click.
2. **Engaged Without Open:** Pixel blocked or cached by a proxy, but the recipient clicked a link, or a reply was recorded (manually in P0, automatically in P1).
3. **Open Only (Weak):** Only a pixel request classified `observed` arrived + follow-up reminder. Requests labeled `uncertain` (for example within 60 seconds of the send) are shown in the timeline but do not count, the same as automated ones (Decision 12).
4. **No Signal Detected:** No human-classified open, click or reply yet — surfaced in the follow-up queue (or `Delivery Failed` if bounced, in P1). A message with only automated events is in this state.

### 4.2 Sender self-open suppression
The sender viewing their own message must never count as an open, on any device. The server cannot tell the sender from the recipient by IP address, because Gmail fetches images from Google's servers. Three layers handle it:

1. **Sent-copy cleaning (main fix, works on every device including the phone):** after a tracked message is sent, the server uses the Gmail API to save a copy of the sent message without the tracking pixel and with the original link URLs, then permanently deletes the original. The sender's copy then has nothing to load. Safety rules:
   - Before the original is touched, the saved clean copy is downloaded again and must be in Sent, in the same conversation, and match the original part by part (headers, body text, every attachment).
   - The original is then deleted permanently, not trashed. Gmail shows a "1 deleted message in this conversation" bar for trashed messages, and its "View message" link would load the tracking pixel.
   - If any step or check fails, the original is left exactly as it was, any unverified copy is removed from Sent, and the failure is logged.
   - This needs Gmail's full-mailbox permission, the only one that allows permanent deletion. It is used only on messages the user sent with tracking on.
   - The recipient's copy is never changed.
2. **Extension, in the sender's Chrome:** prevents the pixel from loading in the sender's own Gmail views and tells the server that the sender is viewing the message, so the server ignores opens for it for a short window. This covers the seconds before the Sent copy is cleaned.
3. **Server:** ignores open events on messages still in `prepared` status and younger than the inference threshold (Section 4.3).

A "That was me" action in the dashboard lets the sender remove a wrong open if all three layers miss.

### 4.3 Send status rules
| Situation | Status |
|---|---|
| Tracking injected into a draft | `prepared` |
| Extension observes the send completing | `sent` |
| Extension observes Undo Send | `cancelled` |
| Scheduled send, or send not observed, and a recipient event later arrives | `sent` with `source = inferred` |
| `prepared` for 30 days with no events | expired; excluded from metrics |

Quota is consumed when a message becomes `sent`, not when it is prepared. Metrics denominators count `sent` messages only.

---

## 5. Link Tracking Rules and Abuse Controls

### Links that are never rewritten
- Links whose visible text is itself a URL or domain (a mismatch between text and destination looks like phishing).
- Anything that is not a web link: `mailto:`, `tel:`, anchors and other schemes. Both `http://` and `https://` links are tracked, and the reader is sent to the address exactly as written (no upgrade to `https`).
- Unsubscribe links.
- Links that appear to carry one-time or signed credentials (password resets, magic links, signed file or calendar URLs).
- Links to destinations on the do-not-track list.

Stored destinations are full URLs and may contain personal data in query strings; they are covered by retention and deletion like any other message data.

### Abuse controls (P0)
- Destination reputation check at registration (e.g., a safe-browsing lookup); flagged destinations are not rewritten.
- Per-account and per-workspace rate limits on message and link registration.
- Private beta is invite-only; no open self-signup on the shared tracking domain.
- Admin kill switch per link, per message and per workspace. A disabled link shows a neutral interstitial, never a redirect.
- Abuse report contact published on the tracking domain.

---

## 6. Proposed Pricing (To Validate in Beta; Not Charged in P0)

| Tier | India | International | Intended Entitlement |
|---|---:|---:|---|
| **Free** | ₹0 | $0 | 100 tracked sends/month; basic open signals; small link quota; 7-day event history |
| **Pro** | ₹299/mo | $4.99/mo | 5,000 tracked sends/month; full open & link analytics; 90-day history; CSV; future reply & doc viewer features |
| **Business** *(Later)* | ₹799/user/mo | $12.99/user/mo | Team workspaces, custom domains, campaigns, API/webhooks |

Beta users are assigned a plan manually. Payment integration ships in P1.

---

## 7. Technical Architecture & Stack

### Architecture: Modular Monolith
One **FastAPI** backend + **PostgreSQL** database + **Next.js** dashboard, serving thin client integrations (Gmail extension in P0; Outlook Web add-in in P1). Separate public capture/redirect routes from authenticated management routes. Keep public pixel/redirect paths fast and lightweight so analytics/enrichment never block them.

| Layer | Technology |
|---|---|
| Backend | Python 3.12+, FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy 2, Alembic (UTC timestamps, indexed opaque token hashes) |
| Dashboard | Next.js, React, TypeScript, Tailwind CSS |
| Gmail Client | TypeScript + Chrome Manifest V3 |
| Outlook Client (P1) | Office.js + TypeScript + Outlook Web add-in manifest |
| Auth & Security | Managed OIDC or vetted auth library; least-privilege OAuth; encrypted secrets |
| Testing | `pytest`, `httpx`, Playwright, TypeScript tests, provider/failure fixtures |
| Runtime | Docker, managed HTTPS hosting, GitHub Actions CI |

### Core API Endpoints
| Method / Route | Auth | Purpose |
|---|---|---|
| `POST /v1/tracked-messages` | App session | Idempotently register draft/message and eligible HTTPS link destinations |
| `PATCH /v1/tracked-messages/{id}/status` | App session | Update `prepared` / `sent` / `cancelled` status per Section 4.3 |
| `GET /p/{opaque_token}.png` | Public | Record observed open request (if allowed) and return generic 1×1 transparent PNG |
| `GET /r/{opaque_token}` | Public | Resolve validated stored URL, record click event, return HTTP 302 (neutral interstitial if disabled) |
| `GET /v1/messages` | App session | Filtered, paginated tracked message list |
| `GET /v1/messages/{id}/timeline` | App session | Chronological event history with confidence labels |
| `GET /v1/analytics/overview` | App session | Workspace-scoped aggregation with explicit denominators |
| `PATCH /v1/messages/{id}/outcome` | App session | Manual outcome status (`pending_followup`, `replied`, `meeting_booked`, `won`/`lost`) |
| `PUT /v1/messages/{id}/reminder` | App session | Set, complete or remove the follow-up reminder (shown in the dashboard; no notification in the beta) |
| `POST /v1/messages/{id}/events/{event_id}/mine` | App session | "That was me": stop one open or click from counting |
| `POST /v1/auth/web/token` | One-time code | Dashboard sign-in: swap the code from Google sign-in for a session token |
| `GET/POST /v1/suppressions`, `DELETE /v1/suppressions/{id}` | App session | Manage the do-not-track list (an address, or a domain with its subdomains) |
| `GET /v1/account` | App session | Plan, tracked sends used this month and the limit, Gmail connection |
| `POST /v1/account/gmail/disconnect` | App session | Revoke Gmail access at Google and forget the stored token |
| `DELETE /v1/account` | App session | Permanently delete the user, workspace and all tracked data (needs `{"confirm": "DELETE"}`) |
| `POST /v1/billing/webhook` *(P1)* | Verified signature | Idempotent subscription state updates |

### Core Data Model Entities
- `users` (`id`, `auth_subject`, `timezone`, `locale`)
- `workspaces` / `workspace_members` (`id`, `user_id`, `role`)
- `connected_accounts` (`id`, `workspace_id`, `provider`, `external_account_id`, `state`)
- `messages` (`id`, `workspace_id`, `account_id`, `subject_or_label`, `status`, `status_source`, `sent_at`, `provider_message_id`, `provider_thread_id`, `created_at`)
- `recipient_bindings` (`id`, `message_id`, `opaque_token_hash`, `recipient_address_encrypted`, `recipient_address_hash`) — the address is shown only in the authenticated dashboard; the hash supports do-not-track matching
- `tracked_links` (`id`, `message_id`, `token_hash`, `validated_destination`, `enabled`, `created_at`)
- `engagement_events` (`id`, `workspace_id`, `message_id`, `link_id`, `event_type`, `occurred_at_utc`, `received_at_utc`, `classification`, `classification_reason`, `coarse_region`, `source`)
- `outcomes` / `reminders` (`id`, `message_id`, `outcome_type`, `source`, `recorded_at`, `due_at`)
- `subscriptions` / `usage` (`workspace_id`, `plan`, `billing_region`, `status`, `period`, `usage_count`)
- `suppressions` (`workspace_id`, `address_hash` or `domain`, `created_at`) / `audit_logs` (privacy/deletion, security and abuse events)

---

## 8. Seven-Day Engineering Roadmap

- **Day 1 — Foundation & Core:** Repo setup, FastAPI + PostgreSQL, Alembic migrations, auth/tenant boundaries, message registry, opaque token strategy. Submit Google OAuth verification for P1 scopes.
- **Day 2 — Tracking Engine:** `GET /p/` pixel endpoint, `GET /r/` safe redirect endpoint, event ingestion, request-time classification, link eligibility rules, classification fixtures, failure/degradation tests.
- **Days 3–4 — Gmail Extension:** MV3 private sideload; 1-to-1 HTML compose, toggles, duplicate-injection protection, send/undo detection, self-open suppression (extension layers plus Sent-copy cleaning through the Gmail API), tracking-off tests.
- **Day 5 — Analytics Dashboard:** Next.js overview, message list, timeline, four states, confidence labels, manual outcomes/reminders, responsive UI.
- **Day 6 — Hardening & Deployment:** Plan quota flag, abuse controls (reputation check, rate limits, kill switch), do-not-track list, HTTPS deployment, monitoring, disconnect/delete controls. **Must-have: our own tracking domain** for links and images (never a shared free address), checked for inbox delivery before any beta user gets it (see Decision 10).
- **Day 7 — Validation & Private Beta:** E2E tests from Gmail to Gmail, Outlook and Apple Mail recipients; edge cases (blocked images, scanners, outages, cross-tenant access, self-opens, undo send); load check; private beta for 10–20 invited users.

### Beta success criteria (proposed, 2-week beta)
- At least 10 users each send 20 or more tracked emails.
- Zero incidents of a blocked or altered send caused by tracking.
- Zero sender self-opens recorded as recipient opens in test scenarios.
- Fewer than 5% of scanner-fixture events misclassified as human.
- At least half of active users record one or more manual outcomes (tests whether outcome analytics is wanted).
- Zero cross-tenant data exposures and zero abuse reports against the tracking domain.

---

## 9. Decisions (approved 2026-12-27)

1. **Recipient address storage:** the recipient address is stored encrypted so the dashboard can show who a message went to.
2. **Legal position before public release:** a legal review of India's DPDP Act and EU rules on tracking pixels is a gate for public release, not for the invite-only beta.
3. **Beta success thresholds:** the numbers in Section 8 are adopted.
4. **Pricing:** unchanged from v2.0; to be checked against free competitors before charging.
5. **Google verification:** to start in parallel. Owner and assessment budget still need to be named.
6. **Sent-copy cleaning is in the beta** (approved 2026-12-27). The app may replace messages in the user's Sent folder under the safety rules in Section 4.2. IP-based sender detection is rejected. After a trial on a real mailbox (2026-12-28), the original is permanently deleted instead of trashed, with the stricter verification in Section 4.2.
7. **Weekly Google reconnect** for beta users is accepted until verification completes.
8. **Patent check:** Mailsuite describes its Sent-copy pixel removal as patented. Decision: proceed for the private beta with our own implementation.
9. **Open for discussion (starred):**
   - ★ **Links whose visible text is a web address stay untracked** (for example a link shown as `www.example.com`). Kept for now because a visible address that differs from the real destination looks like phishing to mail providers. Revisit with beta feedback.
   - **Decided 2026-12-28:** plain `http://` links are tracked and redirect to the original `http://` address, because Gmail's link dialog adds `http://` when the sender types an address without a scheme.
10. **Own tracking domain is a must-have for the beta** (approved 2026-12-28). In a real Gmail test, a tracked email whose link and image pointed to a shared free tunnel address landed in spam ("similar to messages identified as spam in the past"); the same email without tracking landed in the inbox. Rules:
    - Tracking links and images are served only from a domain we own. Shared free addresses are for developer testing only, never for beta users.
    - The domain is used at low volume for some time before the beta, because a brand-new domain is also treated with suspicion.
    - Before the beta, repeat the inbox-versus-spam test on that domain (tracked and untracked copies of the same email, Gmail to Gmail at minimum).
    - **Open:** no domain has been bought yet. Owner: Risheek.
11. **Opens in the first 60 seconds after a send are "uncertain"** (2026-12-28). Google fetches the tracking image by itself a few seconds after a message leaves, and Gmail's Undo Send wait delays that by up to 30 seconds. Cost: a real open inside the first minute is not counted as an open.

12. **Only `observed` events count** (2026-12-28, built on Day 5). States and overview numbers use events classified `observed`. `uncertain` and `likely_automated` events stay visible in the timeline, labelled as not counted. Reason: after the 60-second rule, counting `uncertain` opens would mark almost every Gmail send as "opened". A manual outcome of replied, meeting booked, won or lost counts as engagement.
13. **Reminders have no notifications in the beta** (approved 2026-12-28). They appear as a follow-up list in the dashboard only.
14. **Limits** (approved 2026-12-29). Free plan: 100 tracked sends per calendar month. Every plan: 20 tracked sends per hour, as an abuse control. Past a limit the email is sent untracked and the extension says why; drafts already accepted keep working, and Undo Send returns the send.
15. **Account deletion is immediate and permanent** in the beta, with no recovery period (approved 2026-12-29). Only a record that a deletion happened is kept, with no personal data.
16. **Day 6 is built in two parts** (2026-12-29). Part 1, needing no domain, is built: do-not-track list, limits, abuse controls, disconnect and delete, housekeeping. Part 2 waits for our own domain: hosting, monitoring, restricting the API to our extension, and the inbox-versus-spam test.
    - **Abuse controls as built:** links to raw IP addresses or internal names are never tracked; a configurable block list of destinations is checked at registration and again at click time; an off switch per account stops new tracking, pauses its links on a neutral page and stops its pixels recording. The off switch is a command-line tool for now.
    - **Reputation check** (built 2026-12-29): link destinations are checked against Google Safe Browsing when a draft is registered, and links in emails sent in the last 14 days are re-checked hourly; a link flagged later is disabled. It is off until an API key is set, and a failed lookup never stops an email or its tracking. The link's address is sent to Google for the lookup, with nothing about the sender, recipient or message; the privacy notice must say so.
    - **Deployment package** (built 2026-12-29): production images, HTTPS proxy, one-off migration step, daily database backups and a go-live checklist are in `deploy/`. Rehearsed locally; not yet run on a public domain.
17. **Findings from the first Outlook test** (2026-12-29, Gmail to a Microsoft 365 mailbox, Outlook on the web):
    - Tracked emails landed in the Focused inbox, including on the shared tunnel address.
    - **Known limitation, accepted as is:** Outlook shows "Images and scripts have been blocked" on email from a sender it does not yet trust, and does not load the tracking image, so no open is recorded. This is the recipient's privacy protection and is never worked around (Section 2). Clicks are still recorded. A "links only" mode (no image, so no warning bar) was considered and not built; revisit with beta feedback.
    - **Open question:** in this test no image request arrived even after the reader pressed "Show content". Cause not yet known (the tunnel address may be blocked by the mailbox's security filtering). Re-test on our own domain.
    - **Clicks from cloud data centres are "uncertain"** (built): the mailbox's security service opened the link in a full browser from a Microsoft cloud address 139 seconds after the send, with every header a person's browser sends. Clicks from Amazon, Google and Microsoft cloud ranges are now labelled `uncertain` / `cloud_network` and not counted. The range list is generated from the providers' published lists and needs refreshing every few months.
18. **Location of engagement** (built 2026-12-30):
    - Each counted link click, and each open loaded by the recipient's own device, is stored with a **country and region** only. The address itself is used in memory and never stored, as section 2 already requires.
    - **Opens through Gmail or Yahoo get no location.** Their servers fetch the image, so the address is the provider's, not the reader's. The dashboard says "location hidden by the mail provider" instead of showing a wrong place.
    - Scanner clicks, automatic loads and the sender's own views get no location, because they are not counted.
    - Shown per email ("Where they engaged") and across the period on the Overview. No city-level detail.
    - Lookup is a local file (DB-IP City Lite, CC BY 4.0, credited on the dashboard and privacy page); no outside service is called. Earlier emails have no location, because addresses were never kept.
    - Known limits: VPNs and office networks can shift the place; emails that are opened but never clicked show none.

---

## 10. Changes from v2.0

- P0 narrowed to Gmail only; Outlook add-in moved to P1.
- Billing and webhooks moved to P1; P0 uses a manual plan flag.
- Mailbox sync made the first P1 priority; Google verification starts on Day 1.
- Hosted Document Viewer moved from P1 to P2.
- Dashboard states reduced from five to four; scanner noise is now an event classification.
- Added: sender self-open suppression, send status rules, link eligibility rules, redirector abuse controls, do-not-track list, recipient field in the data model, request-time IP handling, beta success criteria, open decisions.

### Changes in v2.2
- Sent-copy cleaning through the Gmail API moved from a P1 idea into the P0 beta; self-open suppression is now three layers plus a "That was me" action.
- The Google app runs in testing mode for the beta, so verification no longer blocks any beta feature.
- Day 2 as built: link registration accepts each link's visible text for the eligibility rules.

---

## 11. Working Rules for Claude

1. **Inspect before coding:** Always inspect the repository structure and propose a bounded implementation plan before writing code. Wait for architecture/scope approval on each phase.
2. **Preserve guardrails:** Never bypass privacy protections, never add open redirects, never break untracked email sending, and never expose tenant data across workspaces.
3. **Verify everything:** Run relevant unit/integration tests and report exact changed files, command outputs, failures, and remaining limitations.
4. **Stay scoped to P0:** Do not build the Outlook add-in, payment integration, mailbox sync (other than Sent-copy cleaning), Kubernetes, Kafka, microservices, AI features, or hosted document viewers during the 7-day MVP sprint unless explicitly instructed.
