import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { get, post } from '../api/client'
import type { Presentation } from '../api/types'
import type { Locale } from '../i18n'
import { useDictation } from '../speech/dictation'
import type { PitchBody } from '../hooks/usePitchRun'
import { ErrorBox } from './Shell'
import { Icon } from './Icon'

type Rev = { revision_id: number; revision_no: number; status: string; change_note: string | null; created_at: string; locales: string[]; hooks: Record<string, string[]>; story: Record<string, string[]>; lead: string | null }

const CHIPS = ['cost_after_purchase', 'price_comparison', 'seller_reason', 'inspect_underbody'] as const
const EDITS = ['shorter', 'simpler', 'more_family', 'more_costs', 'warmer'] as const
const OUTCOMES = ['proposal_saved', 'drive_requested', 'waiting_for_stock', 'follow_up', 'closed_no_action'] as const

/** Private DSE workspace. Mounted only in staff mode: Present mode does not render it at all. */
export function DsePanel({ data, visitId, locale, run, running, onClose }: {
  data: Presentation; visitId: number; locale: Locale; running: boolean; onClose: () => void
  run: (b: Omit<PitchBody, 'vehicle_id' | 'locale'>) => void
}) {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const qc = useQueryClient()
  const staff = data.staff!
  const [text, setText] = useState('')
  const [challenge, setChallenge] = useState('')
  const [compare, setCompare] = useState<number[]>([])
  const [fb, setFb] = useState(false)
  const [outcome, setOutcome] = useState<(typeof OUTCOMES)[number]>('closed_no_action')
  const [err, setErr] = useState<unknown>(null)
  const dict = useDictation(i18n.language as Locale)
  const revs = useQuery({ queryKey: ['revisions', visitId, data.vehicle_id, data.versions.pitch_revision],
    queryFn: () => get<{ revisions: Rev[] }>(`/visits/${visitId}/vehicles/${data.vehicle_id}/revisions`) })

  const factOptions = [
    ...(data.pitch?.hooks ?? []).map((h) => ({ key: h.fact_key, title: h.title })),
    ...data.records.filter((r) => !(data.pitch?.hooks ?? []).some((h) => h.fact_key === r.fact_key)).map((r) => ({ key: r.fact_key, title: r.title })),
  ]
  const sendText = () => { const v = (dict.transcript || text).trim(); if (v) { run({ intent: 'objection', text: v }); setText(''); dict.setTranscript('') } }
  const feedback = async (rating: 1 | -1) => {
    try {
      await post(`/visits/${visitId}/feedback`, { audience: 'dse_quality', vehicle_id: data.vehicle_id, pitch_revision_id: data.pitch_state?.revision_id ?? null, rating })
      setFb(true)
    } catch (e) { setErr(e) }
  }
  const endVisit = async () => {
    try {
      await post(`/visits/${visitId}/close`, { outcome })
      qc.clear()
      nav('/', { replace: true, state: { cleared: true } })
    } catch (e) { setErr(e) }
  }
  const sel = staff.selection
  const cmp = (revs.data?.revisions ?? []).filter((r) => compare.includes(r.revision_id))

  return (
    <aside aria-label={t('dse.panel')} className="drawer">
      <div className="drawer-head">
        <span className="avatar" aria-hidden><Icon name="panel" size={16} /></span>
        <h2>{t('dse.panel')}</h2><span className="spacer" />
        <button className="btn btn-sm" onClick={onClose}>{t('app.close')}</button>
      </div>
      <div className="drawer-body">
        {err != null && <ErrorBox error={err} />}
        {(staff.elevator_cue || staff.dse_cues.length > 0) && (
          <section className="drawer-group">
            <h3><Icon name="sparkle" size={15} />{t('dse.cues')}</h3>
            {staff.elevator_cue && <p className="banner banner-info"><b>{t('present.elevatorCue')}:</b> {staff.elevator_cue}</p>}
            <ol style={{ paddingLeft: 20 }}>{staff.dse_cues.map((c, i) => <li key={i}>{c.text}</li>)}</ol>
          </section>
        )}

        <section className="drawer-group">
          <h3><Icon name="user" size={15} />{t('dse.concerns')}</h3>
          <div className="chips">
            {CHIPS.map((c) => <button key={c} className="chip" disabled={running} onClick={() => run({ intent: 'objection', chip: c })}>{t(`dse.chip.${c}`)}</button>)}
          </div>
          <label className="field">{t('dse.freeText')}
            <textarea className="input" rows={2} maxLength={600} value={dict.listening ? dict.transcript : text} onChange={(e) => setText(e.target.value)} />
          </label>
          <div className="row">
            {dict.supported && (
              <button className="btn btn-sm" aria-pressed={dict.listening} onPointerDown={(e) => { e.preventDefault(); dict.start() }} onPointerUp={dict.stop}
                onPointerLeave={() => dict.listening && dict.stop()} title={t('capture.privacy')}><Icon name="mic" size={16} />{dict.listening ? t('capture.dictating') : t('capture.dictate')}</button>
            )}
            <button className="btn btn-sm btn-primary" disabled={running || !(text.trim() || dict.transcript.trim())} onClick={sendText}>{t('dse.send')}</button>
          </div>
          {dict.supported && <p className="small muted">{t('capture.privacy')}</p>}
          <Link className="btn btn-sm" to={`/visits/${visitId}/needs?back=cars/${data.vehicle_id}`}>{t('dse.changeNeeds')}</Link>
        </section>

        {data.pitch && (
          <section className="drawer-group">
            <h3><Icon name="wrench" size={15} />{t('dse.edits')}</h3>
            <div className="chips">{EDITS.map((e) => <button key={e} className="chip" disabled={running} onClick={() => run({ intent: 'edit', instruction: e })}>{t(`dse.edit.${e}`)}</button>)}</div>
            <div className="row">
              <span>{t('dse.feedback')}</span>
              {fb ? <span className="small">{t('dse.thanks')}</span> : <>
                <button className="btn btn-sm" onClick={() => feedback(1)}>👍 {t('dse.useful')}</button>
                <button className="btn btn-sm" onClick={() => feedback(-1)}>👎 {t('dse.notUseful')}</button>
              </>}
            </div>
          </section>
        )}

        {factOptions.length > 0 && (
          <section className="drawer-group">
            <h3><Icon name="alert" size={15} />{t('dse.challenge')}</h3>
            <p className="small muted">{t('dse.challengeHelp')}</p>
            <select className="input" value={challenge} onChange={(e) => setChallenge(e.target.value)} aria-label={t('dse.challenge')}>
              <option value="">—</option>
              {factOptions.map((f) => <option key={f.key} value={f.key}>{f.title}</option>)}
            </select>
            <div><button className="btn btn-sm btn-danger" disabled={!challenge || running}
              onClick={() => { run({ intent: 'fact_challenge', fact_key: challenge, text: text || undefined }); setChallenge('') }}>{t('dse.challengeSend')}</button></div>
          </section>
        )}

        {sel && (
          <details className="drawer-group">
            <summary>{t('dse.selection')}</summary>
            {sel.lead_reason && <p className="small"><b>{t('dse.lead')}:</b> {sel.lead_reason}</p>}
            <table className="table small">
              <thead><tr><th>fact</th><th>Σ</th><th>rel</th><th>dist</th><th>ev</th><th>ben</th></tr></thead>
              <tbody>{sel.ranked.map((r) => (
                <tr key={r.fact_key} style={sel.final.includes(r.fact_key) ? { fontWeight: 700 } : undefined}>
                  <td>{r.fact_key}</td><td className="num">{r.total.toFixed(2)}</td><td className="num">{r.relevance.toFixed(2)}</td>
                  <td className="num">{r.distinction.toFixed(2)}</td><td className="num">{r.evidence.toFixed(2)}</td><td className="num">{r.benefit.toFixed(2)}</td>
                </tr>))}</tbody>
            </table>
            {sel.passages.length > 0 && <p className="small">Policy: {sel.passages.join(', ')}</p>}
          </details>
        )}

        <details className="drawer-group">
          <summary>{t('dse.revisions')} <span className="pill pill-muted">{revs.data?.revisions.length ?? 0}</span></summary>
          <ul style={{ listStyle: 'none', padding: 0 }} className="stack">
            {(revs.data?.revisions ?? []).map((r) => (
              <li key={r.revision_id} className="row small">
                <input type="checkbox" aria-label={`${t('dse.compare')} ${r.revision_no}`} checked={compare.includes(r.revision_id)}
                  onChange={(e) => setCompare(e.target.checked ? [...compare, r.revision_id].slice(-2) : compare.filter((x) => x !== r.revision_id))} />
                <b>{t('pitch.revision', { n: r.revision_no })}</b>
                <span className={`pill ${r.status === 'current' ? 'pill-ok' : 'pill-muted'}`}>{r.status}</span>
                <span className="muted">{r.change_note}</span>
              </li>
            ))}
          </ul>
          {cmp.length === 2 && (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }} className="small">
              {cmp.map((r) => (
                <div key={r.revision_id} className="card">
                  <b>{t('pitch.revision', { n: r.revision_no })}</b>
                  <ol style={{ paddingLeft: 18 }}>{(r.hooks[locale] ?? r.hooks[r.locales[0]] ?? []).map((h, i) => <li key={i}>{h}</li>)}</ol>
                </div>
              ))}
            </div>
          )}
        </details>

        <details className="drawer-group">
          <summary>{t('dse.research')}</summary>
          <ul className="small" style={{ paddingLeft: 18 }}>
            {Object.entries(staff.research_summary).map(([k, v]) => <li key={k}>{t(`research.result.${k}`, { defaultValue: k })}: {v}</li>)}
          </ul>
          {staff.held_facts.length > 0 && <p className="small"><b>{t('dse.heldFacts')}:</b> {staff.held_facts.join(', ')}</p>}
          <Link className="btn btn-sm" to={`/vehicles/${data.vehicle_id}/research`}>{t('research.title')}</Link>
        </details>

        <section className="drawer-group danger">
          <h3><Icon name="logout" size={15} />{t('dse.endVisit')}</h3>
          <select className="input" value={outcome} onChange={(e) => setOutcome(e.target.value as typeof outcome)} aria-label={t('dse.outcome')}>
            {OUTCOMES.map((o) => <option key={o} value={o}>{t(`dse.outcomes.${o}`)}</option>)}
          </select>
          <div><button className="btn btn-danger" onClick={endVisit}>{t('dse.endVisit')}</button></div>
        </section>
      </div>
    </aside>
  )
}
