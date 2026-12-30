import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, get, patch, post } from '../api/client'
import type { Needs, Strength, Visit } from '../api/types'
import { ErrorBox, Loading } from '../components/Shell'
import { useDictation } from '../speech/dictation'
import { groupIndian } from '../lib/format'
import { useVehicles } from '../api/visits'
import type { Locale } from '../i18n'
import { Icon } from '../components/Icon'
import st from './pages.module.css'

const PRIORITIES = ['family_space', 'low_upfront_spend', 'parking_ease', 'connectivity', 'comfort', 'safety_equipment', 'documented_history', 'fuel_type', 'automatic_ease', 'style', 'coverage'] as const
const CONCERNS = ['upfront_expense', 'maintenance', 'condition_history', 'document_clarity', 'price_comparison'] as const
const USES = ['daily_commute', 'weekend_family_luggage', 'city_parking', 'highway_trips', 'first_car'] as const
const FUELS = ['petrol', 'diesel', 'cng', 'hybrid', 'electric'] as const
const STRENGTHS: Strength[] = ['must', 'prefer', 'either']

function Chips<T extends string>({ label, options, value, onChange, text, multi }: {
  label: string; options: readonly T[]; value: T | T[] | null | undefined; onChange: (v: never) => void; text: (o: T) => string; multi?: boolean
}) {
  const sel = (o: T) => (multi ? ((value as T[]) ?? []).includes(o) : value === o)
  const toggle = (o: T) => {
    if (multi) {
      const cur = (value as T[]) ?? []
      onChange((cur.includes(o) ? cur.filter((x) => x !== o) : [...cur, o]) as never)
    } else onChange((value === o ? null : o) as never)
  }
  return (
    <fieldset className={st.fieldset}>
      <legend>{label}</legend>
      <div className="chips">
        {options.map((o) => (
          <button type="button" key={o} className="chip" aria-pressed={sel(o)} onClick={() => toggle(o)}>{text(o)}</button>
        ))}
      </div>
    </fieldset>
  )
}

function Row({ children }: { children: ReactNode }) {
  return <div className={st.fieldRow}>{children}</div>
}

type Proposal = { extracted: Record<string, unknown>; evidence: { field: string; quote: string }[]; ambiguous_hard_constraints: string[]; notes_for_dse: string | null }

