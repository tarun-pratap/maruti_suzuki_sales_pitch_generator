import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { ApiError, get, post } from '../api/client'
import type { Needs, Presentation } from '../api/types'
import { setUiLocale, type Locale } from '../i18n'
import { PresentationView } from '../components/presentation/Presentation'
import { Sheet } from '../components/Sheet'
import { Loading } from '../components/Shell'
import { groupIndian } from '../lib/format'

const PRIORITIES = ['family_space', 'low_upfront_spend', 'parking_ease', 'connectivity', 'comfort', 'safety_equipment', 'documented_history'] as const
const USES = ['daily_commute', 'weekend_family_luggage', 'city_parking', 'highway_trips', 'first_car'] as const
const CONCERNS = ['upfront_expense', 'maintenance', 'condition_history', 'document_clarity'] as const

/** Anonymous QR page: public projection only, optional bounded personalization in an isolated session. */
export function PublicCarPage() {
  const { token } = useParams()
  const { t, i18n } = useTranslation()
  const [locale, setLocale] = useState<Locale>(i18n.language as Locale)
  const [open, setOpen] = useState(false)
  const [needs, setNeeds] = useState<Needs>({ uses: [], concerns: [] })
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const q = useQuery({ queryKey: ['public-car', token, locale], queryFn: () => get<Presentation>(`/public/cars/${token}?locale=${locale}`), retry: false })
  const changeLocale = (l: Locale) => { setLocale(l); setUiLocale(l) }

  if (q.isLoading) return <Loading />
  if (q.error || !q.data) {
    return <div className="page"><p className="banner banner-bad">{q.error instanceof ApiError && q.error.status === 404 ? t('public.notFound') : t('app.error')}</p></div>
  }
  const data = q.data
  if (data.available === false) return <div className="page"><b>{t('app.brand')}</b><p className="banner banner-warn" style={{ marginTop: 12 }}>{t('public.unavailable')} ({data.stock_ref})</p></div>

  const toggle = (k: 'uses' | 'concerns', v: string) => {
    const cur = (needs[k] ?? []) as string[]
    setNeeds({ ...needs, [k]: cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v] })
  }
  const personalise = async () => {
    setBusy(true); setMsg(null)
    try {
      const { run_id } = await post<{ run_id: number }>(`/public/cars/${token}/personalize`, { needs: { ...needs, language: locale }, locale })
      const r = await get<{ status: string }>(`/public/cars/${token}/runs/${run_id}`)
      if (r.status !== 'saved') setMsg(t('public.aiOff'))
      setOpen(false)
      await q.refetch()
    } catch (e) {
      setMsg(e instanceof ApiError && e.status === 429 ? t('public.rateLimited') : t('public.aiOff'))
      setOpen(false)
    } finally { setBusy(false) }
  }

  const pers = data.personalization
  const pitchArea = pers?.enabled ? <button className="btn btn-sm btn-primary" onClick={() => setOpen(true)}>{t('public.personalise')}</button> : null
  const banner = (
    <>
      {msg && <div className="banner banner-warn" role="status">{msg}</div>}
      {pers && !pers.enabled && <div className="banner banner-info small">{t('public.aiOff')}</div>}
      {busy && <div className="banner banner-info row" role="status"><span className="spinner" aria-hidden />{t('pitch.generating')}</div>}
    </>
  )
  return (
    <>
      <PresentationView data={data} locale={locale} onLocale={changeLocale} mode="public" pitchArea={pitchArea} banner={banner} />
      {open && (
        <Sheet title={t('public.personalise')} onClose={() => setOpen(false)}
          foot={<button className="btn btn-primary" disabled={busy} onClick={personalise}>{t('public.getSuggestions')}</button>}>
          <div className="stack">
            <p className="small muted">{t('public.personaliseHelp')}</p>
            <fieldset className="field" style={{ border: 0, padding: 0 }}><legend>{t('capture.priority')}</legend>
              <div className="chips">{PRIORITIES.map((p) => <button key={p} className="chip" aria-pressed={needs.priority === p} onClick={() => setNeeds({ ...needs, priority: needs.priority === p ? null : p })}>{t(`priority.${p}`)}</button>)}</div></fieldset>
            <fieldset className="field" style={{ border: 0, padding: 0 }}><legend>{t('capture.uses')}</legend>
              <div className="chips">{USES.map((u) => <button key={u} className="chip" aria-pressed={needs.uses?.includes(u)} onClick={() => toggle('uses', u)}>{t(`use.${u}`)}</button>)}</div></fieldset>
            <fieldset className="field" style={{ border: 0, padding: 0 }}><legend>{t('capture.concern')}</legend>
              <div className="chips">{CONCERNS.map((c) => <button key={c} className="chip" aria-pressed={needs.concerns?.includes(c)} onClick={() => toggle('concerns', c)}>{t(`concern.${c}`)}</button>)}</div></fieldset>
            <label className="field">{t('capture.budget')} ({t('capture.basisBefore')})
              <input className="input num" inputMode="numeric" value={needs.budget_inr != null ? groupIndian(needs.budget_inr) : ''}
                onChange={(e) => { const d = e.target.value.replace(/\D/g, ''); setNeeds({ ...needs, budget_inr: d ? Number(d) : null, budget_basis: d ? 'before_insurance' : null }) }} />
            </label>
          </div>
        </Sheet>
      )}
    </>
  )
}
