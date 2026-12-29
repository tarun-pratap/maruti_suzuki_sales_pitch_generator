import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get, post } from '../api/client'
import type { Presentation } from '../api/types'
import type { Locale } from '../i18n'
import { Sheet } from './Sheet'
import { ErrorBox, Loading } from './Shell'
import { PresentationView } from './presentation/Presentation'

type ProposalResp = { proposal_id: number; snapshot: Presentation & { dealer: { name: string; reference: string }; issued_at: string }; validity: { valid_offer: boolean; reasons: string[] } }
type ShareResp = { share_id: number; url: string; expires_at: string; local_only: boolean }

/** Preview of exactly what a customer will receive (the immutable snapshot), then PDF / link / native share. Nothing is sent automatically. */
export function ShareDialog({ proposalId, onClose }: { proposalId: number; onClose: () => void }) {
  const { t, i18n } = useTranslation()
  const q = useQuery({ queryKey: ['proposal', proposalId], queryFn: () => get<ProposalResp>(`/proposals/${proposalId}`) })
  const [share, setShare] = useState<ShareResp | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [preview, setPreview] = useState(false)

  const create = async () => {
    setErr(null)
    try { setShare(await post<ShareResp>(`/proposals/${proposalId}/share`, {})) } catch (e) { setErr(e) }
  }
  const revoke = async () => {
    if (!share) return
    try { await post(`/shares/${share.share_id}/revoke`); setShare(null); setMsg(t('actions.revoked')) } catch (e) { setErr(e) }
  }
  const copy = async () => {
    if (!share) return
    try { await navigator.clipboard.writeText(share.url); setMsg(t('actions.copied')) } catch { setMsg(share.url) }
  }
  const nativeShare = async () => {
    if (share && navigator.share) { try { await navigator.share({ url: share.url, title: t('proposal.title') }) } catch { /* user cancelled */ } }
  }
  const snap = q.data?.snapshot
  const loc = (snap?.locale ?? i18n.language) as Locale
  return (
    <Sheet title={t('actions.share')} onClose={onClose} wide={preview}>
      {q.isLoading && <Loading />}
      {q.error != null && <ErrorBox error={q.error} />}
      {q.data && snap && (
        <div className="stack">
          <p className="small muted">{snap.dealer.reference} · {t('proposal.issued', { date: new Date(snap.issued_at).toLocaleString(i18n.language) })}</p>
          {!q.data.validity.valid_offer && (
            <div className="banner banner-bad">{t('actions.notValidOffer', { reasons: q.data.validity.reasons.map((r) => t(`reasons.${r}`)).join(', ') })}</div>
          )}
          <div className="row">
            <a className="btn" href={`/api/v1/proposals/${proposalId}/pdf`} download>{t('actions.pdf')}</a>
            <button className="btn" aria-expanded={preview} onClick={() => setPreview(!preview)}>{t('actions.sharePreview')}</button>
            {!share && q.data.validity.valid_offer && <button className="btn btn-primary" onClick={create}>{t('actions.shareCreate')}</button>}
          </div>
          {share && (
            <div className="card stack">
              {share.local_only && <div className="banner banner-warn">{t('actions.shareLocal')}</div>}
              <input className="input" readOnly value={share.url} onFocus={(e) => e.target.select()} aria-label="URL" />
              <span className="small muted">{t('actions.shareExpiry', { date: new Date(share.expires_at).toLocaleDateString(i18n.language) })}</span>
              <div className="row">
                <button className="btn" onClick={copy}>{t('actions.copy')}</button>
                <a className="btn" href={`https://wa.me/?text=${encodeURIComponent(share.url)}`} target="_blank" rel="noopener noreferrer">{t('actions.whatsapp')}</a>
                {typeof navigator !== 'undefined' && 'share' in navigator && <button className="btn" onClick={nativeShare}>{t('actions.nativeShare')}</button>}
                <span className="spacer" />
                <button className="btn btn-danger" onClick={revoke}>{t('actions.revoke')}</button>
              </div>
            </div>
          )}
          {msg && <p role="status" className="small">{msg}</p>}
          {err != null && <ErrorBox error={err} />}
          {preview && (
            <div style={{ border: '1px solid var(--line)', borderRadius: 12, overflow: 'hidden' }}>
              <PresentationView data={snap} locale={loc} onLocale={() => undefined} mode="proposal" />
            </div>
          )}
        </div>
      )}
    </Sheet>
  )
}
