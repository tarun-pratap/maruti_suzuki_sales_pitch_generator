import { defineConfig, devices } from '@playwright/test'

// Runs against the local dev servers (scripts/dev.ps1): backend on :8000, Vite on :5173, seeded demo data.
const AUTH = 'e2e/.auth/dse.json'

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  retries: 0,
  reporter: [['list']],
  use: { baseURL: process.env.E2E_BASE_URL ?? 'http://127.0.0.1:5173', trace: 'retain-on-failure' },
  projects: [
    { name: 'setup', testMatch: /auth\.setup\.ts/ },
    { name: 'tablet-landscape', dependencies: ['setup'], use: { ...devices['Desktop Edge'], channel: undefined, viewport: { width: 1024, height: 768 }, storageState: AUTH } },
    { name: 'tablet-portrait', dependencies: ['setup'], use: { ...devices['Desktop Edge'], channel: undefined, viewport: { width: 768, height: 1024 }, storageState: AUTH } },
    { name: 'phone', dependencies: ['setup'], use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, storageState: AUTH } },
  ],
})
