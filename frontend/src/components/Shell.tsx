import type { ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { post } from '../api/client'
import { rolesOf, useMe } from '../api/hooks'
import { setUiLocale, type Locale } from '../i18n'

export function LanguageToggle() {
  const { i18n, t } = useTranslation()
  const cur = i18n.language as Locale
  return (
    <div role="group" aria-label={t('app.language')} className="row" style={{ gap: 4 }}>
      <button className="btn btn-sm" aria-pressed={cur === 'en-IN'} onClick={() => setUiLocale('en-IN')}
        style={cur === 'en-IN' ? { background: 'var(--accent-2)' } : undefined}>EN</button>
      <button className="btn btn-sm" aria-pressed={cur === 'hi-IN'} onClick={() => setUiLocale('hi-IN')} lang="hi"
        style={cur === 'hi-IN' ? { background: 'var(--accent-2)' } : undefined}>हिन्दी</button>
    </div>
  )
}

export function Shell({ children }: { children: ReactNode }) {
  const { t } = useTranslation()
  const { data: me } = useMe()
  const roles = rolesOf(me)
  const qc = useQueryClient()
  const nav = useNavigate()
  const link = (to: string, label: string) => (
    <NavLink to={to} end className="btn btn-sm btn-ghost" style={({ isActive }) => (isActive ? { background: 'var(--accent-2)' } : {})}>{label}</NavLink>
  )
  const signOut = async () => {
    try { await post('/auth/logout') } finally { qc.clear(); nav('/login') }
  }
  return (
    <div>
      <header style={{ background: '#fff', borderBottom: '1px solid var(--line)', position: 'sticky', top: 0, zIndex: 10 }}>
        <nav className="row" style={{ maxWidth: 1200, margin: '0 auto', padding: '8px 16px', gap: 6 }} aria-label="Main">
          <b style={{ color: 'var(--accent)', marginRight: 8 }}>{t('app.brand')}</b>
          {(roles.has('dse') || roles.has('dealer_manager')) && link('/', t('nav.home'))}
          {(roles.has('inventory_reviewer') || roles.has('dealer_manager')) && link('/review', t('nav.review'))}
          {(roles.has('inventory_reviewer') || roles.has('dealer_manager')) && link('/imports', t('nav.imports'))}
          {(roles.has('dse') || roles.has('inventory_reviewer') || roles.has('dealer_manager')) && link('/qr', t('nav.qr'))}
          {roles.has('dealer_manager') && link('/manager', t('nav.manager'))}
          {roles.has('platform_admin') && link('/admin', t('nav.admin'))}
          <span className="spacer" />
          <span className="pill pill-muted">{t('app.fictional')}</span>
          <LanguageToggle />
          {me && <span className="small muted">{me.display_name}</span>}
          {me && <button className="btn btn-sm" onClick={signOut}>{t('app.signOut')}</button>}
        </nav>
      </header>
      {children}
    </div>
  )
}

export function Loading() {
  const { t } = useTranslation()
  return <div className="page muted" role="status">{t('app.loading')}</div>
}

export function ErrorBox({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useTranslation()
  const msg = error instanceof Error ? error.message : t('app.error')
  return (
    <div className="banner banner-bad" role="alert">
      {msg} {onRetry && <button className="btn btn-sm" onClick={onRetry}>{t('app.retry')}</button>}
    </div>
  )
}
