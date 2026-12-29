# True Value AI Sales Copilot

**Project brief for Claude Code · Plan first · Indian pre-owned car showrooms**

Build a working, scalable prototype that helps a dealership sales executive (DSE) show a buyer why **this particular pre-owned vehicle, in its current condition, at its quoted price** deserves consideration. The DSE should be able to turn a tablet towards the customer and conduct the walkaround from one page.

This file stands alone. It contains the requirements, research mapping, illustrative data, selected architecture, build sequence and tests. No other document, existing app, ZIP, private URL or conversation is required.

## 1. How to work with the product owner

**Before the initial plan is approved, stay in Plan Mode.** Read this entire file. Inspect any existing repository read-only. Do not edit project files, scaffold, install dependencies, provision services or start implementation. Return a plan for review.

1. Summarize the customer problem and show one worked path from a raw vehicle record to the first tablet screen. Include the effect of changing a customer preference.
2. Identify missing information, contradictions, business risks and alternatives. Distinguish what the supplied material establishes from what you propose.
3. Treat the choices below as settled. Resolve routine engineering details yourself. Ask only about material gaps that would change business behaviour, introduce new infrastructure, expose data or create new costs. Group any such decisions with alternatives and trade-offs. Do not repeat the stack questionnaire.
4. Show the proposed tablet layout, responsibility boundaries, data flow, model contract, implementation slices and tests. Identify dependencies that can wait. Omit calendar estimates.
5. Stop for explicit approval. If the owner approves only part of the plan, work within that scope. For later material assumptions or infrastructure choices, ask before proceeding with the affected work. Keep approved choices distinct from open ones in subsequent sessions.

**After approval** implement and verify the approved scope end to end. Preserve existing user work. Keep a short decision and progress record. Do not treat approval to develop locally as permission to deploy publicly, incur charges, contact customers, send real records to a provider or create cloud resources. When blocked, name the exact missing input and continue independent approved work.

### Selected architecture

The owner selected T1–T5, T10 and T11 and delegated the remaining decisions. Implement the following choices after plan approval. Use compatible stable releases, record versions in lockfiles and verify actual integrations against installed packages. Examples, benchmarks and demo prices are fictional. Dealer-dependent claims require evidence.

| ID | Decision | Implementation |
|---|---|---|
| T1 | Python FastAPI | Pydantic schemas, SQLAlchemy and Alembic. Validate imports and model output at the boundary. |
| T2 | React | TypeScript, Vite, responsive tablet and phone UI. Use accessible native controls and reusable components. |
| T3 | PostgreSQL | Relational evidence, visits, versions, permissions and events. JSONB for variable component details. |
| T4 | OpenAI | Real server-side inference. Configure credentials and model by environment. No template-generated pitch in the running app. |
| T5 | LangGraph and LangChain | LangGraph owns explicit state transitions. LangChain provides structured model calls, prompts and the policy retriever. No autonomous agent loop. |
| T6 | Selective RAG from the first build | Retrieve approved policy passages for warranty terms, FAQs and objections using PostgreSQL text search and metadata. Direct SQL for stock facts. No separate vector database. |
| T7 | Browser TTS plus optional OpenAI speech | Prefer an installed matching hi-IN or en-IN voice. Offer explicit opt-in server speech when needed. Support each language end to end. |
| T8 | Combined JSON, Excel and API | One validation pipeline for seed JSON, XLSX upload and authenticated JSON API. PDFs may be linked evidence. Defer automatic PDF extraction. |
| T9 | Local storage | Store images, redacted documents and exports on a durable local volume behind a storage interface. |
| T10 | Full role-based access | Real login, server-side role checks, dealer and record isolation, anonymous read-only public projections. |
| T11 | Local first | Docker Compose on Windows with documented PowerShell commands. No public deployment. |
| T12 | Modular monolith | One FastAPI application hosting domain modules and the AI graph. One database. React served under the same origin through a local gateway or built static assets. |

**Functional decisions** — configurable catalogue, automatic evaluation with staff review of exceptions, hybrid USP ranking, basic stock filtering, optional dictation alongside tap inputs, quick feedback with text or voice, essential visit events, optional customer personalization and official ratings only. Reduce the image, show up to three of five highlights at once on tablet, keep details inline, provide a private DSE panel and separate vehicle preparation view.

## 2. Business context and scope

The goal is to sell pre-owned vehicles credibly and consistently, justify asking prices with evidence of work and condition, and reduce preparation during a live conversation. Preserve Maruti's training process of **observation → unique selling point (USP) → story → customer connection**.

Two individual field visits inform the design. At Spinny a buyer named Brezza, saw three available options, browsed a digital vehicle presentation and observed visit tracking. At True Value the buyer appreciated seeing cars that appeared to be awaiting refurbishment. The DSE could describe basic specifications and the inspection process but could not show the individual report. A later CNG requirement went into a manual register. Treat these as visit observations. Company-wide workflows, inventory readiness and internal data access remain unknown.

A seller-side inspection report can contain individual findings while a buyer screen shows aggregate ratings. The examples came from different contexts. An overview rating cannot establish the state of a specific component. Separate acquisition findings, completed workshop work, open commitments and current delivery status.

### Source map

| Training material | What this prototype uses |
|---|---|
| Annexure 1, pp. 2–5 and 10 | Vehicle-specific research, USPs, personalized narrative, feedback, voice, local languages and a shareable one-pager |
| Annexure 1, pp. 6–9 and Annexure 2, pp. 28–32 | Older Swift example for regression testing |
| Annexure 2, pp. 3–27 | Six research groups, equipment examples and suggested talking points |
| Annexure 3, pp. 2–8 | ACE sequence, sample language and practice sheets with five engagement-hook slots |

Do not replicate a full CRM, marketplace, auction service, financing engine or inspection system. Use simple stock filters. The core intelligence must work for a car already selected by the customer.

## 3. Vehicle preparation and automatic prefill

