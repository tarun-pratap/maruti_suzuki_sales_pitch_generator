# Progress

## 2026-12-27
- Backend foundation: FastAPI app, 29-table schema (Alembic), identity/sessions/CSRF, inventory import pipeline
  (JSON/XLSX/API → canonical bundle → preview → commit), research engine (40 local examples + 6 supplements),
  hybrid ranking, visits/matching/quote, LangGraph pitch graph, retrieval, deterministic + semantic validation,
  public projection, proposals/shares API.
- Seed: Noida demo dealer (8 cars), isolated test dealer B, users for every role, fictional en/hi policy passages
  with expired/draft/wrong-dealer cases. Two seed runs → unchanged (A01 partial).
- Tests: 90 passing (unit: rules, quote A06, ranking A08, validator corpus A11, slots/speech; API: no-key path,
  CSRF; graph with test-only fake model: evidence-linked hook, concern re-ranking, invalid-twice fail-closed,
  outage, CNG-must mismatch).
- Fixed during verification: nullable `actual_value`; a stale empty `lexicons/` package shadowing the lexicon
  module (validator was crashing → every run failed closed); validator gaps found by an adversarial probe
  (written-out ₹ amounts, spelled figures, unsupported warranty words, blanket "no damage", "save", service-scope
  overclaims, usage inference).

- Later the same day: permission matrix, import equivalence, retrieval, QR, proposal/PDF and visit-event tests
  (backend 121 passing before the visit-event file was added); illustrations, sample XLSX + field guide, Swift
  regression fixture; one-page en/hi PDF with embedded Noto fonts.
- Frontend built: login, DSE home, quick capture (chips + push-to-talk with confirm), matches, staff
  presentation with DSE panel / Present mode / share dialog, research prep, imports, review, manager, admin,
  QR label sheet, scanner, public QR page with personalization, shared proposal page. 10 vitest tests, 14
  Playwright tests (3 viewports, decoding all 8 QR codes) passing against the dev servers.
- Found and fixed while running the real app: login bounced back to the sign-in page (stale cached session);
  uvicorn on Windows needs the selector loop for psycopg; public sessions overwrote the staff CSRF token;
  customer labels followed the DSE's UI language; research view showed unrendered `{slot}` templates; e2e
  tripped the (correct) login rate limit; Vitest fails from a lower-case `c:\` path; Docker image needed
  `libatomic1`.
- Scripts (setup, dev, reset-seed, test, enable-lan, print-qr), README, acceptance matrix, capability status.

- Docker Desktop restarted with the owner's go-ahead (it had stopped starting containers). Backend 123 passing
  (incl. visit events). Compose stack verified: migrate on start, seed twice in container, persistence across
  restart, SPA on :8000, en/hi one-page PDFs rendered inside Linux.

## 2026-12-29 — UI revamp (owner request)
- New design system (tokens, global components, inline SVG icon set), restyled shell, login, home, matches,
  needs capture, DSE drawer and the customer presentation (identity hero, notices grid, highlight cards with
  progress segments, story callout, condition tiles, records accordion, floating action dock).
- Same data, same disclosures, same accessible names. Unit 10/10; e2e 12 pass. The QR decode test fails only at
  opening the LAN URL when the API is bound to 127.0.0.1 (run `dev.ps1 -Lan` for that test). Present mode
  is still free of staff text, and 1024×768 and 390px show no horizontal overflow.
- Owner decision: no automatic AI generation. The staff car page shows Generate pitch / Generate in this
  language / Regenerate, and a model run starts only from a tap. Unit test guards that opening a car makes no pitch call.

## Next
- With the owner's private key: one live run of the CTO script; then mark live AI verified or failed.
- Manual: real phone scan over LAN, audible en/hi voices in Edge, touch swipe.
