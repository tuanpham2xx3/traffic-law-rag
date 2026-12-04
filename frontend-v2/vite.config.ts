import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    allowedHosts: ['local-hoidapgiaothong.pqt69.site'],
  },
  preview: {
    allowedHosts: ['local-hoidapgiaothong.pqt69.site'],
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('@supabase/supabase-js') || id.includes('@supabase')) {
            return 'supabase'
          }
          return undefined
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    // Full-suite jsdom workers contend while importing/rendering App; the two
    // route integration cases complete in ~2.7s alone but can exceed Vitest's
    // 5s default under parallel load. Keep a bounded ceiling without changing
    // production timing behaviour.
    testTimeout: 10_000,
    env: {
      VITE_TRAFFIC_RAG_MOCK: 'false',
      VITE_DEV_AUTH_BYPASS: 'false',
    },
    exclude: ['e2e/**', 'node_modules/**', 'dist/**'],
  },
})
