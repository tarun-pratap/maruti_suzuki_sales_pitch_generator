import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '../api/client'
import { newVisit, useVehicles } from '../api/visits'
import { useMe } from '../api/hooks'
import { ErrorBox } from '../components/Shell'
import { inr, km } from '../lib/format'
import type { Locale } from '../i18n'

type VisitRow = { visit_id: number; status: string; outcome: string | null; created_at: string; current_vehicle_id: number | null }

export function HomePage() {
  const { t, i18n } = useTranslation()
  const { data: me } = useMe()
  const nav = useNavigate()
  const cleared = (useLocation().state as { cleared?: boolean } | null)?.cleared
  const [q, setQ] = useState('')
  const [picking, setPicking] = useState(false)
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

  return (
    <div className="page stack">
      {cleared && <div className="banner banner-info" role="status">{t('dse.cleared')}</div>}
      {me && !me.ai_configured && <div className="banner banner-warn" role="status">{t('home.aiOff')}</div>}
      {err != null && <ErrorBox error={err} />}
      <section className="card stack">
        <h1 style={{ fontSize: 24 }}>{t('home.newVisit')}</h1>
        <p className="muted">{t('home.newVisitHint')}</p>
        <div className="row">
          <button className="btn btn-primary" onClick={() => setPicking(true)}>{t('home.knowCar')}</button>
          <button className="btn btn-primary" onClick={explore}>{t('home.explore')}</button>
          <Link className="btn" to="/scan">{t('home.scan')}</Link>
        </div>
      </section>

      <section className="card stack" aria-labelledby="inv">
        <div className="row">
          <h2 id="inv" style={{ fontSize: 18 }}>{t('home.inventory')}</h2>
          <span className="spacer" />
          <input className="input" style={{ maxWidth: 280 }} placeholder={t('home.search')} aria-label={t('home.search')}
            value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        {picking && <p className="banner banner-info">{t('qr.manual')}</p>}
        {vehicles.error ? <ErrorBox error={vehicles.error} onRetry={() => vehicles.refetch()} /> : (
          <div style={{ overflowX: 'auto' }}>
            <table className="table">
              <tbody>
                {(vehicles.data?.vehicles ?? []).map((v) => (
                  <tr key={v.vehicle_id}>
                    <td><b>{v.stock_id}</b></td>
                    <td>{v.year} {v.model} {v.variant}</td>
                    <td>{t(`fuel.${v.fuel}`)} · {t(`gearbox.${v.gearbox}`)}</td>
                    <td className="num">{km(v.odometer_km)} km</td>
                    <td className="num">{inr(v.base_price_inr)}</td>
                    <td>
                      {v.availability !== 'available' && <span className="pill pill-bad">{v.availability}</span>}{' '}
                      {v.open_tasks > 0 && <Link className="pill pill-warn" to={`/vehicles/${v.vehicle_id}/research`}>{v.open_tasks} {t('home.tasks')}</Link>}
                    </td>
                    <td className="row" style={{ gap: 4, flexWrap: 'nowrap' }}>
                      <Link className="btn btn-sm btn-ghost" to={`/vehicles/${v.vehicle_id}/research`}>{t('research.title')}</Link>
                      <button className="btn btn-sm" onClick={() => openCar(v.vehicle_id)}>{t('matches.open')}</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card stack" aria-labelledby="recent">
        <h2 id="recent" style={{ fontSize: 18 }}>{t('home.today')}</h2>
        {!visits.data?.visits.length ? <p className="muted">{t('home.noVisits')}</p> : (
          <ul className="stack" style={{ listStyle: 'none', padding: 0 }}>
            {visits.data.visits.map((v) => (
              <li key={v.visit_id} className="row">
                <span>#{v.visit_id}</span>
                <span className="small muted">{new Date(v.created_at).toLocaleString(locale)}</span>
                <span className={`pill ${v.status === 'open' ? 'pill-ok' : 'pill-muted'}`}>{v.status === 'open' ? t('home.open') : t('home.closed')}</span>
                {v.outcome && <span className="small">{t(`dse.outcomes.${v.outcome}`, { defaultValue: v.outcome })}</span>}
                <span className="spacer" />
                {v.status === 'open' && (
                  <Link className="btn btn-sm" to={v.current_vehicle_id ? `/visits/${v.visit_id}/cars/${v.current_vehicle_id}` : `/visits/${v.visit_id}/needs`}>{t('home.resume')}</Link>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
