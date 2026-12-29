// Response types for the endpoints the UI uses (mirrors backend/app/api/*).
import type { Locale } from '../i18n'

export type Me = {
  user_id: number; email: string; display_name: string; ui_locale: Locale; ai_configured: boolean
  dealers: { dealer_id: number | null; name: string | null; roles: string[] }[]
}

export type VehicleRow = {
  vehicle_id: number; stock_id: string; model: string; variant: string; year: number | null; fuel: string
  gearbox: string; odometer_km: number | null; base_price_inr: number | null; availability: string
  sales_status: string; drive_clearance: string; revision: number; open_tasks: number
}

export type Needs = {
  customer_name?: string | null; model?: string | null; model_strength?: Strength; budget_inr?: number | null
  budget_basis?: 'vehicle_only' | 'before_insurance' | 'all_in' | null; fuel?: string | null; fuel_strength?: Strength
  transmission?: 'manual' | 'automatic' | null; transmission_strength?: Strength; priority?: string | null
  concerns?: string[]; uses?: string[]; daily_km?: number | null; family_size?: number | null
  timeline?: string | null; language?: Locale
}
export type Strength = 'must' | 'prefer' | 'either'

export type Visit = {
  visit_id: number; status: string; outcome: string | null; locale: Locale; pref_revision: number; needs: Needs
  current_vehicle_id: number | null; needs_history: { revision: number; source: string; changes: unknown; at: string }[]
  events: { type: string; at: string; vehicle_id: number | null }[]
}

export type Reason = { code: string; params: Record<string, unknown> }
export type Fit = {
  status: 'eligible' | 'needs_confirmation' | 'mismatch' | 'unavailable'
  hard_mismatches: Reason[]; unknown_hard: Reason[]; soft_matches: Reason[]; soft_misses?: Reason[]
  affordability: { status: string; basis: string | null; budget_inr: number | null; compared_total_inr: number | null; remaining_inr: number | null; missing: string[] }
  sale_blocked?: boolean; drive_blocked?: boolean
}
export type MatchItem = Omit<VehicleRow, 'availability' | 'sales_status' | 'drive_clearance' | 'revision' | 'open_tasks'> & { fit: Fit }
export type Matches = {
  pref_revision: number; needs: Needs; top: MatchItem[]; more_eligible: MatchItem[]; needs_confirmation: MatchItem[]
  not_matching: MatchItem[]; no_match: boolean
}

export type Media = { id: string; url: string; area: string; kind: string; caption: string | null; illustration: boolean }
export type Notice = {
  key: string; kind: string; severity: 'material' | 'standard'; title: string; detail: string | null
  blocks: string | null; component: string | null; photo_ids?: string[]; evidence_ids?: string[]; payer?: string | null; work_status?: string | null
}
export type Proof = { fact_key: string; title: string; statement: string; check: string | null; observed_on: string | null; evidence_ids: string[]; photo_ids: string[]; depends_on: string[] }
export type Hook = { fact_key: string; title: string; benefit: string; show_at_car: string; proof: Proof | null; pending: Notice[]; depends_on: string[] }
export type Segment = { kind: 'fact' | 'bridge' | 'invite'; text: string; refs: string[] }
export type Pitch = {
  hooks: Hook[]; story: Segment[]; spoken_text: string | null; speech: { opening: string; story: string } | null
  objection_response: Segment[] | null; policy_ids: string[]
}
export type QuoteLine = { kind: string; label_en: string; label_hi: string; amount_inr: number | null; status: string; mandatory: boolean }

export type Presentation = {
  vehicle_id: number; locale: Locale; fictional: boolean
  identity: { stock_id: string; year: number | null; model: string; variant: string; fuel: string; cng_origin: string | null; gearbox: string; odometer_km: number | null; odometer_date: string | null; owner_count: number | null; colour: string | null; hero: Media | null }
  availability: { available: boolean; status: string; sale_blocked: boolean; drive_blocked: boolean; drive_status: string }
  price: { vehicle_inr: number; total_before_insurance_inr: number; total_all_in_inr: number | null; insurance_status: string; quote_date: string; valid_until: string | null; is_current: boolean; lines: QuoteLine[]; inclusions: string[]; exclusions: string[] }
  fit: Fit | null
  notices: Notice[]
  pitch: Pitch | null
  pitch_state: { revision_id: number; revision_no: number; status: string; has_locale: boolean; locales: string[]; outdated_preferences: boolean; created_at: string; change_note: string | null } | null
  records: Proof[]
  condition: { completed: { id: string; date: string | null; description: string; included_in_quote: boolean | null; payer: string | null; bill_ref: string | null; amount_inr: number | null; component: string }[]; before_delivery: Notice[]; findings: Notice[]; buyer_may_pay: Notice[] }
  details: {
    inspection: { id: string; date: string | null; result: string; checkpoints: number | null; rating: { value: string; scale: string; scope: string } | null }[]
    underbody: { photos: Media[]; findings: { id: string; date: string | null; text: string; result: string }[] }
    service: { entries: { id: string; date: string | null; workshop: string; odometer_km: number | null }[]; coverage: string | null }
    ownership: { owner_count: number | null; owner_count_confirmed: boolean; previous_usage: string | null; reason_for_sale: string | null }
    documents: { kind: string; status: string; as_of: string | null }[]
    coverage: { id: string; issuer: string; months: number | null; km_limit: number | null; end_date: string | null; limits: string | null; terms_ref: string | null }[]
    equipment: { id: string; feature: string; origin: string | null; present: string; working: string; checked_on: string | null }[]
    certification: { status: string; valid_until: string | null }
    quote: { lines: QuoteLine[] }
  }
  gallery: Media[]
  actions: { can_create_proposal: boolean; can_request_drive: boolean; drive_preference_only: boolean }
  versions: Record<string, number | string | null>
  staff?: {
    visit_id: number; needs: Needs; elevator_cue: string | null; dse_cues: { text: string; refs: string[] }[]
    warnings: unknown[]; suppressed: unknown[]
    selection: { final: string[]; lead_reason: string | null; ranked: { fact_key: string; total: number; relevance: number; distinction: number; evidence: number; benefit: number; relevance_signal: string | null }[]; gated_out: [string, string][]; duplicates: [string, string][]; passages: string[] } | null
    research_summary: Record<string, number>; open_tasks: number; held_facts: string[]; ai_configured: boolean
  }
  // public car page extras
  available?: boolean
  personalization?: { enabled: boolean; has_preferences: boolean }
  stock_ref?: string
}

export type RunStatus = { run_id: number; status: string; detail: Record<string, unknown> | null; trace: unknown[] }

export type Research = {
  vehicle_id: number; stock_id: string; revision: number; catalogue_version: string; totals: Record<string, number>; note: string
  groups: { group: string; label_en: string; label_hi: string; counts: Record<string, number>; items: ResearchItem[] }[]
  facts: { fact_key: string; title_en: string; title_hi: string; statement_en: string; statement_hi: string; evidence_ids: string[]; hold: boolean; audience: string }[]
  disclosures: { key: string; kind: string; severity: string; title_en: string; title_hi: string; detail_en: string | null; detail_hi: string | null }[]
  tasks: { id: number; kind: string; item_id: string | null; fact_key: string | null; message: string; status: string; created_at: string }[]
}
export type ResearchItem = {
  item_id: string; label_en: string; label_hi: string; rule: string; supplementary: boolean; result: string
  verification: string | null; visibility: string; reason: string; follow_up: string | null; actual_value: unknown
  evidence_ids: string[]; fact_keys: string[]; disclosure_keys: string[]; as_of: string | null
}
