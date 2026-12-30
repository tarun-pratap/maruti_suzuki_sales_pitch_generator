import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '../api/client'
import { ErrorBox } from '../components/Shell'

type Dealers = { dealers: { dealer_id: number; code: string; name: string }[] }
type Policies = { policy_version: string; provisional: boolean; passages: { id: string; version: number; topic: string; lang: string; status: string; effective_from: string; effective_to: string | null; title: string; dealer_scoped: boolean }[] }
const ROLES = ['dse', 'inventory_reviewer', 'dealer_manager', 'platform_admin'] as const

export function AdminPage() {
  const { t } = useTranslation()
  const dealers = useQuery({ queryKey: ['dealers'], queryFn: () => get<Dealers>('/admin/dealers') })
  const pol = useQuery({ queryKey: ['policies'], queryFn: () => get<Policies>('/policies') })
  const [f, setF] = useState({ email: '', display_name: '', password: '', dealer_id: '', role: 'dse' as (typeof ROLES)[number] })
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setErr(null); setMsg(null)
    try {
      await post('/admin/users', { ...f, dealer_id: f.role === 'platform_admin' || !f.dealer_id ? null : Number(f.dealer_id) })
      setMsg(t('admin.created')); setF({ ...f, email: '', display_name: '', password: '' })
    } catch (ex) { setErr(ex) }
  }
  return (
    <div className="page stack">
      <h1 className="page-title">{t('admin.title')}</h1>
      <section className="card stack">
        <h2 className="section-title">{t('admin.dealers')}</h2>
        {dealers.error != null && <ErrorBox error={dealers.error} />}
        <ul style={{ paddingLeft: 18 }}>{(dealers.data?.dealers ?? []).map((d) => <li key={d.dealer_id}>{d.code} — {d.name}</li>)}</ul>
      </section>
      <form className="card stack" onSubmit={submit}>
        <h2 className="section-title">{t('admin.addUser')}</h2>
        <div className="row" style={{ alignItems: 'flex-end' }}>
          <label className="field">{t('login.email')}<input className="input" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></label>
          <label className="field">Name<input className="input" required value={f.display_name} onChange={(e) => setF({ ...f, display_name: e.target.value })} /></label>
          <label className="field">{t('login.password')}<input className="input" type="password" minLength={10} required autoComplete="new-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></label>
          <label className="field">{t('admin.role')}<select className="input" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value as typeof f.role })}>
            {ROLES.map((r) => <option key={r} value={r}>{t(`role.${r}`)}</option>)}</select></label>
          {f.role !== 'platform_admin' && <label className="field">{t('admin.dealers')}<select className="input" required value={f.dealer_id} onChange={(e) => setF({ ...f, dealer_id: e.target.value })}>
            <option value="">—</option>{(dealers.data?.dealers ?? []).map((d) => <option key={d.dealer_id} value={d.dealer_id}>{d.code}</option>)}</select></label>}
        </div>
        {err != null && <ErrorBox error={err} />}
        {msg && <p role="status">{msg}</p>}
        <div><button className="btn btn-primary">{t('admin.addUser')}</button></div>
      </form>
      <section className="card stack">
        <h2 className="section-title">{t('admin.policies')} {pol.data && <span className="pill pill-warn">{pol.data.policy_version}{pol.data.provisional ? ' · provisional' : ''}</span>}</h2>
        <div style={{ overflowX: 'auto' }}><table className="table small"><tbody>{(pol.data?.passages ?? []).map((p) => (
          <tr key={`${p.id}-${p.version}`}><td>{p.id}</td><td>v{p.version}</td><td>{p.topic}</td><td>{p.lang}</td><td>{p.status}</td><td>{p.effective_from} → {p.effective_to ?? '…'}</td><td>{p.title}</td></tr>))}</tbody></table></div>
      </section>
    </div>
  )
}
