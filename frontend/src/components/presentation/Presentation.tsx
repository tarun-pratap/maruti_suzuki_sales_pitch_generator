import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import { I18nextProvider, useTranslation } from 'react-i18next'
import type { Locale } from '../../i18n'
import type { Hook, Media, Notice, Presentation as P, Proof, Reason } from '../../api/types'
import { inr, km } from '../../lib/format'
import { Carousel } from './Carousel'
import { ListenButton } from './ListenButton'
import s from './Presentation.module.css'

export type Mode = 'staff' | 'present' | 'public' | 'proposal'

type Props = {
  data: P
  locale: Locale
  onLocale: (l: Locale) => void
  mode: Mode
  topActions?: ReactNode
  pitchArea?: ReactNode
  actions?: ReactNode
  announce?: string
  banner?: ReactNode
}

export function useReasonText() {
  const { t } = useTranslation()
  return (r: Reason) => {
    const p = r.params as Record<string, unknown>
    const fmt: Record<string, string> = {}
    for (const [k, v] of Object.entries(p)) fmt[k] = typeof v === 'number' ? inr(v) : Array.isArray(v) ? v.join(', ') : String(v ?? '')
    return t(`matches.reason.${r.code}`, { ...fmt, defaultValue: r.code })
  }
}

/** Customer-facing labels follow the customer's language (locale prop), not the DSE's UI language. */
export function PresentationView(props: Props) {
  const { i18n } = useTranslation()
  const scoped = useMemo(() => {
    const c = i18n.cloneInstance({ lng: props.locale })
    return c
  }, [i18n, props.locale])
  return <I18nextProvider i18n={scoped}><PresentationInner {...props} /></I18nextProvider>
}

