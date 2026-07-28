import { afterEach, expect, it, vi } from 'vitest'

afterEach(() => {
  vi.unstubAllEnvs()
  vi.resetModules()
})

it('enables the public demo only for the explicit demo_ip build profile', async () => {
  vi.stubEnv('VITE_TRAFFIC_RAG_APP_MODE', 'demo_ip')
  vi.resetModules()
  await expect(import('./runtimeMode')).resolves.toMatchObject({
    APP_MODE: 'demo_ip',
    PUBLIC_DEMO: true,
  })

  vi.stubEnv('VITE_TRAFFIC_RAG_APP_MODE', 'production')
  vi.resetModules()
  await expect(import('./runtimeMode')).resolves.toMatchObject({
    APP_MODE: 'production',
    PUBLIC_DEMO: false,
  })
})
