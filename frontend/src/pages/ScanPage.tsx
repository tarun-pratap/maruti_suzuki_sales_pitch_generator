import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { BrowserQRCodeReader, type IScannerControls } from '@zxing/browser'
import { get, post } from '../api/client'
import type { Locale } from '../i18n'
import { newVisit, useVehicles } from '../api/visits'
import { tokenFromUrl } from '../lib/qr'

type BD = { detect: (v: HTMLVideoElement) => Promise<{ rawValue: string }[]> }

export function ScanPage() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const video = useRef<HTMLVideoElement>(null)
  const [noCam, setNoCam] = useState(false)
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
    let stop: (() => void) | null = null
    let cancelled = false
    const start = async () => {
      if (!navigator.mediaDevices?.getUserMedia) { setNoCam(true); return }
      const Detector = (window as unknown as { BarcodeDetector?: new (o: { formats: string[] }) => BD }).BarcodeDetector
      try {
        if (Detector && video.current) {
          const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } })
          if (cancelled) { stream.getTracks().forEach((tr) => tr.stop()); return }
          video.current.srcObject = stream
          await video.current.play()
          const det = new Detector({ formats: ['qr_code'] })
          const timer = window.setInterval(async () => {
            if (!video.current) return
            const codes = await det.detect(video.current).catch(() => [])
            if (codes[0]) void onText(codes[0].rawValue)
          }, 300)
          stop = () => { window.clearInterval(timer); stream.getTracks().forEach((tr) => tr.stop()) }
        } else if (video.current) {
          const controls: IScannerControls = await new BrowserQRCodeReader().decodeFromConstraints(
            { video: { facingMode: 'environment' } }, video.current, (res) => { if (res) void onText(res.getText()) })
          stop = () => controls.stop()
          if (cancelled) stop()
        }
      } catch { setNoCam(true) }
    }
    void start()
    return () => { cancelled = true; stop?.() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="page stack">
      <h1 style={{ fontSize: 24 }}>{t('qr.scanTitle')}</h1>
      {noCam ? <div className="banner banner-warn">{t('qr.noCamera')}</div> : (
        <>
          <p className="muted">{t('qr.scanHelp')}</p>
          <video ref={video} muted playsInline style={{ width: '100%', maxWidth: 520, borderRadius: 12, background: '#111' }} />
        </>
      )}
      {err && <p className="small muted">{err}</p>}
      <section className="card stack">
        <h2 style={{ fontSize: 18 }}>{t('qr.manual')}</h2>
        <div className="chips">
          {(vehicles.data?.vehicles ?? []).map((v) => (
            <button key={v.vehicle_id} className="chip" onClick={() => openVehicle(v.vehicle_id, null)}>{v.stock_id} · {v.model}</button>
          ))}
        </div>
      </section>
    </div>
  )
}