function PresentationInner({ data, locale, onLocale, mode, topActions, pitchArea, actions, announce, banner }: Props) {
  const { t } = useTranslation()
  const [gallery, setGallery] = useState(false)
  const reason = useReasonText()
  const idn = data.identity
  const fit = data.fit
  const mismatch = fit && (fit.status === 'mismatch' || fit.status === 'unavailable')
  const hooks = data.pitch?.hooks ?? []
  const lt = (en: string, hi: string) => (locale.startsWith('hi') ? hi : en)

  return (
    <div lang={locale.startsWith('hi') ? 'hi' : 'en'}>
      <TopBar locale={locale} onLocale={onLocale} fixedLocale={mode === 'proposal'} data={data} onGallery={() => setGallery(true)} extra={topActions} />
      <main className={s.wrap}>
        {banner}
        <section className={s.identity} aria-label={`${idn.year ?? ''} ${idn.model} ${idn.variant}`}>
          {idn.hero ? (
            <button className={s.photoBtn} onClick={() => setGallery(true)} aria-label={t('present.gallery')}>
              <img src={idn.hero.url} alt={idn.hero.caption ?? ''} />
              {idn.hero.illustration && <span className={s.photoTag}>{t('present.illustration')}</span>}
            </button>
          ) : <div />}
          <div>
            <h1 className={s.title}>{idn.year} {idn.model} {idn.variant}</h1>
            <div className={s.meta}>
              <span>{t(`fuel.${idn.fuel}`)}{idn.cng_origin === 'factory' ? ` (${lt('factory', 'फ़ैक्टरी')})` : ''}</span>
              <span>{t(`gearbox.${idn.gearbox}`)}</span>
              <span>{km(idn.odometer_km)} {t('present.km')}</span>
              {idn.owner_count != null && <span>{t('present.owners', { count: idn.owner_count })}</span>}
              <span>{idn.stock_id}</span>
            </div>
          </div>
          <div className={s.priceBox}>
            <div className={s.price}>{inr(data.price.total_before_insurance_inr)}</div>
            <div className={s.basis}>{t('present.beforeInsurance')}</div>
            <div className={s.priceLines}>
              {data.price.lines.map((l) => (
                <div key={l.kind}>
                  {lt(l.label_en, l.label_hi)} {l.amount_inr != null ? inr(l.amount_inr) : t('present.pending')}
                </div>
              ))}
              <div>{data.price.is_current ? t('present.quoteValid', { date: data.price.valid_until ?? data.price.quote_date })
                : <b className="pill pill-bad">{t('present.quoteExpired')}</b>}</div>
            </div>
            {fit?.affordability.remaining_inr != null && fit.affordability.status !== 'over' && (
              <div className={s.left}>{t('present.left', { amount: inr(fit.affordability.remaining_inr) })}</div>
            )}
          </div>
        </section>

        {mismatch && (
          <div className="banner banner-bad" role="status">
            <b>{t('present.mismatch')}</b> {fit!.hard_mismatches.map(reason).join('; ')}
            <div className="small">{t('present.mismatchNote')}</div>
          </div>
        )}
        {fit?.status === 'needs_confirmation' && (
          <div className="banner banner-info" role="status">{fit.unknown_hard.map(reason).join('; ')}</div>
        )}

        <Notices notices={data.notices} />

        <section className={s.section} aria-labelledby="why">
          <div className={s.sectionHead}>
            <h2 id="why">{data.pitch && !mismatch ? (data.fit ? t('present.whyFits') : t('present.whyCar')) : t('present.records')}</h2>
            <span className="spacer" />
            {pitchArea}
          </div>
          <div aria-live="polite" className="visually-hidden">{announce}</div>
          {data.pitch && !mismatch && hooks.length > 0 ? (
            <Carousel resetKey={`${data.versions.pitch_revision}-${locale}-${data.versions.pref_revision}`}
              label={t('present.whyFits')} items={hooks.map((h, i) => <HookCard key={h.fact_key} hook={h} n={i + 1} gallery={data.gallery} />)} />
          ) : data.records.length ? (
            <>
              <p className="muted small" style={{ marginBottom: 8 }}>{t('present.recordsNote')}</p>
              <Carousel resetKey={`records-${locale}`} label={t('present.records')}
                items={data.records.map((r, i) => <RecordCard key={r.fact_key} proof={r} n={i + 1} gallery={data.gallery} />)} />
            </>
          ) : <p className="muted">{t('present.noRecords')}</p>}
        </section>

        {data.pitch && !mismatch && data.pitch.story.length > 0 && (
          <section className={s.section} aria-labelledby="drive">
            <div className={s.sectionHead}><h2 id="drive">{t('present.yourDrive')}</h2></div>
            <div className={s.story}>
              {data.pitch.story.map((seg, i) => (
                <p key={i} className={seg.kind === 'invite' ? s.invite : undefined}>{seg.text}</p>
              ))}
            </div>
            {data.pitch.objection_response && mode === 'staff' && (
              <div className={`${s.story} ${s.objection}`} style={{ marginTop: 12 }}>
                {data.pitch.objection_response.map((seg, i) => <p key={i}>{seg.text}</p>)}
              </div>
            )}
          </section>
        )}

        <Condition data={data} />
        <Details data={data} locale={locale} />
      </main>
      {actions && <div className={s.actions}>{actions}</div>}
      {gallery && <Gallery media={data.gallery} onClose={() => setGallery(false)} />}
    </div>
  )
}

