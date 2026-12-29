import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '../api/client'
import { ErrorBox, Loading } from '../components/Shell'

type Task = { id: number; vehicle_id: number; stock_id: string; kind: string; item_id: string | null; fact_key: string | null; message: string; proposed_patch: { path: string; value: unknown } | null; created_at: string; revision: number }

function TaskCard({ task, onDone }: { task: Task; onDone: () => void }) {
  const { t } = useTranslation()
  const [path, setPath] = useState(task.proposed_patch?.path ?? '')
  const [value, setValue] = useState(task.proposed_patch ? JSON.stringify(task.proposed_patch.value) : '')
  const [note, setNote] = useState('')
  const [err, setErr] = useState<unknown>(null)
  const resolve = async (action: 'apply_correction' | 'release' | 'dismiss') => {
    setErr(null)
    let patch: unknown = null
    if (action === 'apply_correction') {
      let v: unknown = value
      try { v = JSON.parse(value) } catch { /* plain string */ }
      patch = { path, value: v }
    }
    try { await post(`/review-tasks/${task.id}/resolve`, { action, patch, note: note || null }); onDone() } catch (e) { setErr(e) }
  }
  return (
    <article className="card stack">
      <div className="row">
        <b>#{task.id}</b><span className="pill pill-info">{task.kind}</span>
        <Link to={`/vehicles/${task.vehicle_id}/research`}>{task.stock_id}</Link>
        {task.item_id && <span className="pill pill-muted">{task.item_id}</span>}
        {task.fact_key && <span className="pill pill-warn">{task.fact_key}</span>}
        <span className="spacer" /><span className="small muted">rev {task.revision} · {new Date(task.created_at).toLocaleString()}</span>
      </div>
      <p>{task.message}</p>
      <div className="row" style={{ alignItems: 'flex-end' }}>
        <label className="field">{t('review.patch')} (path)
          <input className="input" placeholder="work_items[JOB-421].status" value={path} onChange={(e) => setPath(e.target.value)} /></label>
        <label className="field">value<input className="input" placeholder='"completed"' value={value} onChange={(e) => setValue(e.target.value)} /></label>
        <label className="field">{t('review.note')}<input className="input" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} /></label>
      </div>
      {err != null && <ErrorBox error={err} />}
      <div className="row">
        <button className="btn btn-primary" disabled={!path} onClick={() => resolve('apply_correction')}>{t('review.apply')}</button>
        {task.fact_key && <button className="btn" onClick={() => resolve('release')}>{t('review.release')}</button>}
        <button className="btn btn-ghost" onClick={() => resolve('dismiss')}>{t('review.dismiss')}</button>
      </div>
    </article>
  )
}

export function ReviewPage() {
  const { t } = useTranslation()
  const q = useQuery({ queryKey: ['tasks'], queryFn: () => get<{ tasks: Task[] }>('/review-tasks') })
  const [msg, setMsg] = useState(false)
  if (q.isLoading) return <Loading />
  if (!q.data) return <div className="page"><ErrorBox error={q.error} /></div>
  return (
    <div className="page stack">
      <h1 style={{ fontSize: 24 }}>{t('review.title')}</h1>
      {msg && <p role="status" className="banner banner-info">{t('review.done')}</p>}
      {!q.data.tasks.length ? <p className="muted">{t('review.empty')}</p>
        : q.data.tasks.map((task) => <TaskCard key={task.id} task={task} onDone={() => { setMsg(true); void q.refetch() }} />)}
    </div>
  )
}