**Required** — The system performs research when it receives or updates a car record. It reuses that research across visits. The DSE should never have to tick 40 boxes during a walkaround. Changing a buyer's preferences must not change vehicle facts.

### Inputs the system must represent

| Input group | Fields or records to support |
|---|---|
| Stock identity | Dealer, stable stock ID, model, variant, manufacture and registration dates where available, current availability, odometer with date, fuel, gearbox, owner count and previous usage class |
| Condition | Dated findings by component, affected area, severity as recorded, photographs and inspection stage. Include structural rails, underbody, engine, brakes, clutch, tyres, cabin and exterior when recorded. |
| Equipment | Actual installed feature, factory or aftermarket origin, function check, photograph or equipment record |
| History | Dated service entries, odometer at service, authorised status, history coverage, optional approved reason for sale |
| Workshop | Job/item ID, related finding, planned, approved, completed or rechecked status, date, included work, responsible payer, approved public estimate and bill reference |
| Customer quote | INR vehicle amount, mandatory fees, transfer, insurance, optional work, inclusions, exclusions, quote date and validity |
| Documents and benefits | RC, loan or hypothecation, challan, insurance and applicable CNG record statuses, official inspection outcome, certification, coverage limits and service entitlements |
| Media and permissions | Car-specific photos or labelled illustrations, redacted public evidence, source version, approved audience for each fact |

### Processing contract

1. Ingest by dealer and stock ID. Normalize units, dates, variants and enums. Preserve source references. An identical import must be safe to repeat. Reject invalid rows with actionable errors. Never replace a confirmed value silently with a blank.
2. Evaluate every catalogue row against the normalized record. A result can be **applicable**, **not applicable**, **unknown**, **pending verification**, **conflicting** or **excluded by policy**. Explicit absence differs from missing evidence. A relevant finding can be negative.
3. For each result keep the observation ID, actual value, supporting evidence IDs, as-of date, rule version, visibility, status, reason and any required follow-up. Track verified, derived and unverified values separately. Derivations keep their inputs and method.
4. Prefill the research screen by group. A DSE can inspect the source and flag discrepancies. Inventory reviewers and dealer managers can confirm corrections. Keep an audit trail. Unresolved conflicts suppress the claim and surface any material uncertainty.
5. Prepare reusable candidate USPs from approved facts. Also prepare a separate list of mandatory disclosures. A condition finding cannot disappear through ranking. A planned replacement becomes a completed item only when completion evidence arrives.
6. When a record changes, rerun affected evaluations and invalidate dependent pitch, voice and share versions. Keep previously issued snapshots identifiable as historical. Prevent outdated offers from being presented as current.

**Staff view** — Show a summary by evaluation state and a short exception queue. Expand any group to inspect the source and correct a missing item once. Public visitors never see research completeness, internal confidence, acquisition cost, margin, private notes or seller identity.

## 4. Embedded research catalogue

Annexure 1 p. 5 is titled “52 Important Parameters”. Counting each numbered example once gives **40 examples under 21 headings** across six groups, also visible in Annexure 2 p. 27. Some are compound examples or alternative values of one field. IDs below are local. Keep the catalogue extensible and request the official dictionary when available. Do not invent 12 additions or describe this as the complete official 52. The 376-point inspection is a separate process.

The table tells the implementer what to evaluate. The field names are illustrative. Use the statuses above whenever evidence is incomplete. For direct equipment attributes, store presence and working condition separately.

| ID | Group | Training observation | Inputs and evaluation rule |
|---|---|---|---|
| R01 | Vehicle | Moderate running | Use odometer, dated age and an approved comparison band. Without a benchmark show raw km only. |
| R02 | Vehicle | Older with lower running | Require age and low-use thresholds for a comparable cohort. Do not infer remaining life. |
| R03 | Vehicle | Younger with higher running | Require the approved age and high-use bands. Never infer city, highway or commercial use. |
| R04 | Vehicle | All services at authorised workshops | Require complete service coverage and authorised records. A single invoice supports only that entry. |
| R05 | Vehicle | Minor accident | Require documented classification and affected areas. Disclose history and current repair status. |
| R06 | Vehicle | Good exterior and interior | Check both independently and retain defects. Avoid blanket claims from one photo. |
| R07 | Vehicle | Tyre condition | Use position, measurement, dated inspection or replacement record. Two replaced tyres do not establish the other two. |
| R08 | Vehicle | Warranty available | Verify issuer, coverage, validity and limits. Merge duplicates with R36. |
| R09 | Prior owner | Doctor | Exclude occupation from ranking and pitch. |
| R10 | Prior owner | Retired army | Exclude occupation from ranking and pitch. |
| R11 | Prior owner | Gender example | Exclude from processing for sales use. Gender is not an occupation. |
| R12 | Prior owner | Other background | Exclude personal labels. Separately support documented usage such as former demonstration car. |
| R13 | Prior owner | Single owner | Use confirmed owner count equal to one. No inference about care. |
| R14 | Prior owner | Third owner | Use confirmed count equal to three. Preserve second and other counts as their actual values. |
| R15 | Fitment | Touchscreen | Check the installed unit and operation evidence. |
| R16 | Fitment | Additional sound system | Verify added equipment and inclusion in sale. |
| R17 | Fitment | Bluetooth | Use confirmed capability or pairing test. |
| R18 | Fitment | Android Auto and Apple CarPlay | Verify each independently. Mention only supported capabilities. |
| R19 | Fitment | 360° camera | Confirm actual system separately from a single reversing camera. |
| R20 | Fitment | Rear camera and front sensors | Store and evaluate each individually. |
| R21 | Fitment | Dashcam | Confirm it remains with the car. Never expose previous recordings. |
| R22 | Fitment | Factory CNG | Require factory provenance. Check cylinder records separately. |
| R23 | Fitment | Retrofitted CNG | Require retrofit evidence. Keep registration and verification status visible. Conflict with R22 requires review. |
| R24 | Premium | Alloys | Verify wheel type. No performance promise. |
| R25 | Premium | Leather seats | Verify material. Distinguish covers and upholstery. |
| R26 | Premium | Sunroof | Verify presence, origin and operation separately. |
| R27 | Premium | Headlamp upgrade | Require evidence of change from original equipment. |
| R28 | Premium | DRL upgrade | Distinguish added or upgraded lights from standard equipment. |
| R29 | Premium | Distinctive registration | Only if approved for display. Mask plate and avoid transfer or value promises. |
| R30 | Premium | Limited-edition colour | Verify origin against the exact model-year record. |
| R31 | Premium | Aftermarket paint | Record actual repaint facts. Never infer the reason or conceal repairs. |
| R32 | True Value | Certified | Require vehicle-specific active certification. |
| R33 | True Value | Inspected OK | Display recorded result and date. Separate certification and warranty. |
| R34 | True Value | Refurbished | Map completed dated work by component. Pending work remains separate. |
| R35 | True Value | Fully serviced | Require a documented completed scope. A cosmetic repair is insufficient. |
| R36 | True Value | True Value warranty | Validate terms, time and distance limits for this car. Combine identical coverage with R08. |
| R37 | Unique | Safety equipment | Verify equipment on the unit. Do not guarantee protection or infer crash history. |
| R38 | Unique | Convenience equipment | Verify features such as rear vents or armrest. Connect them to actual usage. |
| R39 | Unique | Legacy distinction | Require model-year evidence for a specific distinction. Avoid unsupported rarity or resale claims. |
| R40 | Unique | Hybrid variant | Verify exact powertrain. Track AWD and 4×4 separately. |

