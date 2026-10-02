import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

describe('Vercel security headers', () => {
  it('prevents content type sniffing on every route', () => {
    const config = JSON.parse(readFileSync(resolve(process.cwd(), 'vercel.json'), 'utf8'))
    const globalHeaders = config.headers.find((entry: { source: string }) => entry.source === '/(.*)')?.headers ?? []
    const headers = Object.fromEntries(globalHeaders.map((entry: { key: string; value: string }) => [entry.key.toLowerCase(), entry.value]))

    expect(headers['x-content-type-options']).toBe('nosniff')
  })
})
