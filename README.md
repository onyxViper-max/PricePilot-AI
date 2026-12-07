# PricePilot AI 6.3.0

A free-first Amazon.in price tracker. It watches two prices per product, the **buy box** and the
**cheapest New offer including delivery**, and tells you whether to buy now or wait. Prices are
only stored when the page proves they belong to the product, edition and delivery PIN you track.
A price it can't verify is rejected, never guessed.

History of every release: [CHANGELOG.md](CHANGELOG.md). Windows setup: [docs/WINDOWS.md](docs/WINDOWS.md).
Background decisions: [docs/DESIGN-NOTES.md](docs/DESIGN-NOTES.md).

## Status (6.3.0)

"Automated-verified" means tests on fixtures pass. "Live-verified" means confirmed against real
Amazon.in pages in your validation run. Several fixtures are **RECONSTRUCTED** from audit
descriptions (see `backend/tests/fixtures/README.md`), so passing tests on them is not live proof.

| Area | Implemented | Automated-verified | Live-verified | Deployed |
|---|---|---|---|---|
| Product page: buy box, identity, format, PIN | ✓ | ✓ | partly (6.1/6.2 runs) | local only |
| Offers panel: cheapest New total, exclusions | ✓ | ✓ (Python + JS, shared corpus) | **no**: re-run needed after 6.3 | local only |
| Format/edition matching (page vs panel) | ✓ 6.3 | ✓ | no | — |
| PIN enforcement | ✓ 6.3 | ✓ | no | — |
| 30-day low, 60/25/15 score, buy-or-wait | ✓ | ✓ | n/a (needs weeks of history) | local only |
| Wish List via shared link (cloud) | ✓ | ✓ | no | — |
| Agent login (Edge profile, verification states) | ✓ 6.3 | ✓ (fake browser) | **no**: please re-run `login` | — |
| Cart + Saved for Later via local agent | ✓ | ✓ | partial: SFL loading error seen live | — |
| Browser extension (Chrome/Edge MV3) | ✓ | ✓ 40 JS tests | partly: popup showed no verified offer before 6.3 | unpacked |
| Push notifications (FCM) | ✓ | ✓ (lifecycle) | no (no Android app yet) | — |
| PostgreSQL | ✓ | ✓ (real Postgres 16 in CI) | — | — |
| Retention, admin CLI, key rotation | ✓ 6.3 | ✓ | — | — |
| Android app, web dashboard, Firebase Auth | **not built** | — | — | — |

Tests: backend 225 passed + 6 PostgreSQL (run with `PP_TEST_PG_URL`), extension 40, on
SQLAlchemy 2.0.36 and 2.1, Linux and Windows CI.

## Components and credentials

| Component | Runs where | Credential | Can do | Never sees |
|---|---|---|---|---|
| API (`backend/app`) | your PC or a server | — | stores products, prices, alerts | Amazon passwords, cookies |
| You / the app | anywhere | user API key `pp_…` (`X-API-Key`), rotatable `POST /me/api-key/rotate` | everything for your account | — |
| Local agent (`backend/agent`) | your PC | `ppa_…` (`X-Agent-Token`), scopes `snapshots,heartbeat`, OS keychain | send Cart / Saved for Later contents (ASINs), heartbeat | — (your Amazon session stays in its own local profile) |
| Extension (`extension/`) | your browser | `ppx_…` (`X-Client-Token`), 90-day expiry, scopes `snapshots,product_read,track,sightings` | read/track products, sync the list page you opened, send sightings | cookies (no `cookies` permission), passwords, session storage |
| Cron (`/internal/*`) | GitHub Actions | `PP_CRON_SECRET` (`X-Cron-Secret`) | start a collection run | user data |

Rules that don't change: no Amazon password in the database; no copying of your normal browser
profile or cookies; device verification and captchas are handed to you, never bypassed; tokens
never appear in logs or diagnostic exports; the agent profile (`~/.pricepilot/amazon-profile`)
is treated as a password; `release.py` refuses databases, sessions, profiles and logs in the zip.

## Quick start

```bash
cd backend
python -m venv .venv && . .venv/bin/activate      # Windows: see docs/WINDOWS.md
pip install -r requirements-dev.txt
cp env/local-windows.env .env                       # or env/docker.env, env/production.env, env/validation.env
python -m pytest -q
uvicorn app.main:app --port 8000                    # docs at http://localhost:8000/docs
```

`backend/.env` is read automatically; real environment variables override it. The first log line
prints the effective configuration with secrets redacted (`python -m app.admin config` does the same).
Default collector: `amazon_http`. Docker: `docker compose up --build` (Postgres).

Operator commands: `python -m app.admin list-users | create-user EMAIL | delete-user ID --confirm | retention | config`.
For a public server set `PP_ALLOW_REGISTRATION=false` or `PP_INVITE_TOKEN`.

## Validate before trusting it

```bash
python -m validation.validate_sources --products validation/products.csv --check
python -m validation.validate_sources --products validation/products.csv --rounds 2 --dump-html pages/
```

Use a **mixed-category** list (books in several formats, electronics, fashion with a chosen
size/colour, home, beauty, grocery, a third-party-only item, an out-of-stock item). Fill
`expected_price`, `expected_lowest` and `category` from the Amazon app at the same moment. The
report gives three verdicts (collection, buy-box accuracy, cheapest-offer accuracy) overall and
per category. The pass bar is ≥90% usable and ≥95% within 1%.

## Main endpoints

| Endpoint | Purpose |
|---|---|
| `POST /users` | create an account (API key shown once) |
| `GET /me`, `PATCH /me`, `POST /me/api-key/rotate`, `GET /me/export`, `DELETE /me?confirm=DELETE` | account |
| `POST /products`, `POST /products/import`, `GET /products`, `GET /products/{id}` | tracking, dashboard, history |
| `GET /products/{id}/checks` | per-check log: stages, offers reported/parsed, rejection reason |
| `POST /sync/agents`, `POST /sync/agents/{id}/rotate` | agent / extension credentials |
| `POST /sync/snapshots`, `GET /sync/status` | list sync; partial reads list *unconfirmed* members |
| `GET /ext/whoami`, `GET /ext/sync-status`, `/ext/product/{asin}`, `/ext/track`, `/ext/sightings` | extension |
| `GET /status`, `GET /alerts` | collector health, notification queue, alert history |
| `POST /internal/run-checks`, `/internal/sync-wishlists` | external cron |

## Next

1. Re-run the mixed-category validation and the agent `login` on 6.3, and send `report.md/json`
   plus the dumped pages of failures, so the RECONSTRUCTED fixtures can be replaced with real captures.
2. Android app (Kotlin + Compose): share-intent → `POST /products`, FCM → `POST /devices`.
3. Web dashboard (Next.js), then Firebase Auth in place of API keys.
