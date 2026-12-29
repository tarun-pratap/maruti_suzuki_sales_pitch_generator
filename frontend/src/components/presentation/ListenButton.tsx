import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { Locale } from '../../i18n'
import { pickVoice, speak, stopSpeech, useVoices, type SpeakState } from '../../speech/tts'

// Plays the validated spoken opening with an installed voice of the same language. Stops on car,
// revision, visit or language change (stopKey). Never falls back to an English voice for Hindi.
export function ListenButton({ locale, text, stopKey }: { locale: Locale; text: string | null; stopKey: string }) {
  const { t } = useTranslation()
  const voices = useVoices()
  const [state, setState] = useState<SpeakState>('idle')
  const [msg, setMsg] = useState<string | null>(null)
  const choice = pickVoice(locale, voices)

  useEffect(() => () => { stopSpeech(); setState('idle') }, [stopKey])
  useEffect(() => { setMsg(null) }, [locale])

  if (!text) return null
  const onClick = () => {
    if (state === 'playing') { stopSpeech(); setState('idle'); return }
    if (!choice) { setMsg(t('speech.noVoice', { lang: locale.startsWith('hi') ? 'हिन्दी' : 'English' })); return }
    setMsg(choice.local ? t('speech.localVoice') : t('speech.cloudVoice'))
    speak(text, choice, setState)
  }
  return (
    <span className="row" style={{ gap: 6 }}>
      <button className="btn btn-sm" onClick={onClick} aria-pressed={state === 'playing'}>
        {state === 'playing' ? `■ ${t('present.stop')}` : `▶ ${t('present.listen')}`}
      </button>
      {msg && <span className="small muted" role="status" style={{ maxWidth: 260 }}>{msg}</span>}
    </span>
  )
}
