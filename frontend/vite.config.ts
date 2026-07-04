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
    env: {
      VITE_TRAFFIC_RAG_MOCK: 'false',
      VITE_DEV_AUTH_BYPASS: 'false',
    },
    exclude: ['e2e/**', 'node_modules/**', 'dist/**'],
  },
})
