import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { PresentationView } from './Presentation'
import { presentView, staffView, withPitch } from '../../test/pitchFixture'
import type { Presentation } from '../../api/types'

const view = (data: Presentation, locale: 'en-IN' | 'hi-IN' = 'en-IN') =>
  render(<PresentationView data={data} locale={locale} onLocale={() => undefined} mode="present" />)

describe('PresentationView', () => {
  it('shows identity, the deterministic total and disclosures before the highlights', () => {
    view(presentView)
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('2023 Brezza VXi S-CNG')
    expect(screen.getAllByText('₹8,53,500').length).toBeGreaterThan(0)
    expect(screen.getByText(/CNG cylinder test record/)).toBeInTheDocument()
    expect(screen.getByText(/₹46,500 left on the same basis/)).toBeInTheDocument()
    // No pitch yet → verified records, clearly labelled as records.
    expect(screen.getByRole('heading', { name: 'Verified records' })).toBeInTheDocument()
  })

  it('never renders staff fields from a present-mode projection', () => {
    const { container } = view(presentView)
    expect('staff' in presentView).toBe(false)
    expect(container.textContent).not.toMatch(/Opening cue|Private cues|DSE panel|research/i)
  })

  it('carousel is manual: arrows and keyboard move one card, with a position indicator', () => {
    const { container } = view(withPitch(presentView))
    const region = container.querySelector<HTMLElement>('[aria-roledescription="carousel"]')!
    expect(within(region).getAllByRole('group')).toHaveLength(5)
    expect(region).toHaveAccessibleName('Why this car fits you')
    expect(within(region).getByText('1–1 / 5')).toBeInTheDocument()
    fireEvent.click(within(region).getByRole('button', { name: 'Next card' }))
    expect(within(region).getByText('2–2 / 5')).toBeInTheDocument()
    fireEvent.keyDown(screen.getByTestId('carousel-track'), { key: 'ArrowRight' })
    expect(within(region).getByText('3–3 / 5')).toBeInTheDocument()
    fireEvent.keyDown(screen.getByTestId('carousel-track'), { key: 'ArrowLeft' })
    expect(within(region).getByText('2–2 / 5')).toBeInTheDocument()
    expect(within(region).getByRole('button', { name: 'Previous card' })).toBeEnabled()
  })

  it('proof is expandable per card', () => {
    view(withPitch(presentView))
    const btn = screen.getAllByRole('button', { name: 'See the record' })[0]
    expect(btn).toHaveAttribute('aria-expanded', 'false')
    fireEvent.click(btn)
    expect(btn).toHaveAttribute('aria-expanded', 'true')
  })

  it('a firm-requirement mismatch hides the pitch and says why', () => {
    const fit = { ...staffView.fit!, status: 'mismatch' as const, hard_mismatches: [{ code: 'fuel_mismatch', params: { wanted: 'petrol', actual: 'cng' } }] }
    view({ ...withPitch(presentView), fit })
    expect(screen.getByText(/does not meet a firm requirement/)).toBeInTheDocument()
    expect(screen.queryByText('Test hook 1')).not.toBeInTheDocument()
  })

  it('customer labels follow the customer language, independent of the staff UI language', () => {
    view(presentView, 'hi-IN')
    expect(screen.getByText('ध्यान दें')).toBeInTheDocument()
    expect(screen.getAllByText('₹8,53,500').length).toBeGreaterThan(0)
  })
})
