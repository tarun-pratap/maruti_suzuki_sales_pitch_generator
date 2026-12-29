// Push-to-talk dictation via the browser's speech recognition (cloud-processed by the browser vendor in
// Edge/Chrome — the UI shows a privacy notice). Never records continuously; the DSE confirms the transcript.
import { useCallback, useRef, useState } from 'react'
import type { Locale } from '../i18n'

type Rec = {
  lang: string; interimResults: boolean; continuous: boolean
  onresult: ((e: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null
  onend: (() => void) | null; onerror: ((e: { error: string }) => void) | null
  start(): void; stop(): void; abort(): void
}

function ctor(): (new () => Rec) | null {
  const w = window as unknown as Record<string, unknown>
  return (w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null) as (new () => Rec) | null
}

export const dictationSupported = () => typeof window !== 'undefined' && ctor() !== null

export function useDictation(locale: Locale) {
  const [listening, setListening] = useState(false)
  const [transcript, setTranscript] = useState('')
  const [error, setError] = useState<string | null>(null)
  const rec = useRef<Rec | null>(null)

  const start = useCallback(() => {
    const C = ctor()
    if (!C) { setError('unsupported'); return }
    const r = new C()
    r.lang = locale
    r.interimResults = true
    r.continuous = true
    let finalText = ''
    r.onresult = (e) => {
      let interim = ''
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const res = e.results[i]
        if (res.isFinal) finalText += res[0].transcript + ' '
        else interim += res[0].transcript
      }
      setTranscript((finalText + interim).trim())
    }
    r.onerror = (e) => { setError(e.error); setListening(false) }
    r.onend = () => setListening(false)
    rec.current = r
    setError(null)
    setTranscript('')
    r.start()
    setListening(true)
  }, [locale])

  const stop = useCallback(() => { rec.current?.stop() }, [])
  return { listening, transcript, setTranscript, error, start, stop, supported: dictationSupported() }
}