function TopBar({ locale, onLocale, fixedLocale, data, onGallery, extra }: { locale: Locale; onLocale: (l: Locale) => void; fixedLocale: boolean; data: P; onGallery: () => void; extra?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <header className={s.topbar}>
      <div className="row" style={{ maxWidth: 1180, margin: '0 auto', padding: '8px 16px', gap: 8 }}>
        <b style={{ color: 'var(--accent)' }}>{t('app.brand')}</b>
        <span className="pill pill-muted">{t('app.fictional')}</span>
        <span className="spacer" />
        {!fixedLocale && <div role="group" aria-label={t('app.language')} className="row" style={{ gap: 4 }}>
          <button className="btn btn-sm" aria-pressed={locale === 'en-IN'} onClick={() => onLocale('en-IN')}
            style={locale === 'en-IN' ? { background: 'var(--accent-2)' } : undefined}>EN</button>
          <button className="btn btn-sm" aria-pressed={locale === 'hi-IN'} onClick={() => onLocale('hi-IN')} lang="hi"
            style={locale === 'hi-IN' ? { background: 'var(--accent-2)' } : undefined}>हिन्दी</button>
        </div>}
        <ListenButton locale={locale} text={data.pitch?.speech?.opening ?? null}
          stopKey={`${data.vehicle_id}-${data.versions.pitch_revision}-${locale}-${data.versions.pref_revision}`} />
        <button className="btn btn-sm" onClick={onGallery} disabled={!data.gallery.length}>{t('present.gallery')}</button>
        {extra}
      </div>
    </header>
  )
}

function Notices({ notices }: { notices: Notice[] }) {
  const { t } = useTranslation()
  if (!notices.length) return null
  return (
    <section className={s.notices} aria-labelledby="attn">
      <h2 id="attn">{t('present.attention')}</h2>
      <ul className={s.noticeList}>
        {notices.map((n) => (
          <li key={n.key}>
            <span className={n.severity === 'material' ? s.material : undefined}>{n.title}</span>
            {n.detail && <span className={s.noticeDetail}>— {n.detail}</span>}
          </li>
        ))}
      </ul>
    </section>
  )
}

function ProofBlock({ proof, gallery }: { proof: Proof; gallery: Media[] }) {
  const photos = gallery.filter((g) => proof.photo_ids.includes(g.id))
  return (
    <div className={s.proof}>
      <span>{proof.statement}</span>
      {proof.evidence_ids.length > 0 && <div className={s.evidence}>{proof.evidence_ids.map((e) => <code key={e}>{e}</code>)}</div>}
      {photos.length > 0 && <div className={s.thumbs}>{photos.map((p) => <img key={p.id} src={p.url} alt={p.caption ?? ''} />)}</div>}
    </div>
  )
}

function HookCard({ hook, n, gallery }: { hook: Hook; n: number; gallery: Media[] }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const id = useId()
  return (
    <article className={s.hook} aria-roledescription="card">
      <span className={s.hookNo}>{String(n).padStart(2, '0')}</span>
      <h3 className={s.hookTitle}>{hook.title}</h3>
      <p className={s.hookBenefit}>{hook.benefit}</p>
      {hook.pending.map((p) => <div key={p.key} className={s.pendingMark}>⚠ {t('present.pendingCheck')}: {p.title}</div>)}
      <div className={s.atCar}><b>{t('present.tryAtCar')}:</b> {hook.show_at_car}</div>
      {hook.proof && (
        <>
          <button className={`btn btn-sm ${s.proofBtn}`} aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
            {open ? t('present.hideProof') : t('present.proof')}
          </button>
          <div id={id} hidden={!open}>{open && <ProofBlock proof={hook.proof} gallery={gallery} />}</div>
        </>
      )}
    </article>
  )
}

function RecordCard({ proof, n, gallery }: { proof: Proof; n: number; gallery: Media[] }) {
  const { t } = useTranslation()
  return (
    <article className={s.hook} aria-roledescription="card">
      <span className={s.hookNo}>{String(n).padStart(2, '0')}</span>
      <h3 className={s.hookTitle}>{proof.title}</h3>
      <ProofBlock proof={proof} gallery={gallery} />
      {proof.check && <div className={s.atCar}><b>{t('present.tryAtCar')}:</b> {proof.check}</div>}
    </article>
  )
}