export function CapturePage() {
  const { visitId } = useParams()
  const vid = Number(visitId)
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const [sp] = useSearchParams()
  const qc = useQueryClient()
  const visit = useQuery({ queryKey: ['visit', vid], queryFn: () => get<Visit>(`/visits/${vid}`) })
  const vehicles = useVehicles()
  const models = useMemo(() => [...new Set((vehicles.data?.vehicles ?? []).map((v) => v.model))].sort(), [vehicles.data])
  const [n, setN] = useState<Needs | null>(null)
  const [more, setMore] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const [text, setText] = useState('')
  const [proposal, setProposal] = useState<Proposal | null>(null)
  const dict = useDictation(i18n.language as Locale)

  useEffect(() => { if (visit.data && !n) setN(visit.data.needs) }, [visit.data, n])
  useEffect(() => { if (dict.transcript) setText(dict.transcript) }, [dict.transcript])
  if (visit.isLoading || !n) return visit.error ? <div className="page"><ErrorBox error={visit.error} /></div> : <Loading />

  const set = (patchN: Partial<Needs>) => setN({ ...n, ...patchN })
  const back = sp.get('back')

  const save = async () => {
    setBusy(true); setErr(null)
    try {
      await patch(`/visits/${vid}/needs`, { expected_revision: visit.data!.pref_revision, needs: n, source: proposal ? 'dictation' : 'chips' })
      await qc.invalidateQueries({ queryKey: ['visit', vid] })
      await qc.invalidateQueries({ queryKey: ['presentation'] })
      nav(back ? `/visits/${vid}/${back}` : `/visits/${vid}/matches`)
    } catch (e) {
      if (e instanceof ApiError && e.code === 'stale') await visit.refetch()
      setErr(e)
    } finally { setBusy(false) }
  }

  const interpret = async () => {
    setBusy(true); setErr(null)
    try {
      const r = await post<{ proposal: Proposal }>(`/visits/${vid}/interpret`, { text })
      setProposal(r.proposal)
    } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  const applyProposal = () => {
    if (!proposal) return
    const x = proposal.extracted
    const upd: Partial<Needs> = {}
    for (const k of ['model', 'model_strength', 'budget_inr', 'budget_basis', 'fuel', 'fuel_strength', 'transmission', 'transmission_strength', 'priority', 'daily_km', 'family_size'] as const) {
      if (x[k] != null) (upd as Record<string, unknown>)[k] = x[k]
    }
    if (Array.isArray(x.concerns) && x.concerns.length) upd.concerns = [...new Set([...(n.concerns ?? []), ...(x.concerns as string[])])]
    if (Array.isArray(x.uses) && x.uses.length) upd.uses = [...new Set([...(n.uses ?? []), ...(x.uses as string[])])]
    if (x.preferred_language) upd.language = x.preferred_language as Locale
    set(upd)
    setProposal(null)
  }

  const fieldText = (k: string, v: unknown) => {
    if (v == null || (Array.isArray(v) && !v.length)) return null
    const tr = (ns: string, x: unknown) => t(`${ns}.${x}`, { defaultValue: String(x) })
    if (k === 'budget_inr') return `₹${groupIndian(Number(v))}`
    if (k === 'fuel') return tr('fuel', v)
    if (k.endsWith('_strength')) return tr('capture', v)
    if (k === 'priority') return tr('priority', v)
    if (k === 'concerns') return (v as string[]).map((c) => tr('concern', c)).join(', ')
    if (k === 'uses') return (v as string[]).map((c) => tr('use', c)).join(', ')
    if (k === 'budget_basis') return t(`capture.${v === 'vehicle_only' ? 'basisVehicle' : v === 'all_in' ? 'basisAllIn' : 'basisBefore'}`)
    return String(v)
  }

  return (
    <div className="page stack">
      <div className="page-head">
        <div><span className="eyebrow">#{vid}</span><h1 className="page-title">{t('capture.title')}</h1><p className="muted">{t('capture.subtitle')}</p></div>
      </div>
      {err != null && <ErrorBox error={err} />}
      <div className={st.capGrid}>
      <section className={`card ${st.fieldGroup}`}>
        <Chips label={t('capture.model')} options={models} value={n.model ?? null} onChange={(v: string | null) => set({ model: v })} text={(o) => o} />
        {n.model && <Chips label={t('capture.strength')} options={STRENGTHS} value={n.model_strength ?? 'prefer'} onChange={(v: Strength | null) => set({ model_strength: v ?? 'prefer' })} text={(o) => t(`capture.${o}`)} />}
        <Row>
          <label className="field">{t('capture.budget')}
            <input className="input num" inputMode="numeric" style={{ width: 180 }} placeholder="₹"
              value={n.budget_inr != null ? groupIndian(n.budget_inr) : ''}
              onChange={(e) => { const d = e.target.value.replace(/[^0-9]/g, ''); set({ budget_inr: d ? Number(d) : null, budget_basis: n.budget_basis ?? 'before_insurance' }) }} />
          </label>
          <Chips label={t('capture.basis')} options={['vehicle_only', 'before_insurance', 'all_in'] as const} value={n.budget_basis ?? null}
            onChange={(v: Needs['budget_basis']) => set({ budget_basis: v })}
            text={(o) => t(`capture.${o === 'vehicle_only' ? 'basisVehicle' : o === 'all_in' ? 'basisAllIn' : 'basisBefore'}`)} />
        </Row>
        <Row>
          <Chips label={t('capture.fuel')} options={FUELS} value={n.fuel ?? null} onChange={(v: string | null) => set({ fuel: v, fuel_strength: v ? (n.fuel_strength === 'either' ? 'prefer' : n.fuel_strength) : 'either' })} text={(o) => t(`fuel.${o}`)} />
          {n.fuel && <Chips label={t('capture.strength')} options={STRENGTHS} value={n.fuel_strength ?? 'prefer'} onChange={(v: Strength | null) => set({ fuel_strength: v ?? 'prefer' })} text={(o) => t(`capture.${o}`)} />}
        </Row>
        <Chips label={t('capture.priority')} options={PRIORITIES} value={n.priority ?? null} onChange={(v: string | null) => set({ priority: v })} text={(o) => t(`priority.${o}`)} />
        <button type="button" className="btn btn-soft" style={{ alignSelf: 'flex-start' }} aria-expanded={more} onClick={() => setMore(!more)}>{more ? '−' : '+'} {t('capture.more')}</button>
        {more && (
          <div className={st.fieldGroup} style={{ borderTop: '1px solid var(--line-2)', paddingTop: 18 }}>
            <Chips multi label={t('capture.uses')} options={USES} value={n.uses ?? []} onChange={(v: string[]) => set({ uses: v })} text={(o) => t(`use.${o}`)} />
            <Chips multi label={t('capture.concern')} options={CONCERNS} value={n.concerns ?? []} onChange={(v: string[]) => set({ concerns: v })} text={(o) => t(`concern.${o}`)} />
            <Row>
              <Chips label={t('capture.transmission')} options={['manual', 'automatic'] as const} value={n.transmission ?? null}
                onChange={(v: 'manual' | 'automatic' | null) => set({ transmission: v, transmission_strength: v ? 'prefer' : 'either' })} text={(o) => t(`gearbox.${o}`)} />
              {n.transmission && <Chips label={t('capture.strength')} options={STRENGTHS} value={n.transmission_strength ?? 'prefer'} onChange={(v: Strength | null) => set({ transmission_strength: v ?? 'prefer' })} text={(o) => t(`capture.${o}`)} />}
            </Row>
            <Row>
              <label className="field">{t('capture.dailyKm')}
                <input className="input num" inputMode="numeric" style={{ width: 110 }} value={n.daily_km ?? ''} onChange={(e) => { const d = e.target.value.replace(/\D/g, ''); set({ daily_km: d ? Math.min(1000, Number(d)) : null }) }} />
              </label>
              <label className="field">{t('capture.family')}
                <input className="input num" inputMode="numeric" style={{ width: 90 }} value={n.family_size ?? ''} onChange={(e) => { const d = e.target.value.replace(/\D/g, ''); set({ family_size: d ? Math.max(1, Math.min(12, Number(d))) : null }) }} />
              </label>
              <label className="field">{t('capture.name')}
                <input className="input" maxLength={40} style={{ width: 180 }} value={n.customer_name ?? ''} onChange={(e) => set({ customer_name: e.target.value || null })} />
              </label>
            </Row>
            <Chips label={t('capture.timeline')} options={['this_week', 'this_month', 'later', 'unknown'] as const} value={n.timeline ?? null} onChange={(v: Needs['timeline']) => set({ timeline: v })} text={(o) => t(`timeline.${o}`)} />
            <Chips label={t('capture.language')} options={['en-IN', 'hi-IN'] as const} value={n.language ?? 'en-IN'} onChange={(v: Locale | null) => set({ language: v ?? 'en-IN' })} text={(o) => (o === 'en-IN' ? 'English' : 'हिन्दी')} />
          </div>
        )}
      </section>

      <section className={`card stack ${st.capSide}`} aria-labelledby="dict">
        <h2 id="dict" className="section-title"><span className="avatar" aria-hidden><Icon name="mic" size={16} /></span>{t('capture.typeInstead')}</h2>
        {dict.supported ? (
          <>
            <p className="small muted">{t('capture.privacy')}</p>
            <button type="button" className={`btn ${st.micBtn}`} aria-pressed={dict.listening}
              onPointerDown={(e) => { e.preventDefault(); dict.start() }} onPointerUp={dict.stop} onPointerLeave={() => dict.listening && dict.stop()}
              onKeyDown={(e) => { if ((e.key === ' ' || e.key === 'Enter') && !dict.listening) { e.preventDefault(); dict.start() } }}
              onKeyUp={(e) => { if (e.key === ' ' || e.key === 'Enter') dict.stop() }}>
              <Icon name="mic" size={17} />{dict.listening ? t('capture.dictating') : t('capture.dictate')}
            </button>
          </>
        ) : <p className="small muted">{t('capture.noSpeech')}</p>}
        <textarea className="input" rows={2} maxLength={600} value={text} onChange={(e) => setText(e.target.value)} aria-label={t('capture.typeInstead')} />
        <div><button type="button" className="btn btn-soft" disabled={busy || text.trim().length < 2} onClick={interpret}><Icon name="sparkle" size={16} />{t('capture.interpret')}</button></div>
        {proposal && (
          <div className="banner banner-info stack" role="status">
            <b>{t('capture.confirmFields')}</b>
            <span className="small">{t('capture.proposed')}</span>
            <ul>
              {Object.entries(proposal.extracted).map(([k, v]) => {
                const txt = fieldText(k, v)
                if (!txt) return null
                const ev = proposal.evidence.find((e) => e.field === k)
                return <li key={k}><b>{k}</b>: {txt}{ev && <span className="muted"> — “{ev.quote}”</span>}{proposal.ambiguous_hard_constraints.includes(k) && <span className="pill pill-warn"> ?</span>}</li>
              })}
            </ul>
            {proposal.notes_for_dse && <p className="small">{proposal.notes_for_dse}</p>}
            <div className="row">
              <button className="btn btn-primary" onClick={applyProposal}>{t('capture.apply')}</button>
              <button className="btn" onClick={() => setProposal(null)}>{t('app.cancel')}</button>
            </div>
          </div>
        )}
      </section>
      </div>

      <div className={st.capFoot}>
        <button className="btn btn-primary btn-lg" disabled={busy} onClick={save}>{back ? t('capture.saveStay') : t('capture.save')}<Icon name="arrowRight" size={18} /></button>
        {back && <button className="btn btn-lg" onClick={() => nav(`/visits/${vid}/${back}`)}>{t('app.back')}</button>}
      </div>
    </div>
  )
}
