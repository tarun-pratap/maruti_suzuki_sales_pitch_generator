import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '../api/client'
import type { Matches, MatchItem } from '../api/types'
import { ErrorBox, Loading } from '../components/Shell'
import { useReasonText } from '../components/presentation/Presentation'
import { inr, km } from '../lib/format'

export function FollowUpForm({ visitId, kind, onDone }: { visitId: number; kind: 'waiting_for_stock' | 'callback'; onDone: () => void }) {
  const { t } = useTranslation()
  const [consent, setConsent] = useState(false)
  const [ref, setRef] = useState('')
  const [err, setErr] = useState<unknown>(null)
  const submit = async () => {
    try { await post(`/visits/${visitId}/follow-ups`, { kind, consent, contact_ref: ref || null }); onDone() } catch (e) { setErr(e) }
  }
  return (
    <div className="stack">
      <label className="row"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} style={{ width: 22, height: 22 }} /> {t('actions.consent')}</label>
      <label className="field">{t('actions.contactRef')}
        <input className="input" maxLength={120} value={ref} onChange={(e) => setRef(e.target.value)} />
      </label>
      {err != null && <ErrorBox error={err} />}
      <div><button className="btn btn-primary" disabled={!consent} onClick={submit}>{t('actions.followUp')}</button></div>
    </div>
  )
}

function Car({ m, onOpen }: { m: MatchItem; onOpen: () => void }) {
  const { t } = useTranslation()
  const reason = useReasonText()
  const f = m.fit
  const lines: [string, string, typeof f.soft_matches[number]][] = [
    ...f.hard_mismatches.map((r) => ['✕', 'var(--bad)', r] as [string, string, typeof r]),
    ...f.unknown_hard.map((r) => ['?', 'var(--warn)', r] as [string, string, typeof r]),
    ...f.soft_matches.map((r) => ['✓', 'var(--ok)', r] as [string, string, typeof r]),
    ...(f.soft_misses ?? []).map((r) => ['–', 'var(--ink-3)', r] as [string, string, typeof r]),
  ]
  return (
    <article className="card stack" style={{ minWidth: 0 }}>
      <div className="row">
        <b>{m.year} {m.model} {m.variant}</b>
        <span className="spacer" />
        <span className="small muted">{m.stock_id}</span>
      </div>
      <div className="small">{t(`fuel.${m.fuel}`)} · {t(`gearbox.${m.gearbox}`)} · {km(m.odometer_km)} km</div>
      <div className="num" style={{ fontSize: 20, fontWeight: 700 }}>{inr(f.affordability.compared_total_inr ?? m.base_price_inr)}</div>
      <ul className="small" style={{ listStyle: 'none', padding: 0, display: 'grid', gap: 4 }}>
        {lines.map(([mark, color, r], i) => <li key={i}><b aria-hidden style={{ color, display: 'inline-block', width: 18 }}>{mark}</b>{reason(r)}</li>)}
      </ul>
      <div><button className="btn" onClick={onOpen}>{t('matches.open')}</button></div>
    </article>
  )
}

export function MatchesPage() {
  const { visitId } = useParams()
  const vid = Number(visitId)
  const { t } = useTranslation()
  const nav = useNavigate()
  const [all, setAll] = useState(false)
  const [follow, setFollow] = useState(false)
  const [saved, setSaved] = useState(false)
  const q = useQuery({ queryKey: ['matches', vid], queryFn: () => get<Matches>(`/visits/${vid}/matches`) })
  if (q.isLoading) return <Loading />
  if (q.error || !q.data) return <div className="page"><ErrorBox error={q.error} onRetry={() => q.refetch()} /></div>
  const m = q.data
  const open = async (id: number) => { await post(`/visits/${vid}/select`, { vehicle_id: id }); nav(`/visits/${vid}/cars/${id}`) }
  const grid = (items: MatchItem[]) => (
    <div style={{ display: 'grid', gap: 12, gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))' }}>
      {items.map((x) => <Car key={x.vehicle_id} m={x} onOpen={() => open(x.vehicle_id)} />)}
    </div>
  )
  return (
    <div className="page stack">
      <div className="row">
        <h1 style={{ fontSize: 24 }}>{t('matches.title')}</h1>
        <span className="spacer" />
        <Link className="btn" to={`/visits/${vid}/needs`}>{t('matches.editNeeds')}</Link>
      </div>
      {m.no_match && (
        <div className="banner banner-warn stack" role="status">
          <b>{t('matches.noMatch')}</b>
          <span>{t('matches.keepNeeds')}</span>
          {saved ? <span>{t('actions.followUpSaved')}</span> : follow
            ? <FollowUpForm visitId={vid} kind="waiting_for_stock" onDone={() => { setSaved(true); setFollow(false) }} />
            : <div><button className="btn" onClick={() => setFollow(true)}>{t('matches.waiting')}</button></div>}
        </div>
      )}
      {m.top.length > 0 && <section className="stack"><h2 style={{ fontSize: 18 }}>{t('matches.top')}</h2>{grid(m.top)}</section>}
      {m.needs_confirmation.length > 0 && <section className="stack"><h2 style={{ fontSize: 18 }}>{t('matches.confirm')}</h2>{grid(m.needs_confirmation)}</section>}
      <button className="btn btn-ghost" aria-expanded={all} onClick={() => setAll(!all)} style={{ alignSelf: 'flex-start' }}>{t('matches.allStock')}</button>
      {all && (
        <>
          {m.more_eligible.length > 0 && grid(m.more_eligible)}
          {m.not_matching.length > 0 && <section className="stack"><h2 style={{ fontSize: 18 }}>{t('matches.notMatching')}</h2>{grid(m.not_matching)}</section>}
        </>
      )}
    </div>
  )
}