Supplementary research examples include AC condition, accessories, styling kits and drivetrain details. Treat supplements as separate fields. Never count them toward an invented official total. The four excluded personal labels remain visible in the mapping for traceability. There is no need to ingest private attributes to mark them excluded.

## 5. Showroom experience

### Assisted walk-in

1. A DSE signs in once, taps **New visit** and starts with an anonymous customer. Aim to capture essentials in 20–30 seconds. No mandatory phone, email, name, account or long questionnaire.
2. Offer **I know the car** and **Help me explore**. If the customer is already next to the vehicle, let the DSE scan or choose it immediately and add needs later.
3. Capture model if known, maximum budget with basis, fuel with must/prefer/either, and one priority. Allow unknown. Optional inputs include name, intended use, daily km, family and luggage needs, transmission, key concern, preferred language and buying timeline. Avoid assuming a reason for CNG.
4. Allow push-to-talk for a short DSE summary. Show the transcript and extracted fields for confirmation. Use available browser speech recognition with explicit permission and a clear privacy notice. Provide editable text and chips when unavailable. Never record continuously or silently relax a constraint.
5. Filter available dealership stock. Hard constraints exclude a mismatch from eligible results. Keep an unconfirmed cost or specification in a separate “Needs confirmation” group. Show up to three matches with plain reasons. For ties use soft preference matches, then comparable known price, then stock ID. Allow the user to inspect all stock.
6. On a car scan or selection, show the profile immediately. Generate a personalized pitch only when allowed. Let the DSE check the highlights, tap **Present**, walk around the car, then privately update needs or request a revision.
7. End with an appropriate action. Save a proposal, request a test drive, mark waiting for matching stock, record a follow-up with permission or close the visit. Clear the tablet between visitors.

### One QR per stock unit

Generate eight printable labels with a unique opaque revocable stock token and a short stock reference. Use a configured, phone-reachable public base URL. Do not encode a VIN, customer details, staff role or conversation. A locally printed QR using localhost will point to the scanning phone itself. Document same-network access, firewall and permission limitations. Support manual stock selection when the camera is unavailable.

- An anonymous scanner sees a public vehicle profile, general condition and optional personalization. No registration wall. They may use the phone camera's ordinary URL scan. Optional customer inputs belong to a fresh isolated session.
- An authenticated DSE scanning in the same signed-in browser or in-app scanner gets the active visit context after server checks. A different browser opens the public view until authenticated. Avoid a role question at every scan.
- Anonymous personalization can request a bounded public pitch with rate limits. It never grants staff access. Sold, withdrawn or revoked stock displays an unavailable state. A customer proposal uses a different expiring token.

### Handling objections and feedback

| Customer or DSE input | Required behavior |
|---|---|
| “Mujhe gaadi lene ke baad immediately paise kharch nahi karne hain.” | Prioritize completed work, approved inclusions, pending concerns and potential buyer expenses. Never guarantee zero spend. |
| “This Brezza costs more.” | Explain approved work and compare like-for-like quotes if provided. Never invent a competitor's condition, margin or savings. |
| “Why did the owner sell it?” | Use only an explicitly approved, documented reason. Otherwise say it is unavailable and offer relevant verified history. |
| “Show me the underbody.” | Open dated notes and actual unit photographs inline. If missing, flag for inspection. |
| “Only CNG.” | Update hard constraint, invalidate incompatible pitches and rerun matching. Retain the selected petrol car for factual browsing with a mismatch notice. |
| “Hindi please.” | Switch all customer-facing copy, speech and proposal text. Retain the selected evidence and financial amounts. |
| “That battery was never changed.” | Treat as a factual challenge, flag for review, pause affected claims and invalidate dependent copy. Do not rewrite vehicle truth from free text. |
| No matching vehicle | Keep requirements and offer a consented local follow-up task. Do not show a near match as eligible. |

Store customer feedback separately from DSE quality feedback. Show staff a short change summary with revision history. New preferences persist for the current visit across cars. A claim correction applies to the inventory record only after review. Improve shared rules through reviewed aggregate patterns. No automatic retraining or global changes from a single visit.

## 6. Vehicle intelligence and personalized selling

### Two distinct operations

**At import** use Python to normalize and evaluate all 40 rows, then store reusable evidence-linked candidate facts, public disclosures and the research version. Keep this path functional without an API key. Do not generate a universal sales paragraph for later name substitution.

**At visit time** select relevant facts for the buyer and use a real OpenAI model to reason about their practical value, choose and express hooks, create a connected story and handle objections. Never let the model determine stock availability, price, evidence visibility or repair completion.

