# True Value AI Sales Copilot — fictional local demo

A tablet-first app for a showroom sales executive (DSE): one page shows why **this** pre-owned car, in its
recorded condition and at its quoted price, fits **this** buyer. Every claim links to evidence. Disclosures
can never be ranked out of view.

**Fictional demo.** All dealers, cars, prices, policies and people are invented. Nothing here is a real
listing, a real offer or Maruti Suzuki policy. Everything runs on your machine. Nothing is deployed publicly.

- Specification: [CLAUDE.md](CLAUDE.md)
- Decisions: [docs/decisions.md](docs/decisions.md)
- Progress: [docs/progress.md](docs/progress.md)
- Acceptance tests A01–A18: [docs/acceptance-matrix.md](docs/acceptance-matrix.md)
- What is verified, simulated, failed or untested: [docs/capability-status.md](docs/capability-status.md)

## How it works

1. **Import (no AI needed).** JSON, XLSX or the JSON API pass through one validation pipeline: preview →
   commit → research. Python rules evaluate the 40-example local catalogue plus supplements. They produce
   reusable evidence-linked facts and a separate list of mandatory disclosures.
   - This is **not** the official 52-field dictionary.
2. **Visit (AI).** A LangGraph workflow ranks the verified facts for the buyer: 40% relevance, 25%
   distinction, 20% evidence quality, 15% demonstrable benefit.
   - The OpenAI model chooses up to five hooks and writes the story.
   - The model writes figures only as placeholders. The backend fills in every amount, date and km.
   - A deterministic validator runs, then a separate semantic check, then one repair attempt.
   - If the output is still invalid, the run **fails closed**. The factual page always stays usable.
3. **Present.** One responsive page carries the identity, price basis, notices, hook carousel, story,
   condition and costs, records, and actions. Present mode drops every staff field; the server sends the
   customer projection only.
   - English and हिन्दी, browser voices, one-page A4 PDF, expiring share links, and QR labels.

## Requirements (Windows)

| Tool | Version used | Notes |
|---|---|---|
| Docker Desktop | 28 | PostgreSQL 16 runs in Compose on `127.0.0.1:5434` |
| uv | 0.13 | Installs and runs Python 3.12 for the backend |
| Node.js | 24 LTS, npm 11 | React 19 + Vite 8 frontend |
| Microsoft Edge | current | Staff browser (speech, voices, camera on `localhost`) |

## Setup and launch (PowerShell, from the repository root)

```powershell
.\scripts\setup.ps1        # .env with a fresh SESSION_SECRET, deps, Chromium, DB, migrations, seed, SPA build
.\scripts\dev.ps1          # DB + API (127.0.0.1:8000, reload) + Vite (127.0.0.1:5173). Ctrl+C stops both.
```

If scripts are blocked, run `Set-ExecutionPolicy -Scope Process Bypass` first.

| URL | What |
|---|---|
| http://localhost:5173 | Staff app (dev). Use `localhost`: the camera and speech need a secure context. |
| http://127.0.0.1:8000 | API plus the built SPA, used for QR and proposal links |
| http://127.0.0.1:8000/docs | OpenAPI docs |

**Compose only:** `docker compose up -d --build`, then `.\scripts\reset-seed.ps1 -Docker`. The app runs on
http://127.0.0.1:8000 and applies migrations on start.

### Demo users (local only)

The password for all of them is `DEMO_PASSWORD` from `.env`. The default is `TrueValue-demo-2026`.

| Email | Role |
|---|---|
| dse@demo.local, dse2@demo.local | DSE, Noida (fictional) |
| reviewer@demo.local | Inventory reviewer |
| manager@demo.local | Dealer manager |
| admin@demo.local | Platform admin (no inventory or visit access) |
| dse-b@demo.local, manager-b@demo.local | Second test dealer (isolation tests) |

### Reset and seed

`.\scripts\reset-seed.ps1` wipes the data and reloads it. `.\scripts\reset-seed.ps1 -Keep` re-runs the
idempotent seed; a second run reports `unchanged`. Fixture dates follow `REFERENCE_DATE` (default
2026-12-27).

## AI credentials (supplied privately by the owner)

Put these in `.env`, which is never committed. Keys stay on the server and never reach the browser bundle.

```
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-5.4            # capable model: hook selection + composition
OPENAI_FAST_MODEL=gpt-5.4-mini  # small model: need extraction, objection classification, semantic check
OPENAI_REASONING_EFFORT=low
OPENAI_FAST_REASONING_EFFORT=low
```

Other tested-available pairs are listed in `.env.example`. Restart `dev.ps1` after editing `.env`; the API
reads it only at start-up.

- Both models must support strict JSON-schema structured output.
- Inference is billed to the key owner.
- Without a key the app says *“AI pitch is not configured”*. Facts, disclosures, prices, QR and records all
  still work. Proposal creation stays disabled until a validated revision exists. No pitch is ever faked.
- Opt-in live check of the CTO path (a few cents): `cd backend; $env:LIVE_AI="1"; uv run pytest -m live -s`.
  It prints the generated hooks and story so you can judge them.

## Tests

```powershell
.\scripts\test.ps1          # ruff + pytest (backend), type-check + vitest (frontend)
.\scripts\test.ps1 -E2E     # + Playwright (start .\scripts\dev.ps1 in another window first)
```

- **Backend tests** use a separate `truevalue_test` database and force an empty OpenAI key. A scripted fake
  model exists only under `backend/tests/`.
