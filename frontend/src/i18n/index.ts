import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import en from './en'
import hi from './hi'

export type Locale = 'en-IN' | 'hi-IN'
export const LOCALES: Locale[] = ['en-IN', 'hi-IN']

const stored = (typeof localStorage !== 'undefined' && localStorage.getItem('tv_ui_locale')) as Locale | null

void i18n.use(initReactI18next).init({
  resources: { 'en-IN': { translation: en }, 'hi-IN': { translation: hi } },
  lng: stored ?? 'en-IN',
  fallbackLng: false, // never show English silently inside Hindi
  interpolation: { escapeValue: false },
  returnNull: false,
})

export function setUiLocale(l: Locale) {
  localStorage.setItem('tv_ui_locale', l)
  void i18n.changeLanguage(l)
  document.documentElement.lang = l.startsWith('hi') ? 'hi' : 'en'
}
document.documentElement.lang = (stored ?? 'en-IN').startsWith('hi') ? 'hi' : 'en'

export default i18n
