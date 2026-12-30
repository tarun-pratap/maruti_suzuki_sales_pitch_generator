import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, get, post } from '../api/client'
import { useMe } from '../api/hooks'
import type { Presentation, Visit } from '../api/types'
import type { Locale } from '../i18n'
import { PresentationView, presentationStyles } from '../components/presentation/Presentation'
import { Icon } from '../components/Icon'
import { DsePanel } from '../components/DsePanel'
import { ShareDialog } from '../components/ShareDialog'
import { Sheet } from '../components/Sheet'
import { ErrorBox, Loading } from '../components/Shell'
import { FollowUpForm } from './MatchesPage'
import { usePitchRun, type PitchBody, type RunResult } from '../hooks/usePitchRun'

type Msg = { tone: 'info' | 'warn' | 'bad'; text: string; staffOnly?: boolean; retry?: boolean; needsLink?: boolean }

export function StaffPresentationPage() {
  const { visitId, vehicleId } = useParams()
  const vid = Number(visitId)
  const carId = Number(vehicleId)
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const { data: me } = useMe()
  const visit = useQuery({ queryKey: ['visit', vid], queryFn: () => get<Visit>(`/visits/${vid}`) })
  const [locale, setLocale] = useState<Locale | null>(null)
  const [present, setPresent] = useState(false)
  const [panel, setPanel] = useState(false)
  const [msg, setMsg] = useState<Msg | null>(null)
  const [announce, setAnnounce] = useState('')
  const [proposalId, setProposalId] = useState<number | null>(null)
  const [shareOpen, setShareOpen] = useState(false)
  const [follow, setFollow] = useState(false)
  const [actionMsg, setActionMsg] = useState<string | null>(null)
  const lastRun = useRef<PitchBody | null>(null)

  // The customer's language: an explicit switch wins, else the language captured in needs, else the UI language.
  const loc: Locale = locale ?? visit.data?.needs.language ?? (i18n.language as Locale)
  // Customer-visible strings (actions, AI availability) use the customer's language; staff-only notes use the DSE's.
  const tc = useMemo(() => i18n.getFixedT(loc), [i18n, loc])
  const mode = present ? 'present' : 'staff'
  const pres = useQuery({
    queryKey: ['presentation', vid, carId, loc, mode],
    queryFn: () => get<Presentation>(`/visits/${vid}/vehicles/${carId}/presentation?locale=${loc}&mode=${mode}`),
    enabled: !!visit.data,
  })
  const data = pres.data

  const refresh = useCallback(async () => {
    await qc.invalidateQueries({ queryKey: ['presentation', vid, carId] })
    await qc.invalidateQueries({ queryKey: ['visit', vid] })
  }, [qc, vid, carId])

  const onDone = useCallback(async (r: RunResult) => {
    const d = r.detail as Record<string, unknown>
    switch (r.outcome) {
      case 'saved': setMsg(null); setAnnounce(tc('present.updated')); break
      case 'stale': setMsg({ tone: 'info', text: tc('pitch.stale') }); break
      case 'factual_view': setMsg(d.needs_confirmation ? { tone: 'info', text: t('dse.needsConfirm'), staffOnly: true, needsLink: true } : null); break
      case 'needs_confirmation': setMsg({ tone: 'info', text: `${t('dse.needsConfirm')}${d.proposed_constraint ? ` (${d.proposed_constraint})` : ''}`, staffOnly: true, needsLink: true }); break
      case 'needs_review': setMsg({ tone: 'info', text: String(d.message ?? t('dse.challengeHelp')), staffOnly: true }); break
      case 'open_evidence': {
        const comp = String(d.component ?? '')
        setMsg({ tone: d.has_records ? 'info' : 'warn', text: d.has_records ? t('dse.openEvidence', { component: comp }) : t('dse.flagged'), staffOnly: true })
        document.getElementById('details')?.scrollIntoView({ behavior: 'smooth' })
        break
      }
      case 'language': setLocale((d.language as Locale) ?? 'hi-IN'); break
      default: {
        const code = String(d.code ?? '')
        setMsg(code === 'not_configured' ? { tone: 'warn', text: tc('pitch.notConfigured') }
          : code === 'validation_failed' ? { tone: 'bad', text: `${tc('pitch.unavailable')} — ${tc('pitch.failedValidation')}`, retry: true }
          : { tone: 'bad', text: `${tc('pitch.unavailable')}. ${tc('pitch.unavailableHelp')}`, retry: true })
      }
    }
    await refresh()
  }, [t, tc, refresh])
  const runner = usePitchRun(vid, onDone)

  const run = useCallback((b: Omit<PitchBody, 'vehicle_id' | 'locale'>, l: Locale = loc) => {
    const body: PitchBody = { vehicle_id: carId, locale: l, expected_pref_revision: visit.data?.pref_revision, ...b }
    lastRun.current = body
    setMsg(null)
    void runner.start(body)
  }, [carId, loc, runner, visit.data?.pref_revision])

  // No automatic generation: every AI run (and its cost) starts from an explicit DSE tap.

  useEffect(() => {
    if (runner.error) {
      if (runner.error.code === 'stale') { void refresh(); return }
      const nc = runner.error.code === 'not_configured' || runner.error.status === 503
      setMsg({ tone: nc ? 'warn' : 'bad', text: nc ? tc('pitch.notConfigured') : `${tc('pitch.unavailable')}: ${runner.error.message}`, retry: !nc })
    }
  }, [runner.error, refresh, tc])

  if (visit.error) return <div className="page"><ErrorBox error={visit.error} /></div>
  if (!data) return pres.error ? <div className="page"><ErrorBox error={pres.error} onRetry={() => pres.refetch()} /></div> : <Loading />

  const saveProposal = async () => {
    setActionMsg(null)
    try {
      const r = await post<{ proposal_id: number }>('/proposals', { visit_id: vid, vehicle_id: carId, locale: loc })
      setProposalId(r.proposal_id)
      setShareOpen(true)
      setActionMsg(tc('actions.proposalSaved', { n: data.pitch_state?.revision_no ?? '' }))
    } catch (e) {
      setActionMsg(e instanceof ApiError && e.code === 'no_valid_revision' ? tc('actions.noProposal') : e instanceof Error ? e.message : t('app.error'))
    }
  }
  const drive = async () => {
    setActionMsg(null)
    try {
      const r = await post<{ status: string }>(`/visits/${vid}/drive-requests`, { vehicle_id: carId })
      setActionMsg(r.status === 'requested' ? tc('actions.driveRequested') : tc('actions.drivePending'))
    } catch (e) { setActionMsg(e instanceof Error ? e.message : t('app.error')) }
  }

  const nodeLabel = runner.nodes.length ? t(`pitch.progress.${runner.nodes[runner.nodes.length - 1]}`, { defaultValue: '' }) : ''
  const ps = data.pitch_state
  const currentPitch = !!ps && ps.status === 'current' && !ps.outdated_preferences
  const canGenerate = !present && me?.ai_configured && data.fit?.status !== 'mismatch' && data.fit?.status !== 'unavailable'
  const pitchArea = runner.running ? (
    <span className={presentationStyles.pitchStatus} role="status"><span className="spinner" aria-hidden />{tc('pitch.generating')}{!present && nodeLabel ? ` · ${nodeLabel}` : ''}</span>
  ) : !canGenerate ? null : !currentPitch ? (
    <button className="btn btn-sm btn-primary" onClick={() => run({ intent: 'generate' }, loc)}><Icon name="sparkle" size={16} />{t('pitch.generate')}</button>
  ) : !ps.has_locale ? (
    <button className="btn btn-sm btn-primary" onClick={() => run({ intent: 'language' }, loc)}><Icon name="sparkle" size={16} />{t('pitch.generateLanguage')}</button>
  ) : (
    <button className="btn btn-sm btn-soft" onClick={() => run({ intent: 'generate' }, loc)}><Icon name="sparkle" size={16} />{t('pitch.regenerate')}</button>
  )

  const showMsg = msg && (!msg.staffOnly || !present)
  const banner = (
    <>
      {showMsg && (
        <div className={`banner banner-${msg!.tone}`} role="status">
          {msg!.text}{' '}
          {msg!.retry && <button className="btn btn-sm" onClick={() => { if (lastRun.current) void runner.start(lastRun.current) }}>{t('app.retry')}</button>}
          {msg!.needsLink && <Link className="btn btn-sm" to={`/visits/${vid}/needs?back=cars/${carId}`}>{t('dse.changeNeeds')}</Link>}
        </div>
      )}
      {!present && data.pitch_state?.outdated_preferences && !runner.running && <div className="banner banner-info">{t('pitch.outdated')}</div>}
      {!present && !me?.ai_configured && !msg && <div className="banner banner-warn">{tc('pitch.notConfigured')}</div>}
    </>
  )

  const topActions = present ? (
    <button className="btn btn-sm" onClick={() => setPresent(false)}><Icon name="x" size={16} />{tc('present.exitPresent')}</button>
  ) : (
    <>
      <Link className="btn btn-sm btn-ghost" to={`/visits/${vid}/matches`}><Icon name="list" size={16} />{t('matches.title')}</Link>
      <button className="btn btn-sm btn-primary" onClick={() => { setPanel(false); setPresent(true) }}><Icon name="monitor" size={16} />{t('present.present')}</button>
      <button className="btn btn-sm" aria-expanded={panel} onClick={() => setPanel(!panel)}><Icon name="panel" size={16} />{t('dse.open')}</button>
    </>
  )

  const actions = (
    <>
      <button className="btn btn-primary" disabled={!data.actions.can_create_proposal || !data.pitch_state || data.pitch_state.outdated_preferences || runner.running}
        title={!data.pitch_state ? tc('actions.noProposal') : undefined} onClick={saveProposal}>{tc('actions.proposal')}</button>
      {proposalId && <button className="btn" onClick={() => setShareOpen(true)}>{tc('actions.share')}</button>}
      <button className="btn" onClick={drive}>{data.actions.can_request_drive ? tc('actions.drive') : tc('actions.drivePref')}</button>
      <button className="btn" onClick={() => setFollow(true)}>{tc('actions.followUp')}</button>
      {actionMsg && <span className="small" role="status">{actionMsg}</span>}
    </>
  )

  return (
    <>
      <PresentationView data={data} locale={loc} onLocale={(l) => setLocale(l)} mode={mode} topActions={topActions}
        pitchArea={pitchArea} actions={actions} announce={announce} banner={banner} />
      {!present && panel && data.staff && (
        <DsePanel data={data} visitId={vid} locale={loc} running={runner.running} onClose={() => setPanel(false)} run={(b) => run(b)} />
      )}
      {proposalId && shareOpen && <ShareDialog key={proposalId} proposalId={proposalId} onClose={() => setShareOpen(false)} />}
      {follow && (
        <Sheet title={t('actions.followUp')} onClose={() => setFollow(false)}>
          <FollowUpForm visitId={vid} kind="callback" onDone={() => { setFollow(false); setActionMsg(tc('actions.followUpSaved')) }} />
        </Sheet>
      )}
    </>
  )
}