function Condition({ data }: { data: P }) {
  const { t } = useTranslation()
  const c = data.condition
  const col = (title: string, pill: string, items: ReactNode[]) => (
    <div className={s.condCol}>
      <h3><span className={`pill ${pill}`}>{title}</span></h3>
      {items.length ? <ul>{items}</ul> : <p className={s.condEmpty}>—</p>}
    </div>
  )
  return (
    <section className={s.section} aria-labelledby="cond">
      <div className={s.sectionHead}><h2 id="cond">{t('present.conditionCosts')}</h2></div>
      <div className={s.condGrid}>
        {col(t('present.completed'), 'pill-ok', c.completed.map((w) => (
          <li key={w.id}>{w.description}{w.date ? ` · ${w.date}` : ''}{w.included_in_quote ? <> · <b>{t('present.included')}</b></> : null}</li>)))}
        {col(t('present.beforeDelivery'), 'pill-info', c.before_delivery.map((d) => <li key={d.key}>{d.title}</li>))}
        {col(t('present.soldAsSeen'), 'pill-muted', c.findings.map((d) => <li key={d.key}>{d.title}</li>))}
        {col(t('present.youMayPay'), 'pill-warn', c.buyer_may_pay.map((d) => (
          <li key={d.key}>{d.title}{d.detail ? <div className="small muted">{d.detail}</div> : null}</li>)))}
      </div>
    </section>
  )
}

