# Capability status (2026-12-27)

What each status means:
- **verified**: it ran for real on this machine.
- **simulated**: exercised only with the test-only scripted model or synthetic inputs.
- **failed**: tried, and it does not work yet.
- **untested**: not exercised.

The dealer data, the official 52-field dictionary, comparison bands, coverage terms and correction approvers
are all **unknown**. Everything shown is fictional.

| Capability | Status | Evidence / note |
|---|---|---|
| Import JSON / XLSX / API → preview → commit, idempotent | verified | pytest `test_imports.py`; dev seed run twice → `unchanged` |
| Research engine: 40 local examples + supplements, six statuses | verified | `test_research_rules.py`, `test_swift_regression.py` |
| Candidate facts, disclosures, holds, corrections with audit | verified | rules + graph + permissions tests; review UI exercised manually |
| Hybrid ranking and lead guard | verified (deterministic) | `test_ranking.py` |
| Quote and affordability (TV-001 ₹8,53,500 / ₹46,500) | verified | `test_quote.py`; on screen in e2e at 3 viewports |
| LangGraph workflow: routing, fail-closed, stale rejection, objections, language, fact challenge | simulated | graph tests with the scripted model under `backend/tests/` only |
| **Live OpenAI inference** (select_hooks, compose, interpret, classify, semantic check) | **untested — blocked** | No `OPENAI_API_KEY` supplied. Must not be called verified until a real authorized call succeeds. |
| No-key, outage and invalid-output behaviour | verified | API + graph tests; UI shows the localized “not configured / unavailable” states (screenshots) |
| Deterministic validator (amounts, quantities, status, cost words, absolutes, coverage, service scope, parity) | verified | 22-case adversarial corpus + accepts |
| Policy retrieval (metadata filter + FTS + en/hi/Hinglish aliases) | verified | `test_retrieval.py` |
| Role-based access, dealer isolation, CSRF, sessions, rate limits | verified | `test_permissions.py`. A separate public CSRF cookie fixed a real cross-session bug. |
| Staff UI: home, capture, matches, presentation, DSE panel, research, imports, review, manager, admin, QR | verified (no AI) | Playwright walkthrough + screenshots at 1024×768, 768×1024, 390×844; no horizontal overflow |
| Present mode without staff DOM | verified | vitest page test + e2e |
| Hook carousel, story and objection reply UI with a real pitch | simulated | Component tests with a test-only pitch fixture. Not seen with live model output. |
| Hindi UI and customer copy (static strings) | verified | i18n parity test; Hindi Present view screenshot; Hindi PDF inspected |
| Hindi AI copy | simulated | Scripted model only |
| Browser TTS (exact-locale voice, never English for Hindi) | untested (audible) | Logic implemented; no audible test recorded on this machine |
| Push-to-talk dictation + confirm-before-apply | untested (audio) | UI and the interpret endpoint exist; interpret needs a live key |
| OpenAI server TTS (opt-in) | not implemented | Deferred (“can wait” in the approved plan) |
| One-page A4 PDF, en + hi, embedded Noto fonts | verified | pytest page count = 1; both PDFs inspected visually |
| Share links: expiry, revocation, supersession, public media route | verified | `test_proposals.py` |
| QR labels: 8 unique, decodable, revocable | verified (same machine) | e2e decodes the rendered pixels of all 8 labels and opens each URL |
| Real phone scan over LAN | untested | Needs `enable-lan.ps1` + firewall rule + same Wi-Fi |
| Docker image (`backend/Dockerfile`: API + SPA + Chromium) | verified (build) | `docker compose build app` succeeded after adding `libatomic1` |
| Compose stack (A01) | verified | After a Docker Desktop restart: `docker compose up -d app` → migrations applied, health ready; seed in the container twice (second run all `unchanged`); restart → 9 cars persisted; SPA served on :8000; en + hi PDFs rendered in the Linux container, 1 page each |
| LAN HTTPS for DSE tablets | not built (deferred) | Owner decision Q1; raise again before adding |
