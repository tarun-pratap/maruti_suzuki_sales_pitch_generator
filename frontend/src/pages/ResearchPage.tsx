import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '../api/client'
import { rolesOf, useMe } from '../api/hooks'
import type { Research, ResearchItem } from '../api/types'
import { ErrorBox, Loading } from '../components/Shell'

// The exception queue stays short: conflicts and pending checks. Unknowns with a follow-up are grouped separately.
const EXCEPTION = new Set(['conflicting', 'pending_verification'])
const tone: Record<string, string> = { applicable: 'pill-ok', not_applicable: 'pill-muted', unknown: 'pill-muted', pending_verification: 'pill-warn', conflicting: 'pill-bad', excluded_by_policy: 'pill-muted' }

function Item({ it, vehicleId, hi }: { it: ResearchItem; vehicleId: number; hi: boolean }) {
  const { t } = useTranslation()
  const [flag, setFlag] = useState(false)
  const [msg, setMsg] = useState('')
  const [sent, setSent] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const send = async () => {
    try { await post(`/vehicles/${vehicleId}/review`, { item_id: it.item_id, message: msg }); setSent(true); setFlag(false) } catch (e) { setErr(e) }
  }
  return (
    <details style={{ borderTop: '1px solid var(--line)', padding: '8px 0' }}>
      <summary className="row" style={{ cursor: 'pointer' }}>
        <b style={{ width: 44 }}>{it.item_id}</b>
        <span>{hi ? it.label_hi : it.label_en}</span>
        <span className="spacer" />
        <span className={`pill ${tone[it.result] ?? 'pill-muted'}`}>{t(`research.result.${it.result}`)}</span>
        {it.verification && <span className="small muted">{it.verification}</span>}
      </summary>
      <div className="stack small" style={{ padding: '8px 0 0 52px' }}>
        <div><b>{t('research.reason')}:</b> {it.reason}</div>
        {it.actual_value != null && <div><b>{t('research.source')}:</b> <code>{JSON.stringify(it.actual_value)}</code></div>}
        {it.evidence_ids.length > 0 && <div><b>{t('research.evidence')}:</b> {it.evidence_ids.join(', ')}{it.as_of ? ` · ${it.as_of}` : ''}</div>}
        {it.follow_up && <div><b>{t('research.followUp')}:</b> {it.follow_up}</div>}
        {(it.fact_keys.length > 0 || it.disclosure_keys.length > 0) && <div className="muted">{[...it.fact_keys, ...it.disclosure_keys].join(', ')} · {it.rule}</div>}
        {sent ? <span role="status">{t('research.flagged')}</span> : flag ? (
          <div className="stack">
            <label className="field">{t('research.flagHelp')}<textarea className="input" rows={2} maxLength={500} value={msg} onChange={(e) => setMsg(e.target.value)} /></label>
            <div className="row"><button className="btn btn-sm btn-primary" disabled={msg.trim().length < 3} onClick={send}>{t('dse.send')}</button>
              <button className="btn btn-sm" onClick={() => setFlag(false)}>{t('app.cancel')}</button></div>
          </div>
        ) : <div><button className="btn btn-sm" onClick={() => setFlag(true)}>{t('research.flag')}</button></div>}
        {err != null && <ErrorBox error={err} />}
      </div>
    </details>
  )
}