- **Playwright** runs at 1024×768, 768×1024 and 390×844. It decodes the eight printed QR codes.
- **Known Windows quirk:** run frontend tests from a path with an upper-case drive letter (`C:\...`). Vitest
  loads itself twice when the shell reports `c:\...`, and every suite fails with *“failed to find the current
  suite”*. The scripts normalise this.

## CTO demonstration (five minutes)

1. Sign in as `dse@demo.local`, then choose **New visit → Help me explore**. Tap:
   - Brezza
   - ₹9,00,000 *before insurance incl. transfer*
   - CNG *prefer*
   - family & luggage space
   - under *More*: daily commute, weekend family trips, 50 km

   Then choose **Show matching cars**.
2. Open **TV-001**. In **DSE tools → Research summary**, open **Vehicle preparation**. Expand R07 (tyres) to
   its source (JOB-421).
3. Back on the car, choose **Present**, then **हिन्दी**, then **Listen** (needs a Hindi voice, see below).
   The first card and the story's boot check are on screen.
4. Exit Present. In **DSE tools**, tap *“Wants no spend right after buying”*. The tyre work moves to card 1,
   while price, tyre count and buyer costs stay the same.
   - Open TV-002 (petrol) from **Matching cars**.
   - Choose **Edit needs**, set CNG to **Must** and save. TV-002 now shows a plain mismatch and is no longer
     promoted.
5. Return to TV-001:
   - **Save proposal** → **Download PDF**, plus a share link with its preview.
   - **Record test-drive preference**: it stays *pending clearance* and nothing is confirmed.
   - For the no-match case, start a **separate** visit with an impossible budget and offer a consented
     follow-up.

Steps 3–5 need an OpenAI key for the personalised pitch. Without one, the same screens show the verified
records and an honest “not configured” notice.

## Voices

- **Browser TTS only.** A voice is used only when it exactly matches the language (`hi-IN` or `en-IN`).
  Hindi never falls back to English, and the button says when no voice is installed.
- **Hindi on Windows:** Settings → Time & language → Language & region → add **Hindi (India)** with
  *Text-to-speech*. Edge also offers “Online (Natural)” voices; these are cloud voices from Microsoft, and the
  app labels them as such.
- **Dictation** is push-to-talk. It uses the browser's speech recognition, which in Edge and Chrome sends
  audio to the vendor's cloud. The app shows that notice, never records continuously, and applies nothing
  until the DSE confirms the suggested fields.
- **Server speech (OpenAI TTS)** is not implemented. See capability-status.

## QR labels and phones (LAN)

- **Printing:** `.\scripts\print-qr.ps1` opens the eight-label sheet; print from Edge. Labels hold only an
  opaque, revocable token and a short stock reference.
- **Default:** codes point to `PUBLIC_BASE_URL` (`http://127.0.0.1:8000`). A phone cannot open that: it is
  the phone itself.
- **For phone scans** on the same Wi-Fi, run `.\scripts\enable-lan.ps1` deliberately. It edits `.env` only,
  and prints the firewall command for you to run as Administrator (Private networks only). Then restart with
  `.\scripts\dev.ps1 -Lan` or `docker compose up -d app`.
- **Limits:** phones reach only the public car and proposal pages, over plain HTTP. Native share and
  clipboard need HTTPS, so phones fall back to PDF download and a selectable link. Staff screens stay on the
  laptop. HTTPS for real DSE tablets is deferred and needs the owner's decision.

## PDF

Proposals render with Playwright Chromium from the validated revision. Noto Sans and Noto Sans Devanagari
(OFL, in `backend/app/assets/fonts/`) are embedded, so no system fonts are needed for ₹ or Hindi shaping.
Optional content is pruned before anything shrinks. Export is blocked with a reason if the mandatory content
cannot fit on one A4 page. The page count is checked on every render.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Psycopg cannot use the 'ProactorEventLoop'` | Start uvicorn with `--loop app.loops:selector_loop` (`dev.ps1` does). |
| Database container won't start (script stops after 60 s, or even `docker run` hangs) | Docker Desktop is stuck: tray icon → Restart (or `docker desktop restart`), wait for “Engine running”, rerun `dev.ps1`. Data is kept in the `pgdata` volume. |
| Port 5434 or 8000 busy | Stop the other process; this project never uses 5433. |
| `alembic` errors after pulling | `cd backend; uv run alembic upgrade head`, then `.\scripts\reset-seed.ps1`. |
| “AI pitch is not configured” | Add the three OpenAI variables to `.env` and restart the API. |
| “AI pitch temporarily unavailable” | Provider timeout, quota, auth or outage. Retry; the factual page stays valid. |
| PDF export fails on Windows | `cd backend; uv run playwright install chromium`. |
| QR opens nothing on the phone | `PUBLIC_BASE_URL` is still localhost → `enable-lan.ps1`, firewall rule, same Wi-Fi. |
| No Hindi voice | Install the Hindi speech pack (see Voices). The text stays fully usable. |
| Vitest: “failed to find the current suite” | Run from `C:\...` (upper-case drive). |

## Layout

```
backend/   FastAPI app (app/modules/*: identity, inventory, research, visits, ai, proposals, public),
           migrations, fixtures (JSON, XLSX, field guide, illustrations, policies), tests
frontend/  React + TypeScript: src/pages, src/components/presentation, src/i18n (en/hi), e2e (Playwright)
scripts/   PowerShell setup, dev, reset-seed, test, enable-lan, print-qr
docs/      decisions, progress, acceptance matrix, capability status
```
