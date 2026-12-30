import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '../api/client'
import type { Matches, MatchItem } from '../api/types'
import { ErrorBox, Loading } from '../components/Shell'
import { useReasonText } from '../components/presentation/Presentation'
import { inr, km } from '../lib/format'
import { Icon, type IconName } from '../components/Icon'
import s from './pages.module.css'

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
      <label className="row" style={{ alignItems: 'flex-start', flexWrap: 'nowrap' }}><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} style={{ width: 22, height: 22, flex: 'none' }} /> {t('actions.consent')}</label>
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
  type R = typeof f.soft_matches[number]
  const lines: [IconName, string, R][] = [
    ...f.hard_mismatches.map((r) => ['x', s.markBad, r] as [IconName, string, R]),
    ...f.unknown_hard.map((r) => ['info', s.markWarn, r] as [IconName, string, R]),
    ...f.soft_matches.map((r) => ['check', s.markOk, r] as [IconName, string, R]),
    ...(f.soft_misses ?? []).map((r) => ['dot', s.markMuted, r] as [IconName, string, R]),
  ]
  return (
    <article className={`card ${s.carCard}`}>
      <div className={s.carTop}>
        <span className={s.invThumb} aria-hidden><Icon name="car" size={22} strokeWidth={1.6} /></span>
        <div className={s.carName}>
          <b>{m.year} {m.model} {m.variant}</b>
          <span className="small subtle">{m.stock_id} · {t(`fuel.${m.fuel}`)} · {t(`gearbox.${m.gearbox}`)} · {km(m.odometer_km)} km</span>
        </div>
      </div>
      <div className={s.carBody}>
        <div className={s.carPrice}>{inr(f.affordability.compared_total_inr ?? m.base_price_inr)}</div>
        {lines.length > 0 && <ul className={s.reasons}>
          {lines.map(([icon, cls, r], i) => <li key={i}><span className={`${s.mark} ${cls}`} aria-hidden><Icon name={icon} size={12} strokeWidth={3} /></span>{reason(r)}</li>)}
        </ul>}
      </div>
      <div className={s.carFoot}><button className="btn btn-sm btn-primary" onClick={onOpen}>{t('matches.open')}<Icon name="arrowRight" size={16} /></button></div>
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
    <div className="grid-cards">
      {items.map((x) => <Car key={x.vehicle_id} m={x} onOpen={() => open(x.vehicle_id)} />)}
    </div>
  )
  return (
    <div className="page stack">
      <div className="page-head">
        <div><span className="eyebrow">#{vid}</span><h1 className="page-title">{t('matches.title')}</h1></div>
        <span className="spacer" />
        <Link className="btn btn-soft" to={`/visits/${vid}/needs`}><Icon name="user" size={16} />{t('matches.editNeeds')}</Link>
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
      {m.top.length > 0 && <section className="stack"><div className={s.groupHead}><h2>{t('matches.top')}</h2><span className="pill pill-ok">{m.top.length}</span></div>{grid(m.top)}</section>}
      {m.needs_confirmation.length > 0 && <section className="stack"><div className={s.groupHead}><h2>{t('matches.confirm')}</h2><span className="pill pill-warn">{m.needs_confirmation.length}</span></div>{grid(m.needs_confirmation)}</section>}
      <button className="btn" aria-expanded={all} onClick={() => setAll(!all)} style={{ alignSelf: 'flex-start' }}>{t('matches.allStock')}<Icon name="chevronDown" size={16} /></button>
      {all && (
        <>
          {m.more_eligible.length > 0 && grid(m.more_eligible)}
          {m.not_matching.length > 0 && <section className="stack"><div className={s.groupHead}><h2>{t('matches.notMatching')}</h2><span className="pill pill-muted">{m.not_matching.length}</span></div>{grid(m.not_matching)}</section>}
        </>
      )}
    </div>
  )
}
