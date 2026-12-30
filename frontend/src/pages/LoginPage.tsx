import { useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { ApiError, post } from '../api/client'
import { LanguageToggle } from '../components/Shell'
import { BrandMark, Icon } from '../components/Icon'
import s from './pages.module.css'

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
    <div className={s.loginWrap}>
      <aside className={s.loginAside}>
        <div className={s.loginBrand}><BrandMark size={34} />{t('app.brand')}</div>
        <h2>{t('login.tagline')}</h2>
        <ul className={s.loginPoints}>
          <li><span aria-hidden><Icon name="file" size={16} /></span>{t('login.point1')}</li>
          <li><span aria-hidden><Icon name="alert" size={16} /></span>{t('login.point2')}</li>
          <li><span aria-hidden><Icon name="play" size={16} /></span>{t('login.point3')}</li>
        </ul>
      </aside>
      <main className={s.loginMain}>
        <div className="row"><span className="spacer" /><LanguageToggle /></div>
        <form className={s.loginForm} onSubmit={submit}>
          <div className="stack" style={{ gap: 6 }}>
            <h1>{t('login.title')}</h1>
            <p className="muted">{t('login.demoNote')}</p>
          </div>
          <label className="field">{t('login.email')}
            <input className="input" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <label className="field">{t('login.password')}
            <input className="input" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          {err && <div className="banner banner-bad" role="alert">{err}</div>}
          <button className="btn btn-primary btn-lg" disabled={busy}>{busy && <span className="spinner" aria-hidden />}{t('login.submit')}</button>
          <span className="demo-tag" style={{ alignSelf: 'center' }}>{t('app.fictional')}</span>
        </form>
      </main>
    </div>
  )
}
