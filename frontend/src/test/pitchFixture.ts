// TEST-ONLY data. A hand-written pitch shaped like a validated revision, used to exercise the hook-card UI.
// It never ships in the app bundle (only *.test.tsx import it) and is not shown as AI output anywhere.
import type { Pitch, Presentation } from '../api/types'
import raw from './fixtures/tv001.json'

export const staffView = raw.staff as unknown as Presentation
export const presentView = raw.present as unknown as Presentation

const proof = (k: string) => staffView.records.find((r) => r.fact_key.includes(k)) ?? staffView.records[0]

export const testPitch: Pitch = {
  hooks: ['R07', 'R22', 'R20', 'R17', 'R33'].map((k, i) => ({
    fact_key: proof(k).fact_key, title: `Test hook ${i + 1}`, benefit: `Test benefit ${i + 1}`,
    show_at_car: `Test check ${i + 1}`, proof: proof(k), pending: [], depends_on: [],
  })),
  story: [{ kind: 'fact', text: 'Test story fact.', refs: [] }, { kind: 'invite', text: 'Test invite.', refs: [] }],
  spoken_text: null, speech: null, objection_response: null, policy_ids: [],
}

export const withPitch = (v: Presentation): Presentation => ({ ...v, pitch: testPitch, versions: { ...v.versions, pitch_revision: 1 } })