export function ResearchPage() {
  const { vehicleId } = useParams()
  const id = Number(vehicleId)
  const { t, i18n } = useTranslation()
  const hi = i18n.language.startsWith('hi')
  const { data: me } = useMe()
  const roles = rolesOf(me)
  const q = useQuery({ queryKey: ['research', id], queryFn: () => get<Research>(`/vehicles/${id}/research`) })
  const [busy, setBusy] = useState(false)
  if (q.isLoading) return <Loading />
  if (!q.data) return <div className="page"><ErrorBox error={q.error} /></div>
  const r = q.data
  const all = r.groups.flatMap((g) => g.items)
  const exceptions = all.filter((i) => EXCEPTION.has(i.result))
  const followUps = all.filter((i) => i.result === 'unknown' && i.follow_up)
  const openTasks = r.tasks.filter((tk) => tk.status === 'open')
  const rerun = async () => { setBusy(true); try { await post(`/vehicles/${id}/research/rerun`); await q.refetch() } finally { setBusy(false) } }
  return (
    <div className="page stack">
      <div className="row">
        <h1 className="page-title">{t('research.title')} · {r.stock_id}</h1>
        <span className="pill pill-muted">rev {r.revision} · {r.catalogue_version}</span>
        <span className="spacer" />
        {(roles.has('inventory_reviewer') || roles.has('dealer_manager')) && <button className="btn" disabled={busy} onClick={rerun}>{t('research.rerun')}</button>}
      </div>
      <p className="small muted">{t('research.catalogueNote')}</p>
      <section className="card">
        <h2 className="section-title">{t('research.summary')}</h2>
        <div className="row" style={{ marginTop: 8 }}>
          {Object.entries(r.totals).map(([k, v]) => <span key={k} className={`pill ${tone[k] ?? 'pill-muted'}`}>{t(`research.result.${k}`, { defaultValue: k })}: {v}</span>)}
        </div>
      </section>
      {(exceptions.length > 0 || openTasks.length > 0 || followUps.length > 0) && (
        <section className="card stack">
          <h2 className="section-title">{t('research.exceptions')}</h2>
          {openTasks.map((tk) => <div key={tk.id} className="banner banner-warn small">#{tk.id} {tk.kind}: {tk.message} {tk.fact_key && `(${tk.fact_key})`}</div>)}
          {exceptions.map((it) => <Item key={`x-${it.item_id}`} it={it} vehicleId={id} hi={hi} />)}
          {followUps.length > 0 && (
            <details>
              <summary className="small" style={{ cursor: 'pointer' }}>{t('research.result.unknown')} · {t('research.followUp')} ({followUps.length})</summary>
              {followUps.map((it) => <Item key={`f-${it.item_id}`} it={it} vehicleId={id} hi={hi} />)}
            </details>
          )}
        </section>
      )}
      {r.groups.map((g) => (
        <details key={g.group} className="card">
          <summary className="row" style={{ cursor: 'pointer' }}>
            <h2 className="section-title">{hi ? g.label_hi : g.label_en}</h2><span className="spacer" />
            {Object.entries(g.counts).filter(([, v]) => v).map(([k, v]) => <span key={k} className={`pill ${tone[k] ?? 'pill-muted'}`}>{t(`research.result.${k}`, { defaultValue: k })} {v}</span>)}
          </summary>
          {g.items.map((it) => <Item key={it.item_id} it={it} vehicleId={id} hi={hi} />)}
        </details>
      ))}
      <section className="card stack">
        <h2 className="section-title">{t('research.facts')}</h2>
        <ul className="small" style={{ paddingLeft: 18 }}>{r.facts.map((f) => (
          <li key={f.fact_key}><b>{hi ? f.title_hi : f.title_en}</b> — {hi ? f.statement_hi : f.statement_en} <span className="muted">[{f.evidence_ids.join(', ')}]</span>{f.hold && <span className="pill pill-bad"> {t('dse.heldFacts')}</span>}</li>))}</ul>
        <h2 className="section-title">{t('research.disclosures')}</h2>
        <ul className="small" style={{ paddingLeft: 18 }}>{r.disclosures.map((d) => (
          <li key={d.key}><b>{hi ? d.title_hi : d.title_en}</b>{(hi ? d.detail_hi : d.detail_en) ? ` — ${hi ? d.detail_hi : d.detail_en}` : ''} <span className="muted">({d.severity})</span></li>))}</ul>
      </section>
    </div>
  )
}