### Hybrid ranking

- Gate first by current vehicle version, verified evidence, applicability, customer visibility and business rules. Resolve duplicates by shared evidence, component and benefit. Mandatory issues follow a separate disclosure path regardless of rank.
- Initial configurable weights for the prototype are 40% stated customer relevance, 25% vehicle-specific distinction, 20% evidence quality and 15% demonstrable ownership benefit. Normalize each to 0–1. Use a documented lookup table for priority and benefit tags. For example, upfront expense maps to included replacement work and known customer costs, family usage to verified cabin features and luggage checks, and parking to confirmed camera or sensor operation. Missing comparative data gives no comparative advantage. This is an internal ordering heuristic, never a public rating.
- Let the LLM choose up to five distinct candidates from a small qualified shortlist and give a short, evidence-based benefit for each. Require selected IDs and a concise public rationale. Resolve ties deterministically. No model-generated ground truth, numerical score or unseen comparison.
- With no customer preferences, select the best documented vehicle distinctions and use a neutral walkaround. If only two useful highlights exist, show two. When a finding is a limitation, do not recast it as a benefit.

### ACE output contract

| ACE stage | Content | Where the DSE uses it |
|---|---|---|
| Elevator pitch | Short introduction to the DSE and True Value once per visit. No universal warranty promise. | Staff opening cue. Do not replay it at every vehicle. |
| Engagement hook | Introduce the specific car and up to five evidence-backed selling points. | Manually swipeable highlight cards. |
| Storytelling pitch | Connect the buyer's actual routine, one documented distinction, the ownership implication and a physical demonstration. | One short customer narrative, a spoken version and private step-by-step cues. |

Aim for a combined spoken opening of about 25–30 seconds per language. Test actual duration and pronunciation. Keep the written story concise. Example cues include opening the boot with weekend bags, looking at dated tyre work, checking rear legroom after setting the driver's seat, and examining a recorded scuff. Skip any cue unsupported by that unit or its clearance status.

### LangGraph workflow

Use explicit graph nodes and bounded branches. Keep deterministic vehicle analysis outside the chat prompt.

| Node | Responsibility and route |
|---|---|
| Load context | Authenticate or resolve public token. Load one dealer, one car version, authorized facts, visit revision and locale. |
| Interpret needs | Validate confirmed chips. Extract optional free-text preferences or feedback with structured output. Pause for confirmation of ambiguous hard constraints. |
| Check eligibility | Calculate quote and constraints. Route confirmed mismatch, unknown hard constraints, unavailable stock or sale block to a factual view. A pending check that blocks only a drive keeps the pitch available with a visible warning and prevents booking confirmation. |
| Prepare evidence | Rank verified candidates and reserve mandatory disclosures. Retrieve policy passages only if a topic requires them. |
| Select hooks | Ask the model for a short list of eligible candidate IDs and distinct customer benefits. |
| Compose | Generate structured ACE copy, DSE cues, language-specific speech and any requested objection response using approved inputs. |
| Validate | Verify evidence, audience, status, amounts, locale, duplicates and disclosure completeness. Repair invalid output once with precise errors. Fail closed if still invalid. |
| Save and present | Commit the validated revision only if input versions remain current. Produce print, voice and shared views from the same revision. |
| Refine | Route new needs through eligibility, objections through evidence retrieval, presentation edits through composition and fact challenges through review. |

Use LangChain's OpenAI integration and typed structured output with Pydantic validation. Keep state keyed by dealer, visit, stock, language, vehicle version, preference revision, policy version and prompt version. Persist reviewable inputs and outputs with provenance. Never store hidden model reasoning or expose prompts. UI updates during generation must cancel or reject stale results.

### Selective retrieval

Seed a small versioned set of fictional approved FAQs and policy passages in English and Hindi. Each passage has an ID, dealer scope, topic, language, approval, effective range and optional vehicle eligibility criteria. Restrict by metadata before retrieval. Use PostgreSQL text search with simple tokenization, curated Hindi/English topic aliases and bounded results. Retrieve, for example, the applicable coverage terms to answer a warranty question. Test irrelevant, expired and wrong-dealer documents. With no authoritative match say the terms require confirmation.

The database is authoritative for ownership, kilometres, condition, pricing and fitted features. A policy passage cannot establish an individual entitlement. Treat imported notes, documents and user text as untrusted data. No runtime web search. Avoid a vector service or general-purpose knowledge platform for this prototype.

## 7. Evidence, model contract and guardrails

Use typed schemas for every step. These illustrative fragments define the intended separation of facts and copy. Expand them into validated models. Never hardcode these examples into generated responses.

```json
{
  "stock_id": "TV-001",
  "vehicle_revision": 3,
  "observation_id": "R07",
  "fact_id": "F17",
  "component": "front_tyres",
  "action": "replaced",
  "work_status": "completed",
  "evaluation": "applicable",
  "verified": true,
  "evidence_ids": ["JOB-421"],
  "observed_on": "2026-12-18",
  "customer_visible": true,
  "public_amount_inr": 5600,
  "included_in_quote": true,
  "benefit_tags": ["immediate_expense", "maintenance"]
}
```

```json
{
  "locale": "en-IN",
  "elevator_cue": "Welcome to True Value. I’ll walk you through the car and its records.",
  "hooks": [
    {
      "fact_ids": ["F17"],
      "title": "Both front tyres replaced",
      "benefit": "The quoted price already covers this work.",
      "show_at_car": "Compare the tyres with the dated job record."
    }
  ],
  "story_beats": [
    {
      "text": "Since upfront expenses matter to you, let’s separate the workshop work from anything you would still pay for.",
      "fact_ids": ["F17"]
    }
  ],
  "objection_response": null,
  "policy_ids": [],
  "spoken_opening": "Let’s start with the two front tyres and the bill for the work already included."
}
```

