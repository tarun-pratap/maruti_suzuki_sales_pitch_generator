import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '../api/client'
import { newVisit, useVehicles } from '../api/visits'
import { useMe } from '../api/hooks'
import { ErrorBox } from '../components/Shell'
import { Icon, type IconName } from '../components/Icon'
import { inr, km } from '../lib/format'
import type { Locale } from '../i18n'
import s from './pages.module.css'

type VisitRow = { visit_id: number; status: string; outcome: string | null; created_at: string; current_vehicle_id: number | null }

const RECENT = 6

export function HomePage() {
  const { t, i18n } = useTranslation()
  const { data: me } = useMe()
  const nav = useNavigate()
  const cleared = (useLocation().state as { cleared?: boolean } | null)?.cleared
  const [q, setQ] = useState('')
  const [picking, setPicking] = useState(false)
  const [allVisits, setAllVisits] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const visits = useQuery({ queryKey: ['visits'], queryFn: () => get<{ visits: VisitRow[] }>('/visits') })
  const vehicles = useVehicles(q)
  const locale = i18n.language as Locale

  const explore = async () => {
    try { nav(`/visits/${await newVisit(locale)}/needs`) } catch (e) { setErr(e) }
  }
  const openCar = async (vehicleId: number) => {
    try {
      const id = await newVisit(locale)
      await post(`/visits/${id}/select`, { vehicle_id: vehicleId })
      nav(`/visits/${id}/cars/${vehicleId}`)
    } catch (e) { setErr(e) }
  }
  const pick = () => {
    setPicking(true)
    document.getElementById('inventory')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    document.getElementById('inv-search')?.focus({ preventScroll: true })
  }

  const tile = (icon: IconName, title: string, hint: string, primary: boolean) => (
    <>
      <span className={primary ? `${s.tileIcon} ${s.tileIconPrimary}` : s.tileIcon} aria-hidden><Icon name={icon} size={24} /></span>
      <span className={s.tileText}><b>{title}</b><span>{hint}</span></span>
      <Icon name="arrowRight" size={18} className={s.tileArrow} />
    </>
  )

  const list = visits.data?.visits ?? []
  const shown = allVisits ? list : list.slice(0, RECENT)

  return (
    <div className="page stack">
      {cleared && <div className="banner banner-info" role="status">{t('dse.cleared')}</div>}
      {me && !me.ai_configured && <div className="banner banner-warn row" role="status"><Icon name="alert" />{t('home.aiOff')}</div>}
      {err != null && <ErrorBox error={err} />}

      <section className={s.hero}>
        <div className={s.heroText}>
          <span className={s.heroEyebrow}>{me?.dealers?.[0]?.name ?? t('app.brand')}</span>
          <h1>{t('home.newVisit')}</h1>
          <p>{t('home.newVisitHint')}</p>
        </div>
        <div className={s.tiles}>
          <button className={`${s.tile} ${s.tilePrimary}`} onClick={pick}>{tile('car', t('home.knowCar'), t('home.knowCarHint'), true)}</button>
          <button className={s.tile} onClick={explore}>{tile('compass', t('home.explore'), t('home.exploreHint'), false)}</button>
          <Link className={s.tile} to="/scan">{tile('qr', t('home.scan'), t('home.scanHint'), false)}</Link>
        </div>
      </section>

      <div className={s.homeGrid}>
        <section className="card stack" aria-labelledby="inv-h" id="inventory" style={{ scrollMarginTop: 80 }}>
          <div className="card-head">
            <h2 id="inv-h" className="section-title">{t('home.inventory')}
              {vehicles.data && <span className="pill pill-muted">{vehicles.data.vehicles.length}</span>}</h2>
            <span className="spacer" />
            <label className="input-icon" style={{ width: 'min(300px, 100%)' }}>
              <Icon name="search" size={17} />
              <input id="inv-search" className="input" placeholder={t('home.search')} aria-label={t('home.search')}
                value={q} onChange={(e) => setQ(e.target.value)} />
            </label>
          </div>
          {picking && <p className="banner banner-info small">{t('qr.manual')}</p>}
          {vehicles.error ? <ErrorBox error={vehicles.error} onRetry={() => vehicles.refetch()} /> : (
            <ul className={s.invList}>
              {(vehicles.data?.vehicles ?? []).map((v) => (
                <li key={v.vehicle_id} className={s.invRow}>
                  <span className={s.invThumb} aria-hidden><Icon name="car" size={22} strokeWidth={1.6} /></span>
                  <div className={s.invMain}>
                    <div className={s.invTitle}><span className={s.stock}>{v.stock_id}</span><b>{v.year} {v.model} {v.variant}</b></div>
                    <div className={s.invMeta}>
                      <span>{t(`fuel.${v.fuel}`)}</span><span>{t(`gearbox.${v.gearbox}`)}</span><span>{km(v.odometer_km)} km</span>
                      {v.availability !== 'available' && <span className="pill pill-bad">{v.availability}</span>}
                      {v.open_tasks > 0 && <Link className="pill pill-warn" to={`/vehicles/${v.vehicle_id}/research`}>{v.open_tasks} {t('home.tasks')}</Link>}
                    </div>
                  </div>
                  <div className={s.invPrice}>{inr(v.base_price_inr)}</div>
                  <div className={s.invActions}>
                    <Link className="btn btn-sm btn-ghost" to={`/vehicles/${v.vehicle_id}/research`}>{t('research.title')}</Link>
                    <button className="btn btn-sm btn-primary" onClick={() => openCar(v.vehicle_id)}>{t('matches.open')}</button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card stack" aria-labelledby="recent">
          <h2 id="recent" className="section-title">{t('home.today')}</h2>
          {!list.length ? <p className="empty">{t('home.noVisits')}</p> : (
            <>
              <ul className={s.visitList}>
                {shown.map((v) => (
                  <li key={v.visit_id} className={s.visitRow}>
                    <span className={s.visitNo}>#{v.visit_id}</span>
                    <div className={s.visitMain}>
                      <span className="small muted">{new Date(v.created_at).toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' })}</span>
                      <span className="row" style={{ gap: 6 }}>
                        <span className={`pill ${v.status === 'open' ? 'pill-ok' : 'pill-muted'}`}>{v.status === 'open' ? t('home.open') : t('home.closed')}</span>
                        {v.outcome && <span className="small subtle">{t(`dse.outcomes.${v.outcome}`, { defaultValue: v.outcome })}</span>}
                      </span>
                    </div>
                    {v.status === 'open' && (
                      <Link className="btn btn-sm" to={v.current_vehicle_id ? `/visits/${v.visit_id}/cars/${v.current_vehicle_id}` : `/visits/${v.visit_id}/needs`}>{t('home.resume')}</Link>
                    )}
                  </li>
                ))}
              </ul>
              {list.length > RECENT && (
                <button className="btn btn-sm btn-ghost" style={{ alignSelf: 'center' }} onClick={() => setAllVisits(!allVisits)}>
                  {allVisits ? t('home.showLess') : t('home.showAll', { n: list.length })}
                </button>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  )
}
