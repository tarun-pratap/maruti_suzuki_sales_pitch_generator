import type { ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { post } from '../api/client'
import { rolesOf, useMe } from '../api/hooks'
import { setUiLocale, type Locale } from '../i18n'
import { BrandMark, Icon } from './Icon'

/** Two-option language switch. `value`/`onChange` make it reusable for the customer's language too. */
export function LangSwitch({ value, onChange }: { value: Locale; onChange: (l: Locale) => void }) {
  const { t } = useTranslation()
  return (
    <div role="group" aria-label={t('app.language')} className="segmented">
      <button type="button" aria-pressed={value === 'en-IN'} onClick={() => onChange('en-IN')}>EN</button>
      <button type="button" aria-pressed={value === 'hi-IN'} onClick={() => onChange('hi-IN')} lang="hi">हिन्दी</button>
    </div>
  )
}

export function LanguageToggle() {
  const { i18n } = useTranslation()
  return <LangSwitch value={i18n.language as Locale} onChange={setUiLocale} />
}

const initials = (name: string) => name.replace(/\(.*?\)/g, '').trim().split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? '').join('')

export function Shell({ children }: { children: ReactNode }) {
  const { t } = useTranslation()
  const { data: me } = useMe()
  const roles = rolesOf(me)
  const qc = useQueryClient()
  const nav = useNavigate()
  const link = (to: string, label: string) => (
    <NavLink to={to} end className={({ isActive }) => (isActive ? 'active' : undefined)}>{label}</NavLink>
  )
  const signOut = async () => {
    try { await post('/auth/logout') } finally { qc.clear(); nav('/login') }
  }
  return (
    <div>
      <header className="app-header">
        <div className="app-header-inner">
          <NavLink to="/" className="brand"><BrandMark />{t('app.brand')}</NavLink>
          <nav className="app-nav" aria-label="Main">
            {(roles.has('dse') || roles.has('dealer_manager')) && link('/', t('nav.home'))}
            {(roles.has('inventory_reviewer') || roles.has('dealer_manager')) && link('/review', t('nav.review'))}
            {(roles.has('inventory_reviewer') || roles.has('dealer_manager')) && link('/imports', t('nav.imports'))}
            {(roles.has('dse') || roles.has('inventory_reviewer') || roles.has('dealer_manager')) && link('/qr', t('nav.qr'))}
            {roles.has('dealer_manager') && link('/manager', t('nav.manager'))}
            {roles.has('platform_admin') && link('/admin', t('nav.admin'))}
          </nav>
          <span className="spacer" />
          <span className="demo-tag">{t('app.fictional')}</span>
          <LanguageToggle />
          {me && <span className="user-chip"><span className="avatar" aria-hidden>{initials(me.display_name)}</span><span className="name">{me.display_name}</span></span>}
          {me && <button className="btn btn-sm btn-ghost" onClick={signOut}><Icon name="logout" size={16} />{t('app.signOut')}</button>}
        </div>
      </header>
      {children}
    </div>
  )
}

export function Loading() {
  const { t } = useTranslation()
  return <div className="page muted row" role="status"><span className="spinner" aria-hidden />{t('app.loading')}</div>
}

export function ErrorBox({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useTranslation()
  const msg = error instanceof Error ? error.message : t('app.error')
  return (
    <div className="banner banner-bad row" role="alert">
      <Icon name="alert" />{msg} {onRetry && <button className="btn btn-sm" onClick={onRetry}>{t('app.retry')}</button>}
    </div>
  )
}