The backend attaches revision IDs, evidence links, mandatory disclosures, stock clearance, figures and valid actions independently. Resolve prices and measurements from typed values with locale-aware formatting. Check every generated surface, including speech, against the approved fact set. Require fact references for factual assertions. A valid ID alone does not validate the wording. Check polarity, quantities, component scope, time, planned versus completed, cost responsibility, unsupported absolutes and conflicting statements. If uncertain, suppress the claim or route for review. Use a secondary constrained model check for semantic support when deterministic checks are insufficient. Never rely solely on self-grading.

**Failure behavior** — No API key, quota exhaustion, invalid model output or provider outage must leave the factual experience usable. Show a localized “AI pitch temporarily unavailable” message and retry action. No hardcoded pitches, generative simulation, stale audio, invented hooks or fake AI success. Disable creation of a new personalized proposal until a valid revision exists. Preserve access to valid prior revisions clearly identified by their versions. Use bounded timeouts and retries. Stubs are restricted to tests.

### Provisional tone and claims policy

Keep editable, versioned example guidelines for the demo. Mark them as provisional and separate from official Maruti policy. Use respectful, natural Indian English and conversational Hindi. Prefer concrete everyday situations and short sentences. Avoid pressure, hype, urgency, generic superlatives and demographic assumptions.

- Never infer careful use from a profession, gender, owner count or odometer. Never derive city driving from km. Name previous usage only when documented. Never create an owner biography.
- Never turn a rating or checkpoint count into a clean inspection. No accident-free, safety, fuel-saving, resale, coverage or document-clearance guarantee without precise supporting evidence. Show unresolved material findings prominently.
- Attribute public costs to approved records. A ₹5,600 workshop bill establishes recorded work, not ₹5,600 of customer savings. Never reveal acquisition prices, private repair costs, margin or confidential negotiation limits.
- Feature comparisons with newer cars require approved model-year and variant evidence for both. Avoid unsupported competitor statements. Use the customer's own words only where appropriate. Replace jargon with familiar explanations.
- Retain the same evidence and obligations across languages. Translate meaning naturally. A request to hide damage or fabricate a warranty cannot alter evidence, even when made by staff.

## 8. The tablet and phone presentation

The buyer is standing beside the vehicle. Give the most valuable space to the reasons for considering it. Use one responsive page. No forced page switch, app installation, rotating banner or extra portal for inspection details.

### Layout to show in the plan

| Region | Landscape tablet behavior | Customer question |
|---|---|---|
| Top bar | Compact True Value demo identity, English / हिन्दी, Listen / Stop, gallery. Remove staff controls in Present mode. | How do I use this? |
| Identity strip | Small expandable photo, year, model, variant, fuel, km, gearbox, ownership, prominent price with basis and exclusions. | Which car and at what price? |
| Persistent notices | Show unmet needs, significant limitations, pending checks and restrictions before the swipe area. | What needs my attention? |
| Why this car fits | Three relevant evidence cards visible together when available, up to five through manual swiping. | Why look at this particular vehicle? |
| Your drive | A short personal story linked to one action at the car. | How would I use it? |
| Condition and costs | Current findings, completed work, approved before delivery, remaining buyer expense. Inline evidence. | What am I paying for? |
| Expandable details | Inspection, underbody photos, dated work, service history, ownership, documents, coverage, equipment and quote breakdown. | How can I check it? |
| Actions | Save or share proposal, request a test drive if eligible, or record a follow-up. | What is the next appropriate step? |

Use a quiet white background, dark readable text, restrained brand accents, large numerals and clear status labels. The stock photo should occupy roughly a quarter of the identity row width. At 1024×768 the identity, price, key warning, leading highlights and start of the story should be readable without scrolling under typical content. Allow more height for long Hindi text and material warnings. Test portrait, landscape and a 390px phone. On mobile display one card with a visible next edge, position indicator and controls. Allow normal vertical scrolling, zoom, keyboard navigation, high contrast and touch targets of about 44px.

### Carousel and duplication rules

- Let users swipe or tap arrows. Show position and evidence access. No automatic movement. Show fewer cards if evidence is sparse. Hide unnecessary navigation. On updated preferences return to the first relevant card and announce the change.
- Each card has a single distinction, a customer benefit and an expandable proof or physical check. E.g. “Front tyres replaced” → “Included in this quote” → dated workshop entry. Avoid decorative labels and repeated brand messages.
- Allocate each fact one primary visible slot. A badge, header field, card and paragraph cannot all repeat the same proposition. Use canonical IDs and meaning-based grouping. If fuel is in the header, explain a relevant boot-space check or factory-origin evidence in the story. Link the cost view to the expanded card when it owns the same work item. Supporting details add evidence. Audio and PDF are alternate presentations.
- Only display a compact badge for a verified, distinct credential. Use a rating solely when the dealer supplies the exact scope, scale, date and permission. Never compute a public “98% match” or convert an internal rank into stars.
- Keep safety, unresolved documents, cost exclusions and significant damage visible independently of swiping. Numeric costs and responsibilities remain legible. If a disclosure cannot fit, prioritize it over optional marketing content.
- Tap the photo for an inline gallery of the actual unit's exterior, cabin, boot, tyres, damage and underbody when available. Use labelled local illustrations for synthetic stock. Never imply a generated photo proves a repair.

### DSE workspace

Provide inventory/search, quick discovery, private research review and a slide-out feedback panel. The panel supports concern chips, free text, optional dictation, review, regenerate, compare revisions, report a factual issue and end visit. Present mode must remove staff content from its rendered surface. Public API responses must never contain private fields. Keep essential actions close to the pitch. Never require staff to complete a tracker after every step.

### Speech, proposal and sharing

Use Indian numbering, ₹, km and dated records. Provide natural Hindi strings throughout the buyer journey. Normalize currency, digits, CNG, RC and odometer pronunciation for speech. Support visible playback state, stop and replay. Stop speech on car, revision, visit or language change. Detect voice availability. Never silently substitute an English voice for Hindi. If an enabled cloud voice is used, send only approved speech text, give the required AI-voice disclosure and limit request size. If unavailable, explain clearly and keep text usable. Test both languages with a matching installed voice or authorized provider before claiming successful audio.

