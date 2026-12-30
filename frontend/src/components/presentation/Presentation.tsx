import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import { I18nextProvider, useTranslation } from 'react-i18next'
import type { Locale } from '../../i18n'
import type { Hook, Media, Notice, Presentation as P, Proof, Reason } from '../../api/types'
import { inr, km } from '../../lib/format'
import { BrandMark, Icon, type IconName } from '../Icon'
import { LangSwitch } from '../Shell'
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
  const showPitch = !!data.pitch && !mismatch && hooks.length > 0

  return (
    <div lang={locale.startsWith('hi') ? 'hi' : 'en'} className={s.root}>
      <TopBar locale={locale} onLocale={onLocale} fixedLocale={mode === 'proposal'} data={data} onGallery={() => setGallery(true)} extra={topActions} />
      <main className={s.wrap}>
        {banner}
        <section className={s.identity} aria-label={`${idn.year ?? ''} ${idn.model} ${idn.variant}`}>
          {idn.hero ? (
            <button className={s.photoBtn} onClick={() => setGallery(true)} aria-label={t('present.gallery')}>
              <img src={idn.hero.url} alt={idn.hero.caption ?? ''} />
              {idn.hero.illustration && <span className={s.photoTag}>{t('present.illustration')}</span>}
              {data.gallery.length > 1 && <span className={s.photoCount} aria-hidden><Icon name="image" size={14} />{data.gallery.length}</span>}
            </button>
          ) : <div className={s.photoEmpty} aria-hidden><Icon name="car" size={40} strokeWidth={1.4} /></div>}
          <div className={s.idBody}>
            <span className={s.stockRef}>{idn.stock_id}</span>
            <h1 className={s.title}>{idn.year} {idn.model} {idn.variant}</h1>
            <ul className={s.specs}>
              <li><Icon name="fuel" size={16} />{t(`fuel.${idn.fuel}`)}{idn.cng_origin === 'factory' ? ` (${lt('factory', 'फ़ैक्टरी')})` : ''}</li>
              <li><Icon name="gear" size={16} />{t(`gearbox.${idn.gearbox}`)}</li>
              <li><Icon name="gauge" size={16} />{km(idn.odometer_km)} {t('present.km')}</li>
              {idn.owner_count != null && <li><Icon name="user" size={16} />{t('present.owners', { count: idn.owner_count })}</li>}
            </ul>
          </div>
          <div className={s.priceBox}>
            <div className={s.basis}>{t('present.beforeInsurance')}</div>
            <div className={s.price}>{inr(data.price.total_before_insurance_inr)}</div>
            <dl className={s.priceLines}>
              {data.price.lines.map((l) => (
                <div key={l.kind}>
                  <dt>{lt(l.label_en, l.label_hi)}</dt>
                  <dd className={l.amount_inr == null ? s.pendingAmt : undefined}>{l.amount_inr != null ? inr(l.amount_inr) : t('present.pending')}</dd>
                </div>
              ))}
            </dl>
            <div className={s.validity}>
              {data.price.is_current
                ? <><Icon name="clock" size={14} />{t('present.quoteValid', { date: data.price.valid_until ?? data.price.quote_date })}</>
                : <b className="pill pill-bad">{t('present.quoteExpired')}</b>}
            </div>
            {fit?.affordability.remaining_inr != null && fit.affordability.status !== 'over' && (
              <div className={s.left}><Icon name="check" size={15} strokeWidth={2.4} />{t('present.left', { amount: inr(fit.affordability.remaining_inr) })}</div>
            )}
          </div>
        </section>

        {mismatch && (
          <div className={`${s.alert} ${s.alertBad}`} role="status">
            <Icon name="x" size={20} />
            <div><b>{t('present.mismatch')}</b> {fit!.hard_mismatches.map(reason).join('; ')}
              <div className="small">{t('present.mismatchNote')}</div></div>
          </div>
        )}
        {fit?.status === 'needs_confirmation' && (
          <div className={`${s.alert} ${s.alertInfo}`} role="status"><Icon name="info" size={20} /><div>{fit.unknown_hard.map(reason).join('; ')}</div></div>
        )}

        <Notices notices={data.notices} />

        <section className={s.section} aria-labelledby="why">
          <div className={s.sectionHead}>
            <span className={s.sectionIcon} aria-hidden><Icon name={showPitch ? 'sparkle' : 'file'} size={18} /></span>
            <h2 id="why">{data.pitch && !mismatch ? (data.fit ? t('present.whyFits') : t('present.whyCar')) : t('present.records')}</h2>
            <span className="spacer" />
            {pitchArea}
          </div>
          <div aria-live="polite" className="visually-hidden">{announce}</div>
          {showPitch ? (
            <Carousel resetKey={`${data.versions.pitch_revision}-${locale}-${data.versions.pref_revision}`}
              label={t('present.whyFits')} items={hooks.map((h, i) => <HookCard key={h.fact_key} hook={h} n={i + 1} gallery={data.gallery} />)} />
          ) : data.records.length ? (
            <>
              <p className={s.sectionNote}>{t('present.recordsNote')}</p>
              <Carousel resetKey={`records-${locale}`} label={t('present.records')}
                items={data.records.map((r, i) => <RecordCard key={r.fact_key} proof={r} n={i + 1} gallery={data.gallery} />)} />
            </>
          ) : <p className="empty">{t('present.noRecords')}</p>}
        </section>

        {data.pitch && !mismatch && data.pitch.story.length > 0 && (
          <section className={s.section} aria-labelledby="drive">
            <div className={s.sectionHead}>
              <span className={s.sectionIcon} aria-hidden><Icon name="car" size={18} /></span>
              <h2 id="drive">{t('present.yourDrive')}</h2>
            </div>
            <div className={s.story}>
              {data.pitch.story.map((seg, i) => seg.kind === 'invite'
                ? <p key={i} className={s.invite}><Icon name="arrowRight" size={18} strokeWidth={2.2} /><span>{seg.text}</span></p>
                : <p key={i}>{seg.text}</p>)}
            </div>
            {data.pitch.objection_response && mode === 'staff' && (
              <div className={`${s.story} ${s.objection}`}>
                {data.pitch.objection_response.map((seg, i) => <p key={i}>{seg.text}</p>)}
              </div>
            )}
          </section>
        )}

        <Condition data={data} />
        <Details data={data} locale={locale} />
      </main>
      {actions && <div className={s.actions}><div className={s.dock}>{actions}</div></div>}
      {gallery && <Gallery media={data.gallery} onClose={() => setGallery(false)} />}
    </div>
  )
}

