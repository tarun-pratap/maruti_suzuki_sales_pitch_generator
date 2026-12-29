import { expect, test, type Page } from '@playwright/test'

// Signed in once by auth.setup.ts (storage state); each test opens the app already authenticated.
async function login(page: Page) {
  await page.goto('/')
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
}

async function csrf(page: Page) {
  return (await page.context().cookies()).find((c) => c.name === 'tv_csrf')!.value
}

async function rahulVisit(page: Page) {
  const h = { 'x-csrf-token': await csrf(page) }
  const vid = (await (await page.request.post('/api/v1/visits', { data: {}, headers: h })).json()).visit_id as number
  await page.request.patch(`/api/v1/visits/${vid}/needs`, { headers: h, data: { expected_revision: 1, needs: {
    model: 'Brezza', budget_inr: 900000, budget_basis: 'before_insurance', fuel: 'cng', fuel_strength: 'prefer',
    priority: 'family_space', uses: ['daily_commute', 'weekend_family_luggage'], daily_km: 50 } } })
  const vs = (await (await page.request.get('/api/v1/vehicles')).json()).vehicles as { vehicle_id: number; stock_id: string }[]
  return { vid, tv1: vs.find((v) => v.stock_id === 'TV-001')!.vehicle_id, tv2: vs.find((v) => v.stock_id === 'TV-002')!.vehicle_id, h }
}

const noOverflow = async (page: Page) =>
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)

test('TV-001 presentation: price, disclosures in view, no overflow, Present mode has no staff DOM', async ({ page }) => {
  await login(page)
  const { vid, tv1 } = await rahulVisit(page)
  await page.goto(`/visits/${vid}/cars/${tv1}`)
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/Brezza VXi S-CNG/)
  await expect(page.getByText('₹8,53,500').first()).toBeVisible()
  await expect(page.getByText('₹46,500 left on the same basis')).toBeVisible()
  // The key warning is on the first screen of a landscape tablet.
  const notice = page.getByText(/CNG cylinder test record/).first()
  await expect(notice).toBeVisible()
  if ((page.viewportSize()?.width ?? 0) >= 1024) expect((await notice.boundingBox())!.y).toBeLessThan(768)
  await noOverflow(page)
  await page.getByRole('button', { name: 'Present', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Exit presentation' })).toBeVisible()
  await expect(page.locator('aside')).toHaveCount(0)
  await expect(page.getByText(/DSE tools|Private cues|Opening cue/)).toHaveCount(0)
  await page.getByRole('button', { name: 'हिन्दी' }).click()
  await expect(page.getByText('ध्यान दें')).toBeVisible()
  await expect(page.getByText('₹8,53,500').first()).toBeVisible()
  await noOverflow(page)
})

test('CNG made mandatory: petrol TV-002 shows a plain mismatch and is not promoted', async ({ page }) => {
  await login(page)
  const { vid, tv2, h } = await rahulVisit(page)
  await page.request.patch(`/api/v1/visits/${vid}/needs`, { headers: h, data: { expected_revision: 2, needs: {
    model: 'Brezza', budget_inr: 900000, budget_basis: 'before_insurance', fuel: 'cng', fuel_strength: 'must' } } })
  await page.goto(`/visits/${vid}/cars/${tv2}`)
  await expect(page.getByText(/does not meet a firm requirement/)).toBeVisible()
  await expect(page.getByText('Fuel does not match')).toBeVisible()
  await page.goto(`/visits/${vid}/matches`)
  await expect(page.getByRole('heading', { name: 'Best matches' })).toBeVisible()
  await expect(page.locator('article', { hasText: 'TV-002' })).toHaveCount(0)
})

test('anonymous QR page: public projection, no staff chrome, no overflow', async ({ page, browser }) => {
  await login(page)
  const labels = (await (await page.request.get('/api/v1/qr-labels')).json()).labels as { url: string; stock_ref: string }[]
  expect(new Set(labels.map((l) => l.url)).size).toBe(labels.length)
  const tok = labels.find((l) => l.stock_ref === 'TV-001')!.url.split('/c/')[1]
  const anon = await browser.newContext({ viewport: page.viewportSize()! })
  const p = await anon.newPage()
  await p.goto(`/c/${tok}`)
  await expect(p.getByRole('heading', { level: 1 })).toHaveText(/Brezza/)
  await expect(p.getByText(/Sign out|DSE tools|Present/)).toHaveCount(0)
  await noOverflow(p)
  await anon.close()
})

test('QR label sheet lists eight units with codes', async ({ page }) => {
  await login(page)
  await page.goto('/qr')
  await expect(page.locator('.qr-label')).toHaveCount(8)
  await expect(page.locator('.qr-label svg')).toHaveCount(8)
})