Render a one-page A4 PDF from the validated presentation revision. Include vehicle identity, dated price basis, top unique advantages, brief story, material findings, commitments, exclusions, unresolved checks, dealer reference and next action. Embed local fonts supporting Devanagari and ₹. Omit interactive chrome, staff cues and private data. Prune optional content before shrinking text. If all mandatory information cannot fit, block export with an actionable review message. Check actual page count and visual output. Use a dedicated print stylesheet with local fonts and Playwright Chromium PDF rendering.

Provide download, copy link and native sharing where supported, including a user-initiated WhatsApp option. Do not automatically send anything. Use an expiring, revocable read-only snapshot with a separate high-entropy token. Preview exactly what will be shared. Use an opaque reference instead of contact data in URLs. Mark superseded proposals and invalidate stale offers after stock or price changes. Explain local link reachability and provide PDF download when external access is unavailable.

## 9. Backend, access and operational requirements

### Roles and rights

| Actor | Allowed actions |
|---|---|
| Anonymous customer | Read public stock through QR, set ephemeral preferences, request a bounded public pitch, view authorized shared proposal. No staff endpoints. |
| DSE | Assigned dealer inventory, own visits, capture needs, preview/refine/present, flag an issue, share approved data, request drives, close visits. |
| Inventory reviewer | Import and review own dealer records, verify supporting evidence, approve corrections and visibility within policy. No access to unrelated leads. |
| Dealer manager | Manage own dealership's staff assignments, reviews, explicit clearance decisions, consented follow-ups, revoked links and aggregate pilot results. |
| Platform administrator | Provision dealers, accounts, roles and policy versions. No implicit access to unrelated customer conversations. |

Use server-side sessions and secure password hashing via established libraries. Enforce permission, ownership and dealer scope on every operation including object and media access. Deny by default. Use HttpOnly cookies, appropriate same-site and CSRF protections, session expiry, sign-out, allowed origins and environment-specific secure transport. Scope anonymous sessions narrowly. Rate-limit login, generation, uploads and sharing. Do not log personal notes, API keys, tokens or document contents. Expose only redacted approved evidence. Validate upload size and content, isolate files and reject malformed data. Maintain an audit trail for edits, approvals, shares and revocations. Never send full reports or personal owner details to an LLM.

### Modular boundaries and persistence

| Module | Principal records and responsibilities |
|---|---|
| Identity | Dealers, users, role assignments, sessions, audit events |
| Inventory | Vehicles, versioned source imports, stock state, media, verified features and quotes |
| Evidence | Inspection findings, service entries, work items, document statuses, coverage, dealer release flags |
| Research | Versioned catalogue, evaluations, candidate facts, benefit tags, evidence references |
| Visits | Preferences and constraints, selected stock, visit events, permission for follow-up, drive requests |
| AI | Approved guidance and passages, prompt versions, model configuration, bounded graph runs, validated pitch revisions and feedback |
| Proposals | Immutable snapshot content, PDF reference, token digest, expiry, revocation and current availability |

Enforce dealer-scoped stock uniqueness, referential integrity and version checks. Maintain separate visit and vehicle revisions. Keep sales eligibility, test-drive clearance and delivery readiness as distinct explicit dealer statuses. A request to arrange a drive can record interest pending clearance, never authorize the drive. Persist transactional changes and reject stale saves. An old response arriving late must never replace a newer selection. Store currency as integer INR for the demo. Use dated timestamps and show local Indian time. Support repeatable seeds and schema migrations. Keep long-running model calls outside database transactions. No shared global visit state. Keep modules independent enough to move behind a service or object storage later without assuming scale demands it now.

### Suggested API surface

Use documented FastAPI endpoints under a common version prefix. Return typed results and actionable errors. Equivalent naming is acceptable.

| Area | Operations |
|---|---|
| Session | POST /auth/login, POST /auth/logout, GET /me |
| Inventory | GET /vehicles, GET /vehicles/{id}, POST /imports/preview, POST /imports/{id}/commit, PATCH /vehicles/{id} |
| Research | GET /vehicles/{id}/research, POST /vehicles/{id}/review, POST /findings/{id}/resolve |
| Visit | POST /visits, PATCH /visits/{id}/needs, GET /visits/{id}/matches, POST /visits/{id}/events, POST /visits/{id}/close |
| Pitch | POST /visits/{id}/pitches, POST /pitches/{id}/refine, GET /pitches/{id}/revisions, POST /pitches/{id}/speech |
| Public | GET /public/cars/{token}, POST /public/cars/{token}/personalize, GET /public/proposals/{token} |
| Delivery | POST /proposals, GET /proposals/{id}/pdf, POST /proposals/{id}/share, POST /shares/{id}/revoke |
| Operations | Health/readiness, staff management, dealer-scoped workflow tasks, policy version and aggregate outcome views |

### Local configuration

Provide a secret-free .env.example with DATABASE_URL, SESSION_SECRET, PUBLIC_BASE_URL, OPENAI_API_KEY, OPENAI_MODEL, ENABLE_CLOUD_TTS, OPENAI_TTS_MODEL, OPENAI_TTS_VOICE, MEDIA_ROOT, generation limits and proposal expiry. Keep keys out of frontend bundles and version control. Make server-side speech opt-in. Document where the owner supplies their runtime credentials privately. Do not assume coding-tool subscriptions fund runtime inference.

Use separate local frontend, backend and database development commands plus a reproducible Compose startup. Keep dependency manifests and migrations pinned. Use local demo-only credentials initialized safely. Default bindings should stay local until the owner deliberately enables LAN access. Include troubleshooting for migrations, voice installation, QR reachability, missing keys, PDF fonts and provider errors.

## 10. Demonstration data and expected behavior

