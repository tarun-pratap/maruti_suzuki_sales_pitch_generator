import { useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { ApiError, post } from '../api/client'
import { LanguageToggle } from '../components/Shell'

export function LoginPage() {
  const { t } = useTranslation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const nav = useNavigate()
  const [sp] = useSearchParams()
  const qc = useQueryClient()

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr(null)
    try {
      await post('/auth/login', { email, password })
      // Drop the cached signed-out result so the guard waits for the fresh session instead of bouncing back here.
      qc.removeQueries({ queryKey: ['me'] })
      const next = sp.get('next')
      nav(next && next.startsWith('/') && !next.startsWith('//') ? next : '/', { replace: true })
    } catch (ex) {
      setErr(ex instanceof ApiError && ex.status === 401 ? t('login.failed') : ex instanceof Error ? ex.message : t('app.error'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page" style={{ maxWidth: 420, paddingTop: 64 }}>
      <div className="row" style={{ marginBottom: 16 }}>
        <b style={{ color: 'var(--accent)', fontSize: 20 }}>{t('app.brand')}</b>
        <span className="spacer" />
        <LanguageToggle />
      </div>
      <form className="card stack" onSubmit={submit}>
        <h1 style={{ fontSize: 22 }}>{t('login.title')}</h1>
        <label className="field">{t('login.email')}
          <input className="input" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="field">{t('login.password')}
          <input className="input" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        {err && <div className="banner banner-bad" role="alert">{err}</div>}
        <button className="btn btn-primary" disabled={busy}>{t('login.submit')}</button>
        <p className="small muted">{t('login.demoNote')} {t('app.fictional')}</p>
      </form>
    </div>
  )
}
