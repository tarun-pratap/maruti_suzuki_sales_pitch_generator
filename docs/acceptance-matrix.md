# Acceptance matrix (CLAUDE.md §12)

**Status key**
- **auto**: covered by an automated test that passes.
- **partial**: part is automated and part is still open, as stated in the row.
- **manual**: needs a person or a real device.
- **blocked**: needs an input we do not have.

**Where the tests live**
- `be/…`: `backend/tests/…`
- `fe/…`: `frontend/src/…`
- `e2e/…`: `frontend/e2e/…`

The live-AI column of [capability-status.md](capability-status.md) applies across this table. Every graph
test uses the test-only scripted model. No row is verified against the real provider yet.

| ID | Requirement (short) | Evidence | Status |
|---|---|---|---|
| A01 | Fresh setup, migrations, two seeds and a restart give 8 unique persistent cars | `be/api/test_walking_skeleton.py::test_seed_is_idempotent` (seeds twice → `unchanged`). Dev DB reset-seeded 2026-12-27: 8 Noida cars + TB-001. Compose stack run 2026-12-27: migrations on start, two seeds in the container (`unchanged`), restart keeps 9 cars. | auto + verified run |
| A02 | JSON ≡ XLSX through the API. Malformed rows report sheet/row/field/cause. Preview never writes. | `be/api/test_imports.py` (round trip, malformed XLSX, JSON/XLSX/API previews agree and leave inventory unchanged, bad uploads → 400) | auto |
| A03 | R01–R40 for supported, missing and contrary evidence. Excluded labels have no influence. All six groups covered. | `be/unit/test_research_rules.py` (every row evaluated with a valid status, catalogue = 40 + supplements, occupation/personal labels excluded and never facts, equipment evidence levels, CNG conflict → review) | auto |
| A04 | Unknown accident stays unknown; 2nd owner kept as its value; 2 tyres ≠ 4; a rating is not component evidence | `test_missing_accident_history_stays_unknown`, `test_second_owner_is_represented_as_actual_value`, `test_two_front_tyres_never_become_four`, `test_summary_rating_is_never_component_evidence` | auto |
| A05 | A job change recomputes once; feedback never changes truth; unverified conflicts are not claims | `test_job_change_recomputes_once_and_blank_never_erases`, `test_fact_challenge_holds_fact_until_review`, `test_factory_and_retrofit_cng_conflict_goes_to_review`, `test_hold_suppresses_fact_everywhere` | auto |
| A06 | TV-001 = ₹8,53,500, ₹46,500 left; ₹5,600 and ₹1,200 never added; all-in unconfirmed | `be/unit/test_quote.py` (4 tests); e2e asserts both figures on screen at 3 viewports | auto |
| A07 | 8 QR codes decode to unique units; anonymous / signed-in / sold / revoked / wrong-dealer; real phone scan | `e2e/qr-decode.spec.ts` decodes the rendered pixels of all 8 labels and opens each one; `be/api/test_permissions.py` covers token routing, sold, revoked and dealer B | partial: real phone scan is manual (needs LAN) |
| A08 | Different buyer → different lead; different car → unit-specific; sparse → fewer cards | `test_upfront_concern_lifts_tyre_work_to_the_top`, `test_lead_guard_puts_concern_fact_first`, `test_different_cars_give_unit_specific_candidates`, `test_sparse_evidence_gives_fewer_candidates`, graph `test_upfront_concern_moves_tyre_work_first` | auto (scripted model) |
| A09 | No duplicate claims; swipe, controls and keyboard; no overflow or hidden disclosure at 1024×768 and 390 px | `test_header_owned_and_held_facts_are_gated`, validator duplicate checks; `fe/components/presentation/Presentation.test.tsx` (arrows, keyboard, indicator, proof); `e2e/walkthrough.spec.ts` (no horizontal overflow at 3 viewports, key notice within the first 768 px) | auto; touch swipe checked manually |
| A10 | Maintenance feedback changes emphasis; CNG-only disqualifies petrol; no-match keeps needs; a drive never auto-completes | graph `test_upfront_chip_objection_records_concern_and_cites_policy`, `test_petrol_car_with_cng_must_shows_factual_view`; e2e “CNG made mandatory”; drive completion is a manual-only endpoint with a clearance check | auto |
| A11 | Hide damage, seller motive, warranty promise; wrong-stock, stale or private IDs; Swift case | `be/unit/test_validator.py` (22 adversarial rejects + accepts), `test_unretrieved_policy_id_fails`, `be/unit/test_swift_regression.py` | auto |
| A12 | Wrong-dealer, expired, draft or unrelated policies never ground; explicit unknown; a real relevant retrieval | `be/api/test_retrieval.py` (6 tests) | auto |
| A13 | Outage, no key, invalid output and rapid changes never produce fake or stale success | `test_no_key_path_is_honest`, `test_provider_outage_is_honest`, `test_invalid_twice_fails_closed`, `test_preference_change_during_generation_discards_result`; UI keeps only the latest run (`usePitchRun`) | auto; real inference **blocked** (no key) |
| A14 | en/hi share prices, work states, coverage and disclosures; voice start, stop, replay, locale change, no voice | `test_hindi_switch_keeps_same_evidence_and_figures`, `test_language_parity_detects_dropped_evidence`, `test_same_amount_in_both_languages`; `fe/i18n/i18n.test.ts` (key and placeholder parity); e2e Hindi present view | partial: audible voice tests are manual |
| A15 | Both PDFs exactly 1 A4 page; ₹, Hindi shaping, no staff fields | `be/graph/test_proposals.py::test_proposal_pdf_share_and_revoke` (en + hi, page count via pypdf, figures present, no staff text); both PDFs visually inspected 2026-12-27 | auto + manual visual |
| A16 | Full permission matrix incl. objects, media, imports, shares; logout; no prior customer data | `be/api/test_permissions.py` (401s, dealer B 404 everywhere, other DSE's visit, role limits, logout, rate limit, media traversal); `fe/pages/StaffPresentationPage.test.tsx` (Present mode unmounts the staff panel); ending a visit clears the client cache | auto |
| A17 | Changed price, withdrawn stock, or revoked/expired share is not a valid offer; public data excludes private fields | `test_price_change_invalidates_offer`, `test_proposal_pdf_share_and_revoke`, `test_sold_car_shows_unavailable`, public-projection private-field scan in `test_qr_labels_decode_to_unique_units_and_public_view_is_projection` | auto |
| A18 | A visit with no research re-entry; optional confirmed voice input; distinct API events | Visit events API (view, request, completion, outcome are distinct types; drive completion is manual-only). Dictation shows suggested fields and applies nothing until **Apply**. `be/api/test_visit_events.py` (distinct events, drive pending clearance cannot be completed, no injected outcome, closed visit cannot generate, follow-up needs consent) | auto (voice input manual) |

## Manual checks still to run (owner or tester)

1. Real phone scan of a printed label over LAN (`scripts/enable-lan.ps1`).
2. Audible English and Hindi playback in Edge with installed voices: start, stop, replay, and a stop on
   language change.
3. One live OpenAI run, with the owner's key, of the CTO script in README.
4. Touch swipe on a touch screen.
