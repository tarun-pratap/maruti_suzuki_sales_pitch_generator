import { afterEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { StaffPresentationPage } from './StaffPresentationPage'
import { presentView, staffView } from '../test/pitchFixture'

const me = { user_id: 1, email: 'dse@demo.local', display_name: 'Asha', ui_locale: 'en-IN', ai_configured: false, dealers: [{ dealer_id: 1, name: 'Noida', roles: ['dse'] }] }
const visit = { visit_id: 7, status: 'open', outcome: null, locale: 'en-IN', pref_revision: 2, needs: { language: 'en-IN' }, current_vehicle_id: staffView.vehicle_id, needs_history: [], events: [] }
const calls: string[] = []

function mockFetch() {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    calls.push(url)
    const body = url.includes('/me') ? me : url.includes('/presentation') ? (url.includes('mode=present') ? presentView : staffView)
      : url.includes('/revisions') ? { revisions: [] } : url.includes('/visits/7') ? visit : {}
    return new Response(JSON.stringify(body), { status: 200, headers: { 'content-type': 'application/json' } })
  }))
}

afterEach(() => { vi.unstubAllGlobals(); calls.length = 0 })

describe('Staff presentation page', () => {
  it('never starts an AI run on its own: generation waits for the Generate pitch button', async () => {
    mockFetch()
    me.ai_configured = true
    try {
      render(
        <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
          <MemoryRouter initialEntries={[`/visits/7/cars/${staffView.vehicle_id}`]}>
            <Routes><Route path="/visits/:visitId/cars/:vehicleId" element={<StaffPresentationPage />} /></Routes>
          </MemoryRouter>
        </QueryClientProvider>,
      )
      await screen.findByRole('button', { name: 'Generate pitch' })
      await new Promise((r) => setTimeout(r, 50))
      expect(calls.some((u) => u.includes('/pitches'))).toBe(false)
    } finally { me.ai_configured = false }
  })

  it('Present mode unmounts the DSE panel and asks the server for the customer projection', async () => {
    mockFetch()
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MemoryRouter initialEntries={[`/visits/7/cars/${staffView.vehicle_id}`]}>
          <Routes><Route path="/visits/:visitId/cars/:vehicleId" element={<StaffPresentationPage />} /></Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'DSE tools' }))
    expect(screen.getByRole('complementary', { name: 'DSE panel' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Present' }))
    await waitFor(() => expect(calls.some((u) => u.includes('mode=present'))).toBe(true))
    await screen.findByRole('button', { name: 'Exit presentation' })
    expect(screen.queryByRole('complementary')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'DSE tools' })).not.toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/Private cues|Report a factual issue|AI pitch is not configured/)
  })
})
