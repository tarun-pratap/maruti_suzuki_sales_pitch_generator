# Import field guide (fictional demo data)

One validation pipeline serves three channels: the seed JSON (`noida_dealer.json`), an XLSX upload
(`sample_import.xlsx`) and the authenticated JSON API (`POST /api/v1/imports/preview-json`). All three produce
the same canonical record. Every upload is a **preview** first; nothing changes until a reviewer commits it.

## Rules that protect confirmed data

- Records are keyed by **dealer + `stock_id`**. Importing identical content again is a no-op (same content hash).
- A **blank cell never erases** a confirmed value; the preview warns "blank in import; kept previous value".
- A linked record (finding, job, service entry…) **missing** from an import is kept; removing it needs a reviewed
  correction.
- Errors name the **sheet, row, field and cause**. Fix the row and upload again.
- Amounts are whole rupees (integers). Dates are `YYYY-MM-DD`. Lists in XLSX cells are `;`-separated.
- Do not import owner occupation, gender or other personal labels: they are excluded by policy (R09–R12).
- Equipment stores **presence** and **working condition** separately. An untested feature is never a claim.
- A planned or approved job becomes a completed claim only when its `status` is `completed` with a date.

## Workbook layout

| Sheet | One row per | Link |
|---|---|---|
| Vehicles | car (dotted columns such as `vehicle.odometer_km`, `quote.valid_until`) | `vehicle.stock_id` |
| Findings | dated inspection finding | `stock_id`, `id` |
| WorkItems | workshop job (`finding_id` links to Findings) | `stock_id`, `id` |
| ServiceEntries | dated service invoice | `stock_id`, `id` |
| Equipment | installed feature | `stock_id`, `id` |
| Documents | document status (RC, insurance, CNG records…) | `stock_id`, `kind` |
| Inspections | inspection result (summary ratings never prove a component) | `stock_id`, `id` |
| Coverages | warranty / coverage record for this car | `stock_id`, `id` |
| Paint | panel repaint fact (no inferred reason) | `stock_id`, `panel` |
| QuoteLines | quote line; exactly one `vehicle` line per car | `stock_id`, `kind` |
| Media | photo or labelled illustration | `stock_id`, `id` |
| Visibility | per-item audience override | `stock_id`, `item_id` |

Regenerate the sample workbook: `uv run python -m app.modules.inventory.xlsx`

## Fields and allowed values

Generated from the validator's own schema.

### Vehicle

| Field | Type / allowed values | Required |
|---|---|---|
| `stock_id` | str | yes |
| `model` | str | yes |
| `variant` | str | yes |
| `manufacture_year` | int (optional) |  |
| `manufacture_month` | int (optional) |  |
| `registration_date` | date (optional) |  |
| `availability` | `available` \| `reserved` \| `sold` \| `withdrawn` |  |
| `odometer_km` | int (optional) |  |
| `odometer_date` | date (optional) |  |
| `fuel` | `petrol` \| `diesel` \| `cng` \| `hybrid` \| `electric` | yes |
| `cng_origin` | `factory` \| `retrofit` (optional) |  |
| `gearbox` | `manual` \| `amt` \| `automatic` \| `cvt` \| `dct` | yes |
| `owner_count` | int (optional) |  |
| `owner_count_doc_ref` | str (optional) |  |
| `previous_usage` | `private` \| `commercial` \| `demo` \| `fleet` \| `unknown` |  |
| `previous_usage_doc_ref` | str (optional) |  |
| `powertrain` | `ice` \| `mild_hybrid` \| `strong_hybrid` \| `electric` (optional) |  |
| `drivetrain` | `fwd` \| `rwd` \| `awd` \| `4x4` (optional) |  |
| `colour` | str (optional) |  |
| `colour_edition` | str (optional) |  |
| `colour_edition_doc_ref` | str (optional) |  |
| `model_year_distinction` | str (optional) |  |
| `model_year_distinction_doc_ref` | str (optional) |  |
| `sales_status` | `eligible` \| `blocked` \| `pending` |  |
| `sales_block_reason` | str (optional) |  |
| `drive_clearance` | `cleared` \| `pending` \| `blocked` |  |
| `drive_clearance_note` | str (optional) |  |
| `delivery_readiness` | `ready` \| `pending` |  |
| `reason_for_sale` | ReasonForSale (optional) |  |
| `accident_history` | AccidentHistory |  |
| `registration` | Registration |  |

### Finding

| Field | Type / allowed values | Required |
|---|---|---|
| `id` | str | yes |
| `component` | str | yes |
| `area` | str (optional) |  |
| `description_en` | str | yes |
| `description_hi` | str (optional) |  |
| `severity_as_recorded` | str (optional) |  |
| `stage` | `acquisition` \| `pre_delivery` \| `recheck` |  |
| `observed_on` | date | yes |
| `result` | `defect` \| `limitation` \| `ok` \| `no_visible_issue` |  |
| `disposition` | `repaired` \| `to_repair` \| `sold_as_seen` \| `monitor` \| `none` |  |
| `material` | bool |  |
| `customer_visible` | bool |  |
| `photo_ids` | list of str (`;`-separated in XLSX) |  |

### WorkItem

