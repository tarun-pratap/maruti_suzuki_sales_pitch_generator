import { useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery } from '@tanstack/react-query'
import { get } from '../api/client'
import type { Presentation } from '../api/types'
import type { Locale } from '../i18n'
import { PresentationView } from '../components/presentation/Presentation'
import { Loading } from '../components/Shell'

type Resp = { snapshot: Presentation & { dealer: { name: string; reference: string }; issued_at: string }; validity: { valid_offer: boolean; reasons: string[] }; expires_at: string }

/** Read-only shared snapshot. The language is fixed to the one that was validated and issued. */
export function PublicProposalPage() {
  const { token } = useParams()
  const { t } = useTranslation()
  const q = useQuery({ queryKey: ['public-proposal', token], queryFn: () => get<Resp>(`/public/proposals/${token}`), retry: false })
  if (q.isLoading) return <Loading />
  if (!q.data) return <div className="page"><b>{t('app.brand')}</b><p className="banner banner-bad" style={{ marginTop: 12 }}>{t('proposal.expired')}</p></div>
  const { snapshot: s, validity, expires_at } = q.data
  const loc = s.locale as Locale
  const tl = (k: string, o?: Record<string, unknown>) => t(k, { ...o, lng: loc })
  const banner = (
    <>
      <div className="row small muted">
        <span>{tl('proposal.ref')}: {s.dealer.reference}</span>
        <span>{tl('proposal.issued', { date: new Date(s.issued_at).toLocaleDateString(loc) })}</span>
        <span>{tl('proposal.expires', { date: new Date(expires_at).toLocaleDateString(loc) })}</span>
        <span className="spacer" />
        <a className="btn btn-sm" href={`/api/v1/public/proposals/${token}/pdf`} download>{tl('actions.pdf')}</a>
      </div>
      {!validity.valid_offer && (
        <div className="banner banner-bad" role="status">{tl('actions.notValidOffer', { reasons: validity.reasons.map((r) => tl(`reasons.${r}`)).join(', ') })}</div>
      )}
    </>
  )
  return <PresentationView data={s} locale={loc} onLocale={() => undefined} mode="proposal" banner={banner} />
}
