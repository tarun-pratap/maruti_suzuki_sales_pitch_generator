import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get, patch, post } from '../api/client'
import { dealerOf, useMe } from '../api/hooks'
import type { VehicleRow } from '../api/types'
import { ErrorBox, Loading } from '../components/Shell'

type Summary = { event_counts: Record<string, number>; note: string
  follow_ups: { id: number; kind: string; due_on: string | null; requirements: Record<string, unknown> }[]
  shares: { share_id: number; proposal_id: number; stock_id: string; expires_at: string; revoked: boolean }[] }
type Staff = { staff: { user_id: number; display_name: string; email: string; active: boolean; roles: string[] }[] }

export function ManagerPage() {
  const { t } = useTranslation()
  const { data: me } = useMe()
  const dealer = dealerOf(me, 'dealer_manager')
  const [err, setErr] = useState<unknown>(null)
  const sum = useQuery({ queryKey: ['mgr', dealer], enabled: dealer != null, queryFn: () => get<Summary>(`/manager/summary?dealer_id=${dealer}`) })
  const staff = useQuery({ queryKey: ['staff', dealer], enabled: dealer != null, queryFn: () => get<Staff>(`/manager/staff?dealer_id=${dealer}`) })
  const veh = useQuery({ queryKey: ['vehicles', 'mgr'], queryFn: () => get<{ vehicles: VehicleRow[] }>('/vehicles') })
  if (dealer == null) return <div className="page"><p>{t('app.notFound')}</p></div>
  if (sum.isLoading) return <Loading />
  const act = async (fn: () => Promise<unknown>) => { setErr(null); try { await fn(); await Promise.all([sum.refetch(), veh.refetch()]) } catch (e) { setErr(e) } }
  const clearance = (v: VehicleRow, drive_clearance: string) => act(() => patch(`/vehicles/${v.vehicle_id}`, { expected_revision: v.revision, drive_clearance, note: `drive clearance: ${drive_clearance}` }))
  return (
    <div className="page stack">
      <h1 className="page-title">{t('manager.title')}</h1>
      {err != null && <ErrorBox error={err} />}
      <section className="card stack">
        <h2 className="section-title">{t('manager.events')}</h2>
        <p className="small muted">{t('manager.note')}</p>
        <div className="row">{Object.entries(sum.data?.event_counts ?? {}).map(([k, v]) => <span key={k} className="pill pill-muted">{k}: {v}</span>)}</div>
      </section>
      <section className="card stack">
        <h2 className="section-title">{t('manager.clearance')}</h2>
        <div style={{ overflowX: 'auto' }}><table className="table small"><tbody>{(veh.data?.vehicles ?? []).map((v) => (
          <tr key={v.vehicle_id}><td><b>{v.stock_id}</b></td><td>{v.model} {v.variant}</td>
            <td><span className={`pill ${v.drive_clearance === 'cleared' ? 'pill-ok' : 'pill-warn'}`}>{v.drive_clearance}</span></td>
            <td className="row" style={{ gap: 4 }}>
              <button className="btn btn-sm" disabled={v.drive_clearance === 'cleared'} onClick={() => clearance(v, 'cleared')}>{t('manager.clear')}</button>
              <button className="btn btn-sm" disabled={v.drive_clearance === 'blocked'} onClick={() => clearance(v, 'blocked')}>{t('manager.block')}</button>
              <button className="btn btn-sm btn-ghost" onClick={() => act(() => post(`/vehicles/${v.vehicle_id}/qr/revoke`))}>{t('manager.revokeQr')}</button>
            </td></tr>))}</tbody></table></div>
      </section>
      <section className="card stack">
        <h2 className="section-title">{t('manager.followUps')}</h2>
        <ul className="small" style={{ paddingLeft: 18 }}>{(sum.data?.follow_ups ?? []).map((f) => (
          <li key={f.id}>#{f.id} {f.kind} · {f.due_on} · <code>{JSON.stringify(f.requirements)}</code></li>))}</ul>
      </section>
      <section className="card stack">
        <h2 className="section-title">{t('manager.shares')}</h2>
        <table className="table small"><tbody>{(sum.data?.shares ?? []).map((s) => (
          <tr key={s.share_id}><td>#{s.share_id}</td><td>{s.stock_id}</td><td>{new Date(s.expires_at).toLocaleDateString()}</td>
            <td>{s.revoked ? <span className="pill pill-muted">{t('actions.revoked')}</span>
              : <button className="btn btn-sm btn-danger" onClick={() => act(() => post(`/shares/${s.share_id}/revoke`))}>{t('actions.revoke')}</button>}</td></tr>))}</tbody></table>
      </section>
      <section className="card stack">
        <h2 className="section-title">{t('manager.staff')}</h2>
        <table className="table small"><tbody>{(staff.data?.staff ?? []).map((u) => (
          <tr key={u.user_id}><td>{u.display_name}</td><td>{u.email}</td><td>{u.roles.map((r) => t(`role.${r}`, { defaultValue: r })).join(', ')}</td></tr>))}</tbody></table>
      </section>
    </div>
  )
}