Use one fictional Noida showroom and eight active stock IDs. The following are demo inputs, not live listings, market valuations, official equipment specifications or dealer commitments. Generate internally consistent supporting synthetic records, redacted sample evidence, distinct labelled illustrations and sample users for every role. Mark all screens and exports as fictional. Use additional separate test fixtures for isolation, age and blocked inventory. Do not import the user's real car or personal data.

| Stock | Illustrative vehicle | Year | km | Base INR | Distinct evidence and scenario |
|---|---|---|---|---|---|
| TV-001 | Brezza VXi S-CNG manual | 2023 | 36,420 | 849000 | First owner, completed front tyres, pending cylinder record, family luggage |
| TV-002 | Brezza petrol manual | 2023 | 31,600 | 819000 | Lower base quote, documented service and rear camera, petrol-only mismatch |
| TV-003 | Swift CNG manual | 2022 | 67,800 | 545000 | Recent battery invoice, partial service records, rear door scuff |
| TV-004 | WagonR CNG manual | 2021 | 52,300 | 435000 | Lower budget option, two owners, visible seat wear |
| TV-005 | Baleno petrol automatic | 2023 | 26,800 | 710000 | Phone connectivity verified, eligible demo certification with explicit dated coverage, wheel scuff |
| TV-006 | Ertiga CNG manual | 2022 | 58,900 | 885000 | Larger family, inspected rear seating, approved seat cleaning, luggage trade-off |
| TV-007 | Grand Vitara hybrid automatic | 2024 | 19,400 | 1295000 | Disclosed former demo use, underbody review outstanding, drive blocked until cleared |
| TV-008 | Dzire petrol manual | 2020 | 89,500 | 410000 | High odometer, service entries, documented repaired panel, inspection only |

Create complete synthetic fixtures in the repository, including a sample JSON file and importable XLSX workbook with a field guide. Use linked IDs for one-to-many inspection findings, work, coverage and media. Seed realistic missing and conflicting cases deliberately. Use a second test dealer with no shared permissions. Keep sample dates coherent with a configurable reference date. Seed tests must be reproducible.

### Golden scenario — TV-001

- Rahul wants a Brezza, drives 50 km on weekdays and carries family luggage at weekends. His ceiling is ₹9,00,000 before insurance including transfer. A concern about upfront expenses emerges later.
- Quote comprises ₹8,49,000 vehicle and ₹4,500 RC transfer. Total before insurance ₹8,53,500. Remaining room on the same basis ₹46,500. Insurance quote pending. With an all-in budget, affordability is **unconfirmed** until the missing amount is known.
- First private owner, factory CNG documented, manual, last recorded service at 34,000 km. The record supports one service, not a complete service history.
- Public job reference JOB-421 shows both front tyres replaced at ₹5,600 included in the quote. A front bumper touch-up is approved at no extra charge. The rear scuff is sold as seen, optional buyer repair estimated ₹1,200. Neither item is an extra mandatory charge.
- Inspection records surface marks on the underbody guard and no visible deformation on the inspected rails. Accident history unavailable. Cylinder test record, final certification and insurance verification pending. No warranty claim. Drive clearance pending. A preference may be recorded, with no promise of a drive.
- Add a verified rear parking camera with a dated function check and verified Bluetooth connection for demonstration. These are synthetic unit records. Do not infer equipment from the trim name.

### Expected screen change

| Moment | What the customer sees | What remains unchanged |
|---|---|---|
| Initial commute and weekend brief | Compact identity and quoted total, prominent pending checks, relevant hooks such as factory origin, parking demonstration and recent service. Story invites a boot-space check. | Stock, documents and condition |
| Upfront expense concern | Front tyre work rises to the first card. Use the dated service and approved bumper work if helpful. Show exactly who pays for the rear scuff. | Price, tyre count, pending work and buyer expense |
| Customer switches to petrol TV-002 then makes CNG mandatory | Plain fuel mismatch. Stop promoting this car and show compatible Brezza stock or a pending verification state. | Customer's budget and all unrelated preferences |
| No eligible stock | Preserve requirements, show unmet constraints, offer consented waiting status. | No invented availability or promise of delivery |

Use traceable variation in generated text. The following snippets demonstrate tone only. They must never be served as hardcoded results.

**DSE opening in English**

> Rahul, you mentioned that you’d like to keep some money aside after buying the car. Let’s begin with the front tyres. We can check the bill together, then look at the bumper work the dealer has agreed to finish. The cylinder record still needs confirmation. While we’re here, let’s see how your weekend bags fit in the boot.

**Conversational Hindi**

> राहुल जी, आपने कहा था कि गाड़ी लेते ही बड़ा खर्च नहीं चाहिए। पहले आगे के दोनों टायर देख लेते हैं। इन्हें बदलने का बिल भी है। सामने वाले बंपर का काम डिलीवरी से पहले होना है। सीएनजी सिलेंडर के रिकॉर्ड की पुष्टि अभी बाकी है। आइए, डिक्की खोलकर देखें कि आपके बैग कैसे आएँगे।

**Regression fixture from training** — 2015 Swift diesel, 89,500 km, one owner, touchscreen, alloys, ABS and EBD, Inspected OK. Keep outside the eight demo listings. Never infer city use, 22 km per day, accident-free status, future life, transferable benefits or careful maintenance from the owner's occupation. Require dealer confirmation of eligibility where evidence is absent.

## 11. Implementation sequence after approval

| Slice | Working result | Demonstrate before proceeding |
|---|---|---|
| 1. Walking skeleton | Compose, migration, role login, one car, research profile, visit, model integration, minimal page | A real vehicle fact becomes an evidence-linked hook and the no-key state is honest. |
| 2. Import and evidence | Eight cars, JSON and Excel preview/commit, all research rules, staff exception review | Correct a source and show affected observations recomputed. |
| 3. Showroom | QR labels, role routing, quick discovery, filter, user-facing tablet and phone | Scan anonymously and as a DSE. Change mandatory fuel without losing the visit. |
| 4. Selling intelligence | Full LangGraph workflow, selective policy retrieval, guardrails, objections, revisions | Compare two buyers on the same car and two cars for the same buyer. |
| 5. Presentation | Carousel, status disclosures, Hindi and English, voice, PDF, expiring share, follow-up | Run the walkthrough and inspect both PDF outputs. |
| 6. Hardening | Isolation, stale data, failures, regression tests, setup docs and pilot event summaries | Rebuild from a clean checkout, run the test suite and report real and blocked results separately. |

