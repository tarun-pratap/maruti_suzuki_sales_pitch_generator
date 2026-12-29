import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { BrowserQRCodeSvgWriter } from '@zxing/browser'
import { get } from '../api/client'
import { ErrorBox, Loading } from '../components/Shell'

type Labels = { base_url: string; localhost_warning: boolean; labels: { vehicle_id: number; stock_ref: string; model: string; variant: string; url: string }[] }

function Qr({ text, size = 180 }: { text: string; size?: number }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.replaceChildren(new BrowserQRCodeSvgWriter().write(text, size, size))
  }, [text, size])
  return <div ref={ref} role="img" aria-label={text} style={{ width: size, height: size }} />
}

/** Printable sheet: one opaque, revocable code per stock unit plus a short stock reference. No VIN, no customer data. */
export function QrPage() {
  const { t } = useTranslation()
  const q = useQuery({ queryKey: ['qr'], queryFn: () => get<Labels>('/qr-labels') })
  if (q.isLoading) return <Loading />
  if (!q.data) return <div className="page"><ErrorBox error={q.error} /></div>
  return (
    <div className="page stack">
      <style>{`@media print { header, .no-print { display: none !important; } .page { padding: 0 !important; max-width: none !important; }
        .qr-grid { gap: 6mm !important; } .qr-label { break-inside: avoid; border: 1px dashed #999 !important; } @page { size: A4; margin: 10mm; } }`}</style>
      <div className="row no-print">
        <h1 style={{ fontSize: 24 }}>{t('qr.title')}</h1><span className="spacer" />
        <button className="btn btn-primary" onClick={() => window.print()}>{t('qr.print')}</button>
      </div>
      {q.data.localhost_warning && <div className="banner banner-warn no-print">{t('qr.localWarn', { base: q.data.base_url })}</div>}
      <div className="qr-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: 16 }}>
        {q.data.labels.map((l) => (
          <div key={l.vehicle_id} className="card qr-label" style={{ textAlign: 'center' }}>
            <div style={{ display: 'flex', justifyContent: 'center' }}><Qr text={l.url} /></div>
            <div style={{ fontWeight: 700, fontSize: 20 }}>{l.stock_ref}</div>
            <div className="small">{l.model} {l.variant}</div>
            <div className="small muted">{t('app.brand')} · {t('app.fictional')}</div>
          </div>
        ))}
      </div>
    </div>
  )
}
