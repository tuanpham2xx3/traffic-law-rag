import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  testMatch: 'public-demo-live.spec.ts',
  timeout: 60_000,
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'https://demo-hoidapgiaothong.pqt69.site',
  },
})
