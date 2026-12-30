import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { BrowserQRCodeReader, type IScannerControls } from '@zxing/browser'
import { get, post } from '../api/client'
import type { Locale } from '../i18n'
import { newVisit, useVehicles } from '../api/visits'
import { tokenFromUrl } from '../lib/qr'
import { Icon } from '../components/Icon'

type CamIssue = 'insecure' | 'denied' | 'missing' | 'busy' | 'other'
const issueFrom = (e: unknown): CamIssue => {
  const n = (e as { name?: string } | null)?.name ?? ''
  if (n === 'NotAllowedError' || n === 'SecurityError') return 'denied'
  if (n === 'NotFoundError' || n === 'OverconstrainedError' || n === 'DevicesNotFoundError') return 'missing'
  if (n === 'NotReadableError' || n === 'TrackStartError' || n === 'AbortError') return 'busy'
  return 'other'
}

type BD = { detect: (v: HTMLVideoElement) => Promise<{ rawValue: string }[]> }

export function ScanPage() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const video = useRef<HTMLVideoElement>(null)
  const [issue, setIssue] = useState<CamIssue | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [live, setLive] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const handled = useRef(false)
  const vehicles = useVehicles()

  const openVehicle = async (vehicleId: number, activeVisit: number | null) => {
    const id = activeVisit ?? (await newVisit(i18n.language as Locale))
    await post(`/visits/${id}/select`, { vehicle_id: vehicleId })
    nav(`/visits/${id}/cars/${vehicleId}`)
  }

  const onText = async (text: string) => {
    if (handled.current) return
    const tok = tokenFromUrl(text)
    if (!tok) { setErr(text); return }
    handled.current = true
    // Server decides: same-dealer staff get the visit context; anything else opens the public view.
    const r = await get<{ staff: boolean; vehicle_id?: number; active_visit_id?: number | null }>(`/scan/${tok}`)
    if (r.staff && r.vehicle_id) await openVehicle(r.vehicle_id, r.active_visit_id ?? null)
    else nav(`/c/${tok}`)
  }

  useEffect(() => {
    let cancelled = false
    let stopAll: (() => void) | null = null
    setLive(false)
    const start = async () => {
      // Browsers expose the camera only in a secure context (https, or localhost/127.0.0.1).
      if (!window.isSecureContext) { setIssue('insecure'); return }
      if (!navigator.mediaDevices?.getUserMedia) { setIssue('other'); return }
      const el = video.current
      if (!el) return
      let stream: MediaStream
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false })
      } catch (e) { if (!cancelled) setIssue(issueFrom(e)); return }
      // A run cancelled while waiting for permission must release the camera and never touch the shared <video>.
      if (cancelled) { stream.getTracks().forEach((tr) => tr.stop()); return }
      let timer = 0
      let zx: IScannerControls | null = null
      stopAll = () => {
        window.clearInterval(timer)
        zx?.stop()
        stream.getTracks().forEach((tr) => tr.stop())
        if (el.srcObject === stream) el.srcObject = null
      }
      try {
        el.srcObject = stream
        await el.play()
        if (cancelled) return
        setLive(true)
        const Detector = (window as unknown as { BarcodeDetector?: (new (o: { formats: string[] }) => BD) & { getSupportedFormats?: () => Promise<string[]> } }).BarcodeDetector
        const nativeQr = Detector && (await Detector.getSupportedFormats?.().catch(() => []) ?? []).includes('qr_code')
        if (cancelled) return
        if (nativeQr && Detector) {
          const det = new Detector({ formats: ['qr_code'] })
          timer = window.setInterval(async () => {
            const codes = await det.detect(el).catch(() => [])
            if (codes[0]) void onText(codes[0].rawValue)
          }, 300)
        } else {
          zx = await new BrowserQRCodeReader().decodeFromVideoElement(el, (res) => { if (res) void onText(res.getText()) })
          if (cancelled) zx.stop()
        }
      } catch (e) { if (!cancelled) { stopAll(); setIssue(issueFrom(e)) } }
    }
    // Deferred one tick: React's dev-mode mount→unmount→mount then cancels the first run before it opens the camera.
    const kick = window.setTimeout(() => { void start() }, 0)
    return () => { cancelled = true; window.clearTimeout(kick); stopAll?.() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt])

  const issueText = issue === 'insecure' ? t('qr.camInsecure', { origin: window.location.origin })
    : issue === 'denied' ? t('qr.camDenied') : issue === 'missing' ? t('qr.camMissing')
    : issue === 'busy' ? t('qr.camBusy') : t('qr.noCamera')

  return (
    <div className="page stack">
      <h1 className="page-title">{t('qr.scanTitle')}</h1>
      {issue ? (
        <div className="banner banner-warn stack" role="status" style={{ gap: 10 }}>
          <span className="row" style={{ alignItems: 'flex-start', flexWrap: 'nowrap' }}><Icon name="alert" />{issueText}</span>
          {issue !== 'insecure' && issue !== 'missing' && (
            <div><button className="btn btn-sm" onClick={() => { setIssue(null); setAttempt((a) => a + 1) }}>{t('qr.retry')}</button></div>
          )}
        </div>
      ) : (
        <>
          <p className="muted">{t('qr.scanHelp')}</p>
          <div style={{ position: 'relative', width: '100%', maxWidth: 520 }}>
            <video ref={video} muted playsInline style={{ width: '100%', aspectRatio: '4 / 3', objectFit: 'cover', borderRadius: 12, background: '#111', display: 'block' }} />
            {!live && <span className="row small" role="status" style={{ position: 'absolute', inset: 0, justifyContent: 'center', color: '#fff' }}>
              <span className="spinner" aria-hidden />{t('qr.starting')}</span>}
          </div>
        </>
      )}
      {err && <p className="small muted">{err}</p>}
      <section className="card stack">
        <h2 className="section-title">{t('qr.manual')}</h2>
        <div className="chips">
          {(vehicles.data?.vehicles ?? []).map((v) => (
            <button key={v.vehicle_id} className="chip" onClick={() => openVehicle(v.vehicle_id, null)}>{v.stock_id} · {v.model}</button>
          ))}
        </div>
      </section>
    </div>
  )
}