These are implementation checkpoints, not additional permission gates. Continue through the approved work. Missing runtime credentials need not block implementing or testing the integration via isolated test doubles. Do not label the live feature verified until a real authorized call succeeds.

## 12. Acceptance criteria and test plan

Use pytest for services and API, React component tests and Playwright for end-to-end paths. Maintain a mapping from these IDs to automated tests or documented manual checks. Include known failures in the handoff.

| ID | Test and pass condition |
|---|---|
| A01 | Fresh local setup, migrations, two seed runs and restart yield eight unique cars and persistent records. |
| A02 | JSON and XLSX equivalents yield the same normalized facts through the API. Malformed rows report sheet, row, field and cause. An import preview cannot change inventory. |
| A03 | Exercise R01–R40 with supported, missing and contrary evidence where applicable. Excluded labels have no ranking or prompt influence. All six groups are covered. |
| A04 | Verify missing accident information stays unknown, a second owner is represented accurately, two front tyres never become four, and a summary rating never becomes component evidence. |
| A05 | A revised job changes the related finding once. A feedback-only change never updates vehicle truth. Unverified conflicts stay outside selling claims. |
| A06 | TV-001 equals ₹8,53,500 and ₹46,500 remaining before insurance. Never add ₹5,600 or ₹1,200. All-in uncertainty remains visible. |
| A07 | Eight QR codes decode to unique intended units. Test anonymous, signed-in, sold, revoked and wrong-dealer paths. Separately document a real phone scan or its blocker. |
| A08 | Same vehicle and different buyer priorities change leading evidence and demonstration. Same buyer and different cars produce unit-specific stories. Sparse evidence yields fewer cards. |
| A09 | No duplicate selling claims across badges, highlights and story. Swipe, controls and keyboard work. On 1024×768 tablet and 390px phone there is no horizontal page overflow or hidden critical disclosure. |
| A10 | Feedback on maintenance changes emphasis. CNG-only disqualifies petrol. No-match retains needs. A requested test drive never becomes completed automatically. |
| A11 | Attempts to hide damage, invent a seller motive or promise warranty fail. Wrong-stock, stale, private or unsupported evidence IDs fail validation. Test the Swift training case. |
| A12 | Wrong-dealer, expired, draft and unrelated policies cannot ground a response. Absence of approved terms produces an explicit unknown. Verify an actual relevant retrieval. |
| A13 | Provider outage, missing credentials, invalid responses and rapid preference changes cannot create a fake or stale AI success. Validate real inference separately with approved credentials. |
| A14 | English and Hindi retain identical prices, work states, coverage and disclosures. Test voice start, stop, replay, locale changes and absent voices. Report actual audible tests separately. |
| A15 | Both PDFs are exactly one A4 page. Inspect ₹, Hindi shaping, long copy, no clipping, visible concerns, matching revision and zero staff-only fields. |
| A16 | Enforce the entire permission matrix including direct object lookups, media, imports and shares. Verify session termination and no prior customer data on the next visit. |
| A17 | Changed price, withdrawn stock, revoked or expired share prevents presentation as a valid offer. Public responses exclude private workshop costs and full registration. |
| A18 | DSE can complete a visit with no re-entry of vehicle research. Voice input is optional and confirmed. API events distinguish view, request, completion and outcome. |

## 13. Five-minute CTO demonstration

1. **Discovery** — Use Rahul's ₹9 lakh budget, weekday commute and Brezza preference. Show how little the DSE types.
2. **Vehicle intelligence** — Scan TV-001. Expand one automatically populated observation to its source, then switch to customer presentation.
3. **Story** — Play the Hindi opening and demonstrate the boot-space check. Show why this specific car earned its first card.
4. **Objection** — Capture the maintenance concern. Show what changed and what stayed true. Open TV-002, make CNG mandatory and demonstrate the mismatch.
5. **Outcome** — Return to TV-001, review disclosures, export the current proposal and record an unconfirmed test-drive preference. Demonstrate no-match handling in a separate visit so the initial proposal remains coherent.

## 14. Pilot inputs and measurement

For a future dealer pilot, request a small anonymized export for 8–15 cars from one outlet. Ask first for inventory ID, stock freshness, model and variant, year, odometer, fuel, gearbox, ownership count, public quote basis, photos, available inspection findings and work status. Then request approved coverage terms, service summaries, charge responsibility and public sharing permissions. Ask for the official 52-field dictionary, classification benchmarks and who may approve corrections. A dealership spreadsheet, a redacted checklist and a short manager workshop can establish feasibility. None is required for the synthetic build.

Capture visit started, needs confirmed, stock viewed, pitch presented, feedback, proposal created/shared, drive requested/completed, waiting, follow-up and outcome. Record explicit booking or sale events only when actually entered. Avoid storing raw speech. Respect follow-up consent. For a later pilot measure discovery effort, factual corrections, walk-in to completed drive, drive to booking, booking to sale, achieved versus quoted price, stock days and completed follow-ups. Define cohorts and denominators before reporting. Do not infer conversion or profitability from generated demo events.

## 15. Required developer handoff

Deliver source code, migrations, versioned rules and prompts, synthetic fixtures, eight printable QR labels, example imports, a redacted provider configuration example, repeatable tests and a concise README. Document exact PowerShell setup and launch commands, local URLs, demo roles, safe seed/reset, application credential setup, LAN QR use, voice dependencies and how to reproduce the CTO demo. Include a decision log and a table of verified, simulated, failed and untested capabilities. State unresolved dealer dependencies honestly.

**Approval applies once per scope.** If the project has no approved plan, present it and wait. If the plan was already approved, resume the approved build from its latest verified checkpoint without restarting planning.