function Details({ data, locale }: { data: P; locale: Locale }) {
  const { t } = useTranslation()
  const d = data.details
  const st = (k: string) => t(`present.status.${k}`, { defaultValue: k })
  const lt = (en: string, hi: string) => (locale.startsWith('hi') ? hi : en)
  const sec = (title: string, body: ReactNode) => (
    <details><summary>{title}</summary><div className={s.detailBody}>{body}</div></details>
  )
  return (
    <section className={s.section} aria-labelledby="details">
      <div className={s.sectionHead}><h2 id="details">{t('present.details')}</h2></div>
      <div className={s.details}>
        {sec(t('present.inspection'), d.inspection.length ? (
          <ul>{d.inspection.map((i) => (
            <li key={i.id}>{i.date} · {t(`present.result.${i.result}`, { defaultValue: i.result })}
              {i.checkpoints ? ` · ${t('present.checkpoints', { n: i.checkpoints })}` : ''}
              {i.rating ? ` · ${t('present.rating')}: ${i.rating.value}/${i.rating.scale} (${i.rating.scope})` : ''}</li>))}</ul>
        ) : <p className="muted">{t('present.noEntries')}</p>)}
        {sec(t('present.underbody'), (
          <div className="stack">
            {d.underbody.findings.length ? <ul>{d.underbody.findings.map((f) => (
              <li key={f.id}>{f.date} · {f.text} <span className="pill pill-muted">{t(`present.result.${f.result}`, { defaultValue: f.result })}</span></li>))}</ul>
              : <p className="muted">{t('present.noEntries')}</p>}
            {d.underbody.photos.length > 0 && <div className={s.galleryGrid}>{d.underbody.photos.map((m) => (
              <figure key={m.id}><img src={m.url} alt={m.caption ?? ''} /><figcaption>{m.caption}</figcaption></figure>))}</div>}
          </div>))}
        {sec(t('present.work'), data.condition.completed.length || data.condition.before_delivery.length ? (
          <ul>
            {data.condition.completed.map((w) => <li key={w.id}>{w.id} · {w.description} · {w.date} <span className="pill pill-ok">{st('completed')}</span></li>)}
            {data.condition.before_delivery.map((n) => <li key={n.key}>{n.title} <span className="pill pill-info">{st(n.work_status ?? 'approved')}</span></li>)}
          </ul>) : <p className="muted">{t('present.noEntries')}</p>)}
        {sec(t('present.service'), (
          <div>
            <p className="small muted">{d.service.coverage === 'complete' ? t('present.completeHistory') : t('present.partialHistory')}</p>
            {d.service.entries.length ? <ul>{d.service.entries.map((e) => <li key={e.id}>{e.date} · {km(e.odometer_km)} {t('present.km')} · {e.workshop}</li>)}</ul>
              : <p className="muted">{t('present.noEntries')}</p>}
          </div>))}
        {sec(t('present.ownership'), (
          <ul>
            {d.ownership.owner_count != null && <li>{t('present.owners', { count: d.ownership.owner_count })}{d.ownership.owner_count_confirmed ? ` · ${t('present.ownerConfirmed')}` : ''}</li>}
            {d.ownership.previous_usage && <li>{t('present.usage', { usage: d.ownership.previous_usage })}</li>}
            <li>{d.ownership.reason_for_sale ?? t('present.reasonUnavailable')}</li>
          </ul>))}
        {sec(t('present.documents'), (
          <table className="simple"><tbody>{d.documents.map((doc) => (
            <tr key={doc.kind}><td>{doc.kind.replace(/_/g, ' ').toUpperCase()}</td>
              <td><span className={`pill ${doc.status === 'clear' ? 'pill-ok' : doc.status === 'pending' ? 'pill-warn' : doc.status === 'issue' ? 'pill-bad' : 'pill-muted'}`}>{st(doc.status)}</span></td>
              <td className="muted small">{doc.as_of}</td></tr>))}</tbody></table>))}
        {sec(t('present.coverage'), d.coverage.length ? (
          <ul>{d.coverage.map((c) => <li key={c.id}>{c.issuer} · {c.months ?? '—'} {lt('months', 'महीने')} / {km(c.km_limit)} {t('present.km')}{c.end_date ? ` · ${c.end_date}` : ''}{c.limits ? <div className="small muted">{c.limits}</div> : null}</li>)}</ul>
        ) : <p className="muted">{t('present.noCoverage')}</p>)}
        {sec(t('present.certification'), <p>{d.certification.status === 'active' ? t('present.certActive', { date: d.certification.valid_until }) : t('present.certPending')}</p>)}
        {sec(t('present.equipment'), d.equipment.length ? (
          <table className="simple"><tbody>{d.equipment.map((e) => (
            <tr key={e.id}><td>{e.feature}</td><td><span className={`pill ${e.working === 'pass' ? 'pill-ok' : e.working === 'fail' ? 'pill-bad' : 'pill-muted'}`}>{st(e.working)}</span></td>
              <td className="muted small">{e.origin ?? ''} {e.checked_on ?? ''}</td></tr>))}</tbody></table>
        ) : <p className="muted">{t('present.noEntries')}</p>)}
        {sec(t('present.quote'), (
          <table className="simple"><tbody>
            {d.quote.lines.map((l) => <tr key={l.kind}><td>{lt(l.label_en, l.label_hi)}</td><td className="num">{l.amount_inr != null ? inr(l.amount_inr) : t('present.pending')}</td></tr>)}
            <tr><td><b>{t('present.beforeInsurance')}</b></td><td className="num"><b>{inr(data.price.total_before_insurance_inr)}</b></td></tr>
          </tbody></table>))}
      </div>
    </section>
  )
}

function Gallery({ media, onClose }: { media: Media[]; onClose: () => void }) {
  const { t } = useTranslation()
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return (
    <dialog ref={ref} className="sheet" onClose={onClose} aria-label={t('present.gallery')} style={{ maxWidth: 'min(1000px, 96vw)' }}>
      <div className="sheet-head"><h2>{t('present.gallery')}</h2><span className="spacer" /><button className="btn btn-sm" onClick={() => ref.current?.close()}>{t('app.close')}</button></div>
      <div className="sheet-body">
        <div className={s.galleryGrid}>{media.map((m) => (
          <figure key={m.id}><img src={m.url} alt={m.caption ?? ''} /><figcaption>{m.illustration ? t('present.illustration') : m.caption}</figcaption></figure>))}</div>
      </div>
    </dialog>
  )
}

export { s as presentationStyles }
