import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, post } from '../api/client'

export type RunResult = { run_id: number; outcome: string; detail: Record<string, unknown> }
export type PitchBody = {
  vehicle_id: number
  intent: 'generate' | 'objection' | 'edit' | 'language' | 'fact_challenge'
  locale: string
  expected_pref_revision?: number
  text?: string
  chip?: string
  fact_key?: string
  instruction?: string
}

/**
 * Starts a graph run and follows its progress over SSE. Only the latest run may report back:
 * starting another run (or unmounting) closes the old stream and its late result is dropped.
 */
export function usePitchRun(visitId: number, onDone: (r: RunResult) => void) {
  const [running, setRunning] = useState(false)
  const [nodes, setNodes] = useState<string[]>([])
  const [error, setError] = useState<ApiError | null>(null)
  const seq = useRef(0)
  const es = useRef<EventSource | null>(null)
  const doneRef = useRef(onDone)
  useEffect(() => { doneRef.current = onDone }, [onDone])

  const close = () => { es.current?.close(); es.current = null }
  useEffect(() => () => { seq.current++; close() }, [])

  const start = useCallback(async (body: PitchBody) => {
    const my = ++seq.current
    close()
    setError(null)
    setNodes([])
    setRunning(true)
    let runId: number
    try {
      runId = (await post<{ run_id: number }>(`/visits/${visitId}/pitches`, body)).run_id
    } catch (e) {
      if (my === seq.current) { setRunning(false); setError(e instanceof ApiError ? e : new ApiError(0, 'network', String(e))) }
      return
    }
    if (my !== seq.current) return
    const src = new EventSource(`/api/v1/pitch-runs/${runId}/events`)
    es.current = src
    src.addEventListener('progress', (ev) => {
      if (my !== seq.current) return
      const d = JSON.parse((ev as MessageEvent).data) as { node: string; status: string }
      if (d.status === 'start') setNodes((n) => (n.includes(d.node) ? n : [...n, d.node]))
    })
    src.addEventListener('done', (ev) => {
      src.close()
      if (my !== seq.current) return
      const d = JSON.parse((ev as MessageEvent).data) as RunResult
      setRunning(false)
      doneRef.current({ run_id: runId, outcome: d.outcome, detail: d.detail ?? {} })
    })
    src.onerror = () => {
      // The stream dropped (server restart). Report it honestly rather than pretending success.
      if (my !== seq.current || src.readyState !== EventSource.CLOSED) return
      setRunning(false)
      setError(new ApiError(0, 'stream_lost', 'Lost contact with the server.'))
    }
  }, [visitId])

  const cancel = useCallback(() => { seq.current++; close(); setRunning(false) }, [])
  return { start, cancel, running, nodes, error }
}
