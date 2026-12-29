import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, post } from '../api/client'
import { ErrorBox } from '../components/Shell'

type Preview = { import_id: number; format: string; can_commit: boolean
  items: { stock_id: string; status: string; warnings: string[]; diff: Diff }[]
  errors: { sheet?: string; row?: number; field?: string; cause: string }[] }
type Diff = { changed_sections: string[]; affected_items: string[]; price_changed: boolean; availability_changed: boolean }
type Commit = { results: { stock_id: string; status: string; revision: number; warnings: string[]; diff: Diff }[] }

function DiffText({ d }: { d: Diff }) {
  const { t } = useTranslation()
  return (
    <span className="small">
      {d.changed_sections.length > 0 && <>{t('imports.changedSections')}: {d.changed_sections.join(', ')}. </>}
      {d.affected_items.length > 0 && <>{t('imports.affected')}: {d.affected_items.join(', ')}. </>}
      {d.price_changed && <span className="pill pill-warn">{t('imports.priceChanged')}</span>}
    </span>
  )
}

export function ImportsPage() {
  const { t } = useTranslation()
  const [file, setFile] = useState<File | null>(null)
  const [pv, setPv] = useState<Preview | null>(null)
  const [done, setDone] = useState<Commit | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const preview = async () => {
    if (!file) return
    setBusy(true); setErr(null); setDone(null); setPv(null)
    const form = new FormData()
    form.append('file', file)
    try { setPv(await api<Preview>('/imports/preview', { form })) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  const commit = async () => {
    if (!pv) return
    setBusy(true); setErr(null)
    try { setDone(await post<Commit>(`/imports/${pv.import_id}/commit`)); setPv(null) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  return (
    <div className="page stack">
      <h1 style={{ fontSize: 24 }}>{t('imports.title')}</h1>
      <p className="muted">{t('imports.help')}</p>
      <div className="card row">
        <label className="field">{t('imports.file')}
          <input type="file" accept=".xlsx,.json" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        <button className="btn btn-primary" disabled={!file || busy} onClick={preview}>{t('imports.preview')}</button>
      </div>
      <p className="small muted">{t('imports.sample')}</p>
      {err != null && <ErrorBox error={err} />}
      {pv && (
        <section className="card stack">
          {pv.errors.length > 0 && (
            <>
              <h2 style={{ fontSize: 18 }}>{t('imports.errors')}</h2>
              <div style={{ overflowX: 'auto' }}><table className="table small">
                <thead><tr><th>{t('imports.sheet')}</th><th>{t('imports.row')}</th><th>{t('imports.field')}</th><th>{t('imports.cause')}</th></tr></thead>
                <tbody>{pv.errors.map((e, i) => <tr key={i}><td>{e.sheet ?? '—'}</td><td>{e.row ?? '—'}</td><td>{e.field ?? '—'}</td><td>{e.cause}</td></tr>)}</tbody>
              </table></div>
            </>
          )}
          <table className="table small"><tbody>{pv.items.map((it) => (
            <tr key={it.stock_id}><td><b>{it.stock_id}</b></td>
              <td><span className={`pill ${it.status === 'unchanged' ? 'pill-muted' : 'pill-info'}`}>{t(`imports.status.${it.status}`, { defaultValue: it.status })}</span></td>
              <td>{it.warnings.length > 0 && <span className="pill pill-warn">{t('imports.warnings')}: {it.warnings.join('; ')}</span>}</td>
              <td className="muted">{it.status !== 'unchanged' && <DiffText d={it.diff} />}</td></tr>))}</tbody></table>
          <div><button className="btn btn-primary" disabled={!pv.can_commit || busy} onClick={commit}>{t('imports.commit')}</button></div>
        </section>
      )}
      {done && (
        <section className="card stack" role="status">
          <b>{t('imports.committed')}</b>
          <table className="table small"><tbody>{done.results.map((r) => (
            <tr key={r.stock_id}><td>{r.stock_id}</td><td>{t(`imports.status.${r.status}`, { defaultValue: r.status })}</td><td>rev {r.revision}</td>
              <td>{r.status !== 'unchanged' && <DiffText d={r.diff} />}</td></tr>))}</tbody></table>
        </section>
      )}
    </div>
  )
}
