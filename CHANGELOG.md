# Changelog

Current status and setup: README.md. Older notes are kept as written at the time.

## 6.3.0: reliability release (6.2.0 audit)

No new product features; no database reset (one additive migration, SQLite backup first).

**P0: login, Saved for Later, offer identity**
- **Agent login no longer crashes.** It used to open the Cart right after you pressed Enter, while Amazon was still redirecting ("navigation interrupted by another navigation"). `login` now polls the sign-in state, waits for the URL to settle, retries interrupted navigations (`safe_goto`) and only then opens the Cart. Exit codes: 0 signed in, 2 not ready (profile kept), 3 browser failed to start.
- **Sign-in states are classified, never bypassed:** captcha, device verification (`/ap/cvf`, "verifying your device"), OTP, access denied, signed out, signed in. Anything that needs you is reported as `needs_attention`; the agent waits for you to finish it in the window.
- **Edge by default on Windows** (`init --browser msedge|chrome|chromium`), with the agent's own profile. Your normal Edge profile and cookies are never copied.
- **Saved for Later loading** needs a stable item count over 3 polls with no "has more" flag and no spinner. Amazon's loading error triggers at most 2 reloads and then a *partial* result with the reason, never "complete".
- **Format/edition identity, in Python and JS.** The product page's format (Paperback, Hardcover, Kindle…) must match the offers panel's. A mismatch (the WF3 case: Paperback page ₹1,469, Hardcover panel ₹2,759) is `variant_mismatch` with no lowest offer. A panel that doesn't state its format, when the page does, is `identity_unverified`. A card for another format is excluded.
- **Complete panels only.** Offers reported vs parsed are recorded (`check_logs.offers_reported/offers_parsed`); if Amazon reports more offers than were read, the comparison is `incomplete` and no verified lowest is claimed.
- **The extension got the 6.2 offer-price fix.** Its JS parser still read only `.a-offscreen` (the likely cause of "no verified cheapest offer" in the live popup). It now reads hidden input, accessibility label, `.a-offscreen` and whole+fraction, rejects conflicts, and applies the same format and count rules.
- **PIN enforcement.** A price Amazon computed for a different PIN than yours is rejected (`pin_mismatch`); a page that shows no PIN keeps its buy box but no verified cheapest offer (`pin_unverified`).
- **Delivery wording:** "above ₹X", "eligible orders", "for Prime members", "on first order" are conditional unless the item clears the threshold.
- **Digital formats** (Kindle, Audible) are single-seller: buy box = lowest, delivery 0, no offers fetch.
- **Variant not selected** (size/colour pickers with no price) and **gift cards** are reported as such instead of "no price".