| Field | Type / allowed values | Required |
|---|---|---|
| `id` | str | yes |
| `finding_id` | str (optional) |  |
| `component` | str | yes |
| `positions` | list of str (`;`-separated in XLSX) |  |
| `action` | `replaced` \| `repaired` \| `cleaned` \| `touch_up` \| `serviced` \| `refinished` \| `inspected` | yes |
| `status` | `planned` \| `approved` \| `completed` \| `rechecked` | yes |
| `date` | date (optional) |  |
| `description_en` | str | yes |
| `description_hi` | str (optional) |  |
| `payer` | `dealer` \| `buyer` \| `shared` \| `unknown` |  |
| `public_amount_inr` | int (optional) |  |
| `amount_kind` | `bill` \| `estimate` (optional) |  |
| `included_in_quote` | bool |  |
| `optional_for_buyer` | bool |  |
| `bill_ref` | str (optional) |  |
| `customer_visible` | bool |  |
| `scope` | list of str (`;`-separated in XLSX) |  |

### ServiceEntry

| Field | Type / allowed values | Required |
|---|---|---|
| `id` | str | yes |
| `date` | date | yes |
| `odometer_km` | int (optional) |  |
| `workshop` | `authorised` \| `independent` \| `unknown` |  |
| `description_en` | str |  |
| `doc_ref` | str (optional) |  |

### ServiceHistory

| Field | Type / allowed values | Required |
|---|---|---|
| `coverage` | `complete` \| `partial` \| `unknown` |  |
| `coverage_note` | str (optional) |  |

### Equipment

| Field | Type / allowed values | Required |
|---|---|---|
| `id` | str | yes |
| `feature` | str | yes |
| `present` | `yes` \| `no` \| `unknown` |  |
| `origin` | `factory` \| `dealer_accessory` \| `aftermarket` \| `unknown` |  |
| `working` | `pass` \| `fail` \| `untested` |  |
| `checked_on` | date (optional) |  |
| `evidence_ref` | str (optional) |  |
| `included_in_sale` | bool (optional) |  |
| `detail` | dict |  |

### DocumentStatus

| Field | Type / allowed values | Required |
|---|---|---|
| `kind` | `rc` \| `hypothecation` \| `challan` \| `insurance` \| `cng_cylinder_test` \| `cng_rc_endorsement` \| `cng_retrofit_certificate` \| `puc` \| `service_book` | yes |
| `status` | `clear` \| `pending` \| `issue` \| `unavailable` \| `not_applicable` | yes |
| `as_of` | date (optional) |  |
| `note_en` | str (optional) |  |

### Inspection

| Field | Type / allowed values | Required |
|---|---|---|
| `id` | str | yes |
| `kind` | `official_inspection` |  |
| `result` | `ok` \| `not_ok` \| `pending` | yes |
| `date` | date (optional) |  |
| `checkpoints` | int (optional) |  |
| `rating` | Rating (optional) |  |

### Certification

| Field | Type / allowed values | Required |
|---|---|---|
| `status` | `active` \| `pending` \| `none` |  |
| `issued_on` | date (optional) |  |
| `valid_until` | date (optional) |  |
| `ref` | str (optional) |  |

### Coverage

| Field | Type / allowed values | Required |
|---|---|---|
| `id` | str | yes |
| `issuer` | str | yes |
| `kind` | `warranty` \| `extended_warranty` \| `service_package` |  |
| `programme` | `true_value` \| `manufacturer` \| `other` |  |
| `start_date` | date (optional) |  |
| `months` | int (optional) |  |
| `km_limit` | int (optional) |  |
| `end_date` | date (optional) |  |
| `limits_en` | str (optional) |  |
| `terms_ref` | str (optional) |  |
| `verified` | bool |  |

### Paint

| Field | Type / allowed values | Required |
|---|---|---|
| `panel` | str | yes |
| `repainted` | `yes` \| `no` \| `unknown` |  |
| `date` | date (optional) |  |
| `evidence_ref` | str (optional) |  |

### QuoteLine

| Field | Type / allowed values | Required |
|---|---|---|
| `kind` | `vehicle` \| `rc_transfer` \| `insurance` \| `fee` \| `optional_work` \| `accessory` \| `extended_warranty` | yes |
| `label_en` | str | yes |
| `label_hi` | str (optional) |  |
| `amount_inr` | int (optional) |  |
| `status` | `confirmed` \| `pending` \| `optional` |  |
| `mandatory` | bool |  |

### Quote

| Field | Type / allowed values | Required |
|---|---|---|
| `quote_date` | date | yes |
| `valid_until` | date (optional) |  |
| `lines` | list of QuoteLine (`;`-separated in XLSX) | yes |
| `inclusions_en` | list of str (`;`-separated in XLSX) |  |
| `exclusions_en` | list of str (`;`-separated in XLSX) |  |

### Media

| Field | Type / allowed values | Required |
|---|---|---|
| `id` | str | yes |
| `kind` | `photo` \| `illustration` \| `document` |  |
| `area` | `exterior` \| `cabin` \| `boot` \| `tyres` \| `damage` \| `underbody` \| `engine` \| `document` | yes |
| `path` | str | yes |
| `caption_en` | str | yes |
| `caption_hi` | str (optional) |  |
| `audience` | `public` \| `staff` |  |
| `redacted` | bool |  |
