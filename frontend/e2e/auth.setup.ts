import { expect, test as setup } from '@playwright/test'

// One sign-in for the whole run (the login endpoint is rate-limited per IP, by design).
setup('sign in as demo DSE', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill('dse@demo.local')
  await page.getByLabel('Password').fill(process.env.DEMO_PASSWORD ?? 'TrueValue-demo-2026')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
  await page.context().storageState({ path: 'e2e/.auth/dse.json' })
})
