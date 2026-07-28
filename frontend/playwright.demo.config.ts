import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  testMatch: 'demo-route-smoke.spec.ts',
  use: {
    baseURL: 'http://127.0.0.1:5174',
  },
  webServer: {
    command: 'npm run dev -- --host 127.0.0.1 --port 5174',
    url: 'http://127.0.0.1:5174',
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      VITE_TRAFFIC_RAG_APP_MODE: 'demo_ip',
      VITE_TRAFFIC_RAG_MOCK: 'true',
      VITE_GA4_ENABLED: 'false',
    },
  },
})
