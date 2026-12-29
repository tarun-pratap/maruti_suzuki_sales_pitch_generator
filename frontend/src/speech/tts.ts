// Browser speech synthesis. Picks an installed voice that matches the locale's language; never substitutes
// an English voice for Hindi. Speech text comes from the backend (numbers already normalised for speech).
import { useEffect, useState } from 'react'
import type { Locale } from '../i18n'

export type VoiceChoice = { voice: SpeechSynthesisVoice; local: boolean }

const synth = (): SpeechSynthesis | null => (typeof window !== 'undefined' && 'speechSynthesis' in window ? window.speechSynthesis : null)

export function pickVoice(locale: Locale, voices: SpeechSynthesisVoice[]): VoiceChoice | null {
  const lang = locale.slice(0, 2)
  const same = voices.filter((v) => v.lang.toLowerCase().replace('_', '-').startsWith(lang))
  if (!same.length) return null
  const exact = same.filter((v) => v.lang.toLowerCase().replace('_', '-') === locale.toLowerCase())
  const pool = exact.length ? exact : lang === 'en' ? same : []
  if (!pool.length) return null
  const best = pool.find((v) => v.localService) ?? pool[0]
  return { voice: best, local: best.localService }
}

export function useVoices(): SpeechSynthesisVoice[] {
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>(() => synth()?.getVoices() ?? [])
  useEffect(() => {
    const s = synth()
    if (!s) return
    const update = () => setVoices(s.getVoices())
    update()
    s.addEventListener('voiceschanged', update)
    return () => s.removeEventListener('voiceschanged', update)
  }, [])
  return voices
}

export type SpeakState = 'idle' | 'playing'

export function speak(text: string, choice: VoiceChoice, onState: (s: SpeakState) => void): void {
  const s = synth()
  if (!s) return
  s.cancel()
  // Split into sentences: long utterances are cut off by some engines.
  const parts = text.split(/(?<=[.!?।])\s+/).filter(Boolean)
  parts.forEach((p, i) => {
    const u = new SpeechSynthesisUtterance(p)
    u.voice = choice.voice
    u.lang = choice.voice.lang
    u.rate = 0.95
    if (i === 0) u.onstart = () => onState('playing')
    if (i === parts.length - 1) { u.onend = () => onState('idle'); u.onerror = () => onState('idle') }
    s.speak(u)
  })
}

export function stopSpeech(): void {
  synth()?.cancel()
}