function TopBar({ locale, onLocale, fixedLocale, data, onGallery, extra }: { locale: Locale; onLocale: (l: Locale) => void; fixedLocale: boolean; data: P; onGallery: () => void; extra?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <header className={s.topbar}>
      <div className={s.topInner}>
        <span className="brand"><BrandMark size={32} />
          <span className={s.brandStack}><span className={s.brandText}>{t('app.brand')}</span><span className={s.demoTag}>{t('app.fictional')}</span></span>
        </span>
        <span className="spacer" />
        <div className={s.topTools}>
          {!fixedLocale && <LangSwitch value={locale} onChange={onLocale} />}
          <ListenButton locale={locale} text={data.pitch?.speech?.opening ?? null}
            stopKey={`${data.vehicle_id}-${data.versions.pitch_revision}-${locale}-${data.versions.pref_revision}`} />
          <button className="btn btn-sm btn-ghost" onClick={onGallery} disabled={!data.gallery.length}><Icon name="image" size={16} />{t('present.gallery')}</button>
          {extra}
        </div>
      </div>
    </header>
  )
}

function Notices({ notices }: { notices: Notice[] }) {
  const { t } = useTranslation()
  if (!notices.length) return null
  return (
    <section className={s.notices} aria-labelledby="attn">
      <h2 id="attn"><Icon name="alert" size={18} />{t('present.attention')}</h2>
      <ul className={s.noticeList}>
        {notices.map((n) => (
          <li key={n.key} className={n.severity === 'material' ? s.noticeMaterial : undefined}>
            <span className={s.noticeDot} aria-hidden />
            <div>
              <span className={n.severity === 'material' ? s.material : s.noticeTitle}>{n.title}</span>
              {n.detail && <span className={s.noticeDetail}>{n.detail}</span>}
            </div>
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
      {proof.evidence_ids.length > 0 && <div className={s.evidence}>{proof.evidence_ids.map((e) => <code key={e}><Icon name="file" size={12} />{e}</code>)}</div>}
      {photos.length > 0 && <div className={s.thumbs}>{photos.map((p) => <img key={p.id} src={p.url} alt={p.caption ?? ''} />)}</div>}
    </div>
  )
}

function AtCar({ text }: { text: string }) {
  const { t } = useTranslation()
  return (
    <div className={s.atCar}>
      <Icon name="hand" size={18} />
      <div><b>{t('present.tryAtCar')}:</b> {text}</div>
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
      {hook.pending.map((p) => <div key={p.key} className={s.pendingMark}><Icon name="alert" size={15} />{t('present.pendingCheck')}: {p.title}</div>)}
      <AtCar text={hook.show_at_car} />
      {hook.proof && (
        <div className={s.proofWrap}>
          <button className={s.proofBtn} aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
            <Icon name="file" size={15} />{open ? t('present.hideProof') : t('present.proof')}<Icon name="chevronDown" size={15} className={s.chev} />
          </button>
          <div id={id} hidden={!open}>{open && <ProofBlock proof={hook.proof} gallery={gallery} />}</div>
        </div>
      )}
    </article>
  )
}

function RecordCard({ proof, n, gallery }: { proof: Proof; n: number; gallery: Media[] }) {
  return (
    <article className={s.hook} aria-roledescription="card">
      <span className={s.hookNo}>{String(n).padStart(2, '0')}</span>
      <h3 className={s.hookTitle}>{proof.title}</h3>
      <ProofBlock proof={proof} gallery={gallery} />
      {proof.check && <AtCar text={proof.check} />}
    </article>
  )
}

function Condition({ data }: { data: P }) {
  const { t } = useTranslation()
  const c = data.condition
  const col = (title: string, tone: string, icon: IconName, items: ReactNode[]) => (
    <div className={`${s.condCol} ${tone}`}>
      <div className={s.condHead}>
        <span className={s.condIcon} aria-hidden><Icon name={icon} size={16} strokeWidth={2.1} /></span>
        <h3>{title}</h3>
        <span className={s.condCount}>{items.length}</span>
      </div>
      {items.length ? <ul>{items}</ul> : <p className={s.condEmpty}>—</p>}
    </div>
  )
  return (
    <section className={s.section} aria-labelledby="cond">
      <div className={s.sectionHead}>
        <span className={s.sectionIcon} aria-hidden><Icon name="wallet" size={18} /></span>
        <h2 id="cond">{t('present.conditionCosts')}</h2>
      </div>
      <div className={s.condGrid}>
        {col(t('present.completed'), s.toneOk, 'check', c.completed.map((w) => (
          <li key={w.id}>{w.description}{w.date ? <span className={s.condMeta}>{w.date}</span> : null}{w.included_in_quote ? <span className="pill pill-ok">{t('present.included')}</span> : null}</li>)))}
        {col(t('present.beforeDelivery'), s.toneInfo, 'wrench', c.before_delivery.map((d) => <li key={d.key}>{d.title}</li>))}
        {col(t('present.soldAsSeen'), s.toneMuted, 'info', c.findings.map((d) => <li key={d.key}>{d.title}</li>))}
        {col(t('present.youMayPay'), s.toneWarn, 'wallet', c.buyer_may_pay.map((d) => (
          <li key={d.key}>{d.title}{d.detail ? <span className={s.condMeta}>{d.detail}</span> : null}</li>)))}
      </div>
    </section>
  )
}

function Details({ data, locale }: { data: P; locale: Locale }) {
  const { t } = useTranslation()
  const d = data.details
  const st = (k: string) => t(`present.status.${k}`, { defaultValue: k })
  const lt = (en: string, hi: string) => (locale.startsWith('hi') ? hi : en)
  const sec = (icon: IconName, title: string, body: ReactNode, count?: number) => (
    <details>
      <summary>
        <span className={s.detailIcon} aria-hidden><Icon name={icon} size={17} /></span>
        <span>{title}</span>
        {count != null && count > 0 && <span className={s.detailCount}>{count}</span>}
        <Icon name="chevronDown" size={18} className={s.chev} />
      </summary>
      <div className={s.detailBody}>{body}</div>
    </details>
  )
  const empty = <p className="muted small">{t('present.noEntries')}</p>
  return (
    <section className={s.section} aria-labelledby="details">
      <div className={s.sectionHead}>
        <span className={s.sectionIcon} aria-hidden><Icon name="list" size={18} /></span>
        <h2 id="details">{t('present.details')}</h2>
      </div>
      <div className={s.details}>
        {sec('shield', t('present.inspection'), d.inspection.length ? (
          <ul>{d.inspection.map((i) => (
            <li key={i.id}>{i.date} · {t(`present.result.${i.result}`, { defaultValue: i.result })}
              {i.checkpoints ? ` · ${t('present.checkpoints', { n: i.checkpoints })}` : ''}
              {i.rating ? ` · ${t('present.rating')}: ${i.rating.value}/${i.rating.scale} (${i.rating.scope})` : ''}</li>))}</ul>
        ) : empty, d.inspection.length)}
        {sec('car', t('present.underbody'), (
          <div className="stack">
            {d.underbody.findings.length ? <ul>{d.underbody.findings.map((f) => (
              <li key={f.id}>{f.date} · {f.text} <span className="pill pill-muted">{t(`present.result.${f.result}`, { defaultValue: f.result })}</span></li>))}</ul>
              : empty}
            {d.underbody.photos.length > 0 && <div className={s.galleryGrid}>{d.underbody.photos.map((m) => (
              <figure key={m.id}><img src={m.url} alt={m.caption ?? ''} /><figcaption>{m.caption}</figcaption></figure>))}</div>}
          </div>), d.underbody.findings.length)}
        {sec('wrench', t('present.work'), data.condition.completed.length || data.condition.before_delivery.length ? (
          <ul>
            {data.condition.completed.map((w) => <li key={w.id}><code className={s.ref}>{w.id}</code> {w.description} · {w.date} <span className="pill pill-ok">{st('completed')}</span></li>)}
            {data.condition.before_delivery.map((n) => <li key={n.key}>{n.title} <span className="pill pill-info">{st(n.work_status ?? 'approved')}</span></li>)}
          </ul>) : empty, data.condition.completed.length + data.condition.before_delivery.length)}
        {sec('clock', t('present.service'), (
          <div className="stack" style={{ gap: 8 }}>
            <p><span className={`pill ${d.service.coverage === 'complete' ? 'pill-ok' : 'pill-warn'}`}>{d.service.coverage === 'complete' ? t('present.completeHistory') : t('present.partialHistory')}</span></p>
            {d.service.entries.length ? <ul>{d.service.entries.map((e) => <li key={e.id}>{e.date} · {km(e.odometer_km)} {t('present.km')} · {e.workshop}</li>)}</ul>
              : empty}
          </div>), d.service.entries.length)}
        {sec('user', t('present.ownership'), (
          <ul>
            {d.ownership.owner_count != null && <li>{t('present.owners', { count: d.ownership.owner_count })}{d.ownership.owner_count_confirmed ? ` · ${t('present.ownerConfirmed')}` : ''}</li>}
            {d.ownership.previous_usage && <li>{t('present.usage', { usage: d.ownership.previous_usage })}</li>}
            <li>{d.ownership.reason_for_sale ?? t('present.reasonUnavailable')}</li>
          </ul>))}
        {sec('file', t('present.documents'), (
          <table className="simple"><tbody>{d.documents.map((doc) => (
            <tr key={doc.kind}><td><b>{doc.kind.replace(/_/g, ' ').toUpperCase()}</b></td>
              <td><span className={`pill ${doc.status === 'clear' ? 'pill-ok' : doc.status === 'pending' ? 'pill-warn' : doc.status === 'issue' ? 'pill-bad' : 'pill-muted'}`}>{st(doc.status)}</span></td>
              <td className="muted small num">{doc.as_of}</td></tr>))}</tbody></table>), d.documents.length)}
        {sec('shield', t('present.coverage'), d.coverage.length ? (
          <ul>{d.coverage.map((c) => <li key={c.id}>{c.issuer} · {c.months ?? '—'} {lt('months', 'महीने')} / {km(c.km_limit)} {t('present.km')}{c.end_date ? ` · ${c.end_date}` : ''}{c.limits ? <div className="small muted">{c.limits}</div> : null}</li>)}</ul>
        ) : <p className="muted small">{t('present.noCoverage')}</p>, d.coverage.length)}
        {sec('check', t('present.certification'), <p>{d.certification.status === 'active'
          ? <span className="pill pill-ok">{t('present.certActive', { date: d.certification.valid_until })}</span>
          : <span className="pill pill-warn">{t('present.certPending')}</span>}</p>)}
        {sec('list', t('present.equipment'), d.equipment.length ? (
          <table className="simple"><tbody>{d.equipment.map((e) => (
            <tr key={e.id}><td>{e.feature}</td><td><span className={`pill ${e.working === 'pass' ? 'pill-ok' : e.working === 'fail' ? 'pill-bad' : 'pill-muted'}`}>{st(e.working)}</span></td>
              <td className="muted small num">{e.origin ?? ''} {e.checked_on ?? ''}</td></tr>))}</tbody></table>
        ) : empty, d.equipment.length)}
        {sec('wallet', t('present.quote'), (
          <table className="simple"><tbody>
            {d.quote.lines.map((l) => <tr key={l.kind}><td>{lt(l.label_en, l.label_hi)}</td><td className="num">{l.amount_inr != null ? inr(l.amount_inr) : t('present.pending')}</td></tr>)}
            <tr className={s.totalRow}><td><b>{t('present.beforeInsurance')}</b></td><td className="num"><b>{inr(data.price.total_before_insurance_inr)}</b></td></tr>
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