**Shared regression corpus.** `backend/tests/fixtures/corpus.json` lists expected outputs (buy box, format, PIN, panel status, offers reported/parsed, lowest seller and total, each offer's confidence and exclusion). `tests/test_corpus.py` and `extension/tests/corpus.test.js` both assert it, so the two parsers can't drift.

**Extension**
- `GET /ext/whoami`: token kind, scopes, expiry, server version. Options → **Test connection** checks each scope.
- 401 ("token invalid, expired or revoked") and 403 ("this token isn't allowed to do that…") are now different messages.
- Popup **Diagnostics**: page vs panel format, offers parsed/reported, buy-box source, PIN, and every offer with its exclusion reason.
- Popup explains *why* there's no verified cheapest offer (other edition, panel format unknown, not all offers loaded…).
- **Load all saved items** scrolls the Cart page you have open (no clicks) using the agent's completion rule.
- Previously synced items a partial read didn't see are listed as **unconfirmed** (kept, never removed) in the popup, `/sync/status` and `/ext/sync-status`.

**Accounts and credentials**
- `GET /me`, `POST /me/api-key/rotate` (old key stops immediately; agent/extension tokens unaffected).
- `python -m app.admin list-users | create-user | delete-user ID --confirm | retention | config`, e.g. to remove the duplicate placeholder account.
- Registration control: `PP_ALLOW_REGISTRATION=false`, or `PP_INVITE_TOKEN` (sent as `X-Invite-Token`).
- Agent `migrate-token` moves a config-file token into the OS keychain; `keyring` is in `agent/requirements.txt`.

**Data**
- Retention job (daily, leased): offer observations 90 d, check logs 60 d, sightings 90 d, audit 365 d. Price history is never deleted; rows older than 400 d are compacted to each day's low and high.
- "30-day low" only with ≥29.5 days of history **and** no gap over 24 h; otherwise "lowest observed in N days".

**Configuration**
- `backend/.env` is loaded automatically (real environment variables win). Profiles in `backend/env/`: `local-windows`, `docker`, `production`, `validation`.
- The default collector is `amazon_http` everywhere (it was `amazon_page` in code but `amazon_http` in docs).
- The effective configuration (secrets redacted) is logged at startup; `python -m app.admin config` prints it.
- Validation CSV gains a `category` column; the report breaks accuracy down per category.

**Windows / hygiene**
- Every text read/write names `encoding="utf-8"` (tests failed on Windows' cp1252 default with ₹). `tests/test_hygiene.py` enforces it; CI adds a `windows-latest` job.
- One version source for the API (`app/__init__.py`); `release.py` also checks the README mentions the version and refuses agent profiles, storage states and logs in the zip.

## v6.2: reliability release (6.1.1 audit)

No new product features. This release fixes the data pipeline the audit showed failing in live runs. **No database reset:** the migrations upgrade 6.1.1 data, and a SQLite backup is taken first.

**Release blockers (audit P0):**
- **Validation CSV contract (1.1).** The loader used to read only a `product` column and silently skipped anything else, so a CSV with `asin` produced an empty run ("No products to test").
  - Now `asin` is canonical and `product` (URLs or short links) is an explicit alternative. Exactly one must be present.
  - Unknown columns, duplicates, malformed rows and an empty list stop the run *before* anything is fetched.
  - `--check` prints exactly what would run.
- **Offer prices (1.4/1.5).** The confirmed cause of "lowest offer found: 0": offer prices were read only from `.a-offscreen`, which was empty on the real Gotham card.
  - Each card is now read from four sources: the hidden input, the accessibility label (`.aok-offscreen.apex-pricetopay-accessibility-label`), `.a-offscreen`, and whole + fraction. They must agree, or the offer is rejected.
  - Reading is strictly per card, MRP is skipped, and a buy-box card that can't be read falls back to the page's buy box.
  - ₹716.46 + ₹32.54 = ₹749.00 ties with a ₹749 free-delivery buy box, and the buy box wins.
- **Ambiguous results (1.2).** Hidden price inputs are now classified by location, so used-copy or other-seller forms aren't counted as the buy box. A plausible cause of the 6 ambiguous results, to be confirmed on the real pages. Every candidate also records its element path.
- **Acceptance stages (1.3).** Each result reports `fetch_success → product_verified → buybox_evidence (two_sources | single_source | weak) → price_accepted`, plus the rejection reason.
  - Only accepted prices enter history.
  - A page that doesn't state its ASIN, or a price found only via page-wide fallbacks, is **not** accepted.
- **Identity and edition (1.6).** The page ASIN must equal the requested one. The edition (Paperback, Hardcover…) is recorded, and a different edition later under the same ASIN is rejected.
- **Price changes between reads (1.7).** Any change backed by a single price source is read a second time and accepted only if the re-read agrees (the 1,466 → 1,460 case). Two-source changes are accepted directly.
- **Saved for Later (3.x):**
  - The compact cart flyout is recognised: cart only, never complete, and never sends a Saved for Later snapshot.
  - Products are taken from `data-itemtype` containers, so action links aren't counted.
  - `data-has-more-items="true"`, `data-page` and Amazon's "Sorry, there was a problem…" each make the sync **partial**, with the reason shown. A partial sync never removes anything.
  - Quantity 0 still counts as present.
  - The agent scrolls the list to load more batches.
  - Sync states are `complete | partial | failed | needs_user_action`.
- **Notifications (8).** Pushes move through `pending → queued (quiet hours) | retrying (backoff 5 min / 30 min / 2 h) → accepted | failed`, plus `logged_only` and `no_devices`. "Delivered" is never claimed. Queued pushes survive restarts. Quiet hours are set with `PATCH /me {"quiet_start":"22:30","quiet_end":"07:00"}`.

**Reliability (audit P1):**
- **PostgreSQL** is tested for real (`tests/test_postgres.py`, against a `postgres:16` service in CI): a fresh install matching the models, a downgrade to empty and upgrade again, a v5 → latest upgrade with data, an 8-thread lease race, unique constraints and a full API flow. It found and fixed one defect: rolling back left Postgres enum types behind, so upgrading again failed.
- **Per-product lock:** a "check now" and a scheduled run can't check the same product at once.
- **Per-check log:** `GET /products/{id}/checks`.
- **`/status` additions:** `collector_health` (accepted rate over 24 h, rejection reasons, last good and bad check), notification queues and the next due run.
- **Scheduler:** catches up after a restart and flushes queued pushes every 10 minutes.
- **Credentials:** `POST /sync/agents/{id}/rotate` replaces a token and revokes the old one immediately.
- **Agent:** a single-instance lock, so a manual and a scheduled sync never overlap; owner-only permissions on the config file (`icacls` on Windows); and the token is never printed.
- **Recommendations** won't judge a price older than the stale threshold, even when the target is met.
- **Extension:** cart parsing matches the backend, popup buttons can't double-submit, API calls time out after 15 s, and there are popup and background interaction tests (21 JS tests).

**Fixtures marked "RECONSTRUCTED"** (`aod_gotham_live_structure.html`, `cart_sfl_partial.html`, `cart_compact_flyout.html`) are built from the audit's description of your real captures, not the captures themselves. Replace them with the sanitized originals when available.

**Deliberately not done (audit P2):** the Android app, the web dashboard, Firebase sign-in and price-history retention. At 20–100 products, history growth isn't a problem yet, and lows are never deleted.

## v6.1.1: release hygiene

- **WAL-safe backup.** The pre-migration backup now uses SQLite's online backup API instead of a file copy. In WAL mode, a plain copy loses recently committed rows that are still in the `-wal` file. A test reproduces that situation, and the backup is integrity-checked.
- **Backup contents are tested.** The tests now open the backup and confirm it's still a restorable v5 database: original rows present, v5 revision, v5 schema.
- **One version everywhere: 6.1.1.** That covers `VERSION`, the extension manifest, `package.json` and the lockfile, the agent heartbeat and the API.
- **`python release.py` builds `dist/pricepilot-<version>.zip`.** It refuses to build if the version numbers disagree, or if caches, `.pyc` files, `node_modules`, databases, backups, sessions or dumped pages would end up in the zip. CI runs it too. `.gitignore` covers the same files.
- **Fixtures use the placeholder PIN 999999.** The 9 series is reserved for the Army Postal Service, so it matches no civilian address. Set your real PIN with `PATCH /me`.

## v6.1: verification fixes

- **Schema drift fixed:** the model now declares `sync_agents.interval_hours` explicitly as `Double`, matching the migration. SQLAlchemy 2.0.x reported the drift; 2.1 didn't, which is why it passed before. No database change is needed: the column on disk is already `DOUBLE`.
- **Automatic SQLite backup:** a copy is saved as `pricepilot.db.bak-<from_revision>-<time>` before any migration runs. For Postgres, run `pg_dump` yourself first.
- **New test:** a v5 database full of data upgrades to the latest schema, keeps every row, takes exactly one backup, and ends up matching the models exactly.
- **CI (`.github/workflows/tests.yml`):** runs the backend tests on SQLAlchemy 2.0.36 and the latest release, plus the extension tests via `npm ci` from the committed lockfile. `requirements.txt` now bounds SQLAlchemy to `>=2.0.30,<2.2`.
- **Extension tests:** `cd extension && npm ci && npm test` gives 14 tests. `node_modules` isn't shipped, so run the install first.

## v6: browser extension, agent reliability, offer confidence, security

**Upgrade:** no reset needed. v6 is the first schema upgrade by migration: existing v5 data, including agent credentials, carries over on startup.

### Three collection mechanisms, each with its own credential
| Component | Runs | Reads | Credential (revocable independently) |
|---|---|---|---|
| Cloud backend | server | public product pages and offers; Wish Lists shared by link | — |
| Local agent | your computer | Cart, Saved for Later (and optionally private wish lists), on a schedule | `ppa_…` (agent): snapshots and heartbeat |
| Browser extension | Chrome/Edge | only the page you open | `ppx_…` (extension): snapshots, product read, tracking, sightings; 90-day expiry |

Create either one with `POST /sync/agents {"kind": "agent" | "extension"}`. Neither can act as you: managing credentials, wish-list links and your account needs your API key. The computer being off stops only Cart and Saved for Later sync; cloud price checks and alerts keep running.

### Agent reliability
- **`install`** sets up a scheduled run:
  - **Windows:** a Task Scheduler task that runs at logon and every 6 h, catches up on runs missed while the computer was off, runs only with network, never two at once, and runs without a console window.
  - **macOS:** a launchd agent.
  - **Linux:** a printed cron line.
- **Offline queue:** every read is written to disk first (atomically) and uploaded oldest-first. Snapshot IDs make re-sends harmless, entries expire after 48 h, and rejected files are kept in `queue/failed/`.
- **Heartbeat:** sent after each run, with version, session state and queue depth. `/sync/status` shows `online` only from a recent heartbeat, never from the mere existence of a token.
- **Token storage:** the token goes in the OS credential store (Windows Credential Manager / Keychain) when `keyring` is installed.
- **Logs and limits:** logs go to `~/.pricepilot/agent.log`. `status` shows the queue and last run, and `--max-wishlists` reports when lists were skipped.
- **Server-side ordering:** a snapshot older than the newest accepted one for that list is ignored (`stale_snapshot`), and the same `snapshot_id` is applied once (`duplicate`). Removals only ever come from the newest complete snapshot.

### Offer accuracy
- **Each offer has a confidence:**
  - `high`: seller ID known and identity verified (offer ASIN matches, it's the product-page offer, or the panel's buy box matched the page).
  - `medium`: seller ID missing.
  - `low`: identity unverified.
  - `excluded`: used, conditional or unknown delivery, out of stock, or invalid.
- **Only `high` offers can set the cheapest-offer benchmark.** A cheaper offer with lower confidence is shown with a note.
- **Separate "lowest" labels:** `lowest_verified` (the benchmark), `lowest_incl_delivery_any_confidence`, `lowest_displayed_item`, `lowest_conditional` and `lowest_used`.
- **Freshness:** `GET /products/{id}/offers` includes `age_hours` and `live`, so stale offers are never presented as currently purchasable.

### Recommendations
- An "unusually low" BUY_NOW needs the price **confirmed at two checks**. The 30-day-low alert still fires immediately.
- Days without data are counted and disclosed, and lower the confidence.
- The evidence includes coverage, observations and checks per day.
- Urgency never changes the verdict; it only adds context.
- There's no duplicate "Buy now" push after a low alert at the same price.

### Security and data control
- Rate limiting per credential (in-process; use a shared store if you run several instances).
- An audit log of credential, tracking, sync and wish-list actions. It never stores the shared-list URL, and removing a wish-list link also forgets its URL.
- `GET /me/export` returns all your data as JSON. `DELETE /me?confirm=DELETE` deletes your account, tracking, alerts, credentials, sync history, sightings and reports.
- `POST /products/{id}/refresh` checks a product now (10-minute cooldown).
- `POST /products/{id}/report` records "the price shown is wrong". It appears in `/status`, and history is never edited.

**Still not done (at 6.0; quiet hours shipped in 6.2, retention in 6.3):** the Android app, the web dashboard, Firebase Auth, quiet hours, data retention and a shared rate-limit store. **Also unverified:** all page parsing (product, offers panel, cart, wish list) against live Amazon pages. The extension's *Save page for debugging* is the quickest way to get real fixtures.

## v5: Amazon list sync (hybrid), buy-or-wait, migrations

> **One last reset:** delete `pricepilot.db` one more time. From v5 on, the app runs Alembic migrations at startup, so future upgrades keep your history. A pre-v5 database is refused with a clear error rather than damaged.

### How your lists reach PricePilot

| List | Read by | Login? | When |
|---|---|---|---|
| Wish List | the cloud, via its **Shared** link | no | every 6 h (`PP_WISHLIST_SYNC_HOURS`), separate from price checks |
| Cart | `agent/pricepilot_agent.py` on your computer | **you** sign in, in a browser profile on that computer | every 6 h while that computer is on |
| Saved for Later | same agent, same page as the Cart | same | same |
| Private wish lists (optional) | the agent, with `init --private-wishlists` | same | same |

The server never receives your Amazon password, cookies or session. The agent's token can only post list contents (ASIN, title, quantity), and you can revoke it with `DELETE /sync/agents/{id}`; `logout` deletes the local browser profile. Prices are still checked in the cloud from public product pages, without logging in.

**Setup:**
```bash
# 1. In the API (or later, the app): register the agent and add your shared wish list
curl -X POST $API/sync/agents -H "X-API-Key: $KEY" -d '{"name":"laptop"}' -H 'content-type: application/json'
curl -X POST $API/sync/wishlists -H "X-API-Key: $KEY" -d '{"url":"https://www.amazon.in/hz/wishlist/ls/XXXX"}' -H 'content-type: application/json'
curl -X PATCH $API/me -H "X-API-Key: $KEY" -d '{"delivery_pin":"<your 6-digit PIN>"}' -H 'content-type: application/json'
# 2. On your computer
python agent/pricepilot_agent.py init --server $API --token ppa_...
python agent/pricepilot_agent.py login          # a browser opens: YOU sign in (OTP etc.), set PIN, press Enter
python agent/pricepilot_agent.py sync --dry-run # shows what it read; sends nothing
python agent/pricepilot_agent.py run --every-hours 6
```

**Sync rules (`app/services/sync.py`):**
- Membership is tracked per list: `cart`, `saved_for_later`, `wishlist:<id>`, `manual`. A product leaves monitoring only when it's in **none** of them and isn't pinned. Its history is kept (`GET /products?include_inactive=true`).
- A partial read (Saved for Later not fully loaded, a wish list without its end marker) adds items but **never removes** them.
- A suspicious mass removal is **held** instead of applied: a list that suddenly comes back empty, or at least 5 items and half the list vanishing at once. Confirm with `POST /sync/runs/{id}/confirm`.
- If you're signed out, or Amazon asks for an OTP or captcha, nothing changes. `/sync/status` shows `needs_reconnect`; you run `login` again. The agent never types passwords or solves challenges.
- Moves between Cart and Saved for Later are detected. "Stop tracking" (`DELETE /products/{id}`) mutes the product, so sync doesn't silently re-add it.
- Every sync is a `SyncRun` (`GET /sync/runs`). Lists with no successful sync for 24 hours are marked `stale`.

**Risk you accept with the agent:** it automates a signed-in Amazon account. Amazon's Conditions of Use restrict robots and data extraction, and Amazon may flag the account. The agent keeps its footprint small: one cart page per sync, jittered timing, no retries against challenges. Treat its profile folder like a password.

### Buy or wait (`app/recommend.py`)
Each product gets `recommendation: {verdict, headline, reasons, evidence, confidence}`. The verdict is one of:

| Verdict | Meaning |
|---|---|
| `BUY_NOW` | At or below your target price, or a 30-day low seen on 10% of tracked days or fewer. |
| `GOOD_PRICE` | Below this product's typical price. |
| `WAIT` | Above its typical price. The reasons say by how much, and what it usually dips to. |
| `INSUFFICIENT_DATA` | Fewer than 7 days of verified history. Your target price still applies. |

The reasons can also mention:
- the price trend over the last 7 days;
- volatility;
- a cheapest seller who only just appeared;
- your urgency setting;
- low confidence.

The reasons always end by saying it's based on past prices and can't see upcoming sales.

Set targets with `PATCH /products/{id} {"target_price":700,"urgency":"high"}`. Pushes are limited to one per product per check, in priority order: target reached, then the 30-day low, then a change to BUY_NOW.

### Other changes in v5
- **The delivery PIN is recorded on every observation.** Analysis uses only history for the current PIN, so a PIN change starts a fresh series instead of mixing locations. `pin_note` warns when Amazon priced a page for a different PIN than yours.
- **Validation has three independent verdicts:** collection, buy-box accuracy and cheapest-offer accuracy. The overall result passes only if all three do. A missing cheapest offer counts as wrong. `validation/validate_sync.py` compares your actual lists with what PricePilot holds.
- **`GET /products/{id}/sellers`** shows each seller's history. Identity is the Amazon seller ID when the page exposes it, and is flagged `name_only` otherwise.
- **`GET /status`** shows, in one place: stale prices, failing products, offer-panel status, the last price run (and whether it's overdue), sync per list, agent state and push outcomes.

**Not yet:** the Android app, the web dashboard, Firebase Auth instead of API keys, data retention and multiple delivery profiles per user. All come after live validation passes.

## v4: seller offers and the cheapest total price

> **Schema changed again.** Delete `pricepilot.db` before running.

**What changed:**
- **Two price series per product, never mixed:**
  - `buybox`: the featured offer's item price.
  - `lowest_new_total`: the cheapest comparable *New* offer from any seller, **item price plus delivery**.

  `PP_BENCHMARK` picks which series drives lows, scores and alerts. The default is `lowest_new_total`; the other series is still shown.
- **Offers come from the "See all buying options" panel.** That's one extra request per product, with the same politeness, robots, retry and blocking rules. Every listed offer is stored per check (`offer_observations`), along with why it was or wasn't comparable. `GET /products/{id}/offers` shows the latest set.
- **An offer is excluded from the comparison if:** it's used or renewed, it belongs to a different ASIN or edition, it's out of stock, its price conflicts between sources, or its delivery charge is unknown or conditional ("FREE for Prime members", or a free-delivery threshold the item doesn't meet).
- **Bank offers and coupons are listed under `conditional_discounts` and never subtracted.**
- **No cheapest price is stored when the data can't be trusted:**
  - the panel's buy box disagrees with the product page's buy box by more than 1%;
  - the panel lists fewer offers than Amazon says exist;
  - the cheapest New item in the panel is above the page's "New (n) from ₹X" hint;
  - the panel didn't load.

  A gap in the history is better than a wrong low.
- **Parser reconciliation:**
  - When buy-box selectors disagree, the result is `ambiguous` unless the add-to-cart form's hidden price confirms one of them.
  - An embedded-JSON price counts only if the requested ASIN appears in the same JSON object.
- **Validation:**
  - **INCONCLUSIVE replaces "PASS (unverified)"** when fewer than 80% of products have an `expected_price`.
  - A new `expected_lowest` column measures accuracy of the cheapest offer.
  - `--dump-html` also saves the offers pages, and `saved_html` re-parses a dump folder offline.
  - `diagnose.py --offers` prints the full offer table.

**Unverified from here:** the panel's address (`PP_AOD_URL`, `PP_AOD_PAGE_URL`) and its markup are based on how Amazon has served it. If live runs show `offers_status` = error or empty, those are the first things to check, using the dumped `_offers1.html`.

**Cost:** two requests per product. 20 products at 8 s spacing take about 5–6 minutes per run, well within the 25-minute budget.

## v3: fixes from the v2 code review

> **Schema changed.** There are no migrations yet (Alembic is next), so delete your local `pricepilot.db` before running. With Postgres, drop and recreate the database.

**Fixed in code:**

| Review item | Fix |
|---|---|
| 1.2 Unknown price defaults to `primary` | Now `unclassified`, and never chosen on its own. Other sellers' offers ("New (5) from ₹716.46") are labelled `other_offer`. |
| 1.3 Location not reproduced | Every result records the delivery PIN Amazon assumed. `setup_session.py` plus `PP_STORAGE_STATE` let both collectors use your PIN, without logging in. |
| 2.3 Aggregate pass rate hides failures | A product that is never usable in any round now blocks PASS. |
| 2.4 Finding "749" proves nothing | The diagnosis now reports *where* each match is and what kind of price it is. A match outside the buy box (review, recommendation, other format, other seller) no longer counts as a parser bug. |
| 3.2 History import | Repeated submissions are deduplicated (DB unique constraint plus a check). Future timestamps are rejected. |
| 3.3 Coverage ≠ completeness | Each period reports its observation count, its longest gap, and a confidence of low, medium or high. |
| 4.2 Thin 30-day score | The 30-day score now needs 7 days of coverage. Before that, the score is "Not enough data". |
| 4.3 Flat prices | Still scored 50, but flagged `flat`, with the label "No price variation observed yet". |
| 5.1 "30-day low" overclaim | Wording follows tracking length: "Lowest in 12 days tracked" until 30 days are covered. |
| 5.2 Stale prices looking fresh | Last attempt, last success, outcome, failure count, price age and `price_is_stale` are now separate fields. |
| 5.3 LogNotifier marked alerts delivered | **Bug fixed.** Push status is now `logged_only`, `accepted`, `failed` or `no_devices`. "Accepted" is the strongest claim, because FCM's send API can't confirm delivery to the phone. |
| 5.4 Dead FCM tokens | Removed automatically on UNREGISTERED or invalid-token responses. |
| 6.3 Wishlist and cart labels | A product keeps every source it was added from. |
| 6.4 Overlapping runs | A database lease works across workers, instances, the scheduler and cron, and expires if a run crashes. |
| 7.1 / 7.2 Long synchronous runs | `run-checks` returns 202 with a job id, and `GET /internal/jobs/{id}` shows progress. A time budget limits each run; unchecked products go first next time. |
| 7.3 Retries | One retry: Retry-After is honoured (capped at 120 s), otherwise backoff. 403, 429 and 503 count as blocked. Two consecutive blocks stop the run. |

**Deliberately not changed:**
- **Monitoring stays sequential.** Parallel requests would raise the block rate. The time budget handles scale instead.
- **No retention job yet.** About 1.5 M rows a year for 1,000 products is small for Postgres, and the `(product_id, observed_at)` index covers the queries.

**Not code-fixable:** Amazon controlling its markup and its access rules (review items 1.1, 1.4 and 1.5), and the lack of free historical data (3.1). Only live validation runs, repeated over time, can show whether collection holds up.

