# Decision log

Owner-approved (2026-12-27): see the approved plan. Q1 laptop-only staff demo (no HTTPS gateway; LAN HTTPS for
real DSE tablets deferred and must be raised again first). Q2 browser speech recognition with a privacy notice.
Q3 target devices Windows Edge + Android/iPhone phones. Q4 `OPENAI_MODEL` for select_hooks + compose,
`OPENAI_FAST_MODEL` for interpret / classify / semantic check.

Implementer decisions (within approved scope):

| # | Decision | Why |
|---|---|---|
| D1 | uv-managed Python 3.12, `package=false` | LangGraph/LangChain wheel compatibility; host has 3.14 |
| D2 | Postgres on `127.0.0.1:5434` | 5433 is used by another local project; untouched |
| D3 | All SQLAlchemy models in one `app/models.py`, grouped by module | One metadata for Alembic autogenerate; modules still talk only via services |
| D4 | QR token = HMAC(secret, per-label salt); DB stores digest + salt | Labels can be reprinted without storing the token; revocation by row |
| D5 | Model writes `{{FACT.slot}}` placeholders; backend renders every figure | Numbers, dates, km, counts never come from the model; en/hi parity by construction |
| D6 | Fact challenge = global hold until reviewer resolves | Conservative; avoids repeating a disputed claim to other buyers |
| D7 | No R01–R03 usage bands by default | Bands were never supplied; raw km only |
| D8 | Elevator cue stored on the visit, generated with the first pitch only | Spec: once per visit |
| D9 | No LangGraph checkpointer / Redis; runs are asyncio tasks with status in `graph_runs` | Bounded graph, local single process |
| D10 | Validator lexicons versioned (`lex-2026.12-2`); unexpected run errors log class + code locations only | Exception messages may echo customer words |
| D11 | Seed demo password from `DEMO_PASSWORD` env (local default documented in README) | Local demo-only credentials |
| D12 | Tests use a separate `truevalue_test` DB and force an empty OpenAI key; fakes only under `tests/` | No test can reach a provider; stubs restricted to tests |
| D13 | Frontend on TypeScript 7 (`tsgo`); OpenAPI types hand-maintained in `src/api/types.ts` | `openapi-typescript` requires TS 5; types can be regenerated on demand with `npx -p openapi-typescript@7 -p typescript@5` |
| D14 | `pypdf` is a runtime dependency | The one-page check runs on every PDF render, not only in tests |
| D15 | PDF rendering runs Playwright in a worker thread with its own Proactor loop on Windows | psycopg needs the selector loop, which cannot spawn subprocesses |
| D16 | uvicorn on Windows starts with `--loop app.loops:selector_loop` | The default Proactor loop is incompatible with psycopg async (found on first real start) |
| D17 | Free text (notes, reasons, limits) is never shown in the other language; `_free()` shows only the matching `*_hi` field | Avoids English leaking into the Hindi page or PDF while promising parity only where a translation exists |
| D18 | Shared proposals rewrite staff media URLs to a token-scoped public media route that checks gallery membership | Snapshots are immutable; customers must never hit staff endpoints |
| D19 | Public (anonymous) sessions use their own CSRF cookie `tv_pcsrf` | A public QR page opened in a signed-in browser was overwriting the staff CSRF token (found while building the UI) |
| D20 | The presentation component runs under its own i18n instance fixed to the customer's locale | Customer-facing labels follow the customer's language, not the DSE's UI language |
| D21 | Present mode refetches the server's customer projection and unmounts the DSE panel | Staff data is absent from the DOM, not hidden |
| D22 | A pitch is generated automatically only for an eligible car with AI configured and no current revision for (vehicle rev, pref rev, locale); a language switch re-composes the same selection | "Generate only when allowed"; avoids accidental repeat calls and keeps evidence parity |
| D23 | e2e signs in once (storage state) | The login rate limit (10/min/IP) is intentional and was tripping the suite |
| D24 | OpenAI server TTS not implemented in this build | Plan listed it as "can wait"; browser voices with exact-locale matching are implemented; recorded as untested in capability-status |
| D25 | Back-office pages and the zxing scanner are lazy-loaded | Keeps the showroom bundle at about 140 kB gzip |
