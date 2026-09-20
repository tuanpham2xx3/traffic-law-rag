import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'https://pl.tuanpq.com/'

test('verified citation resolves to the original PDF at its cited page', async ({ page }) => {
  test.setTimeout(60_000)
  await page.goto(new URL('/chat', baseUrl).toString(), { waitUntil: 'domcontentloaded' })
  await expect.poll(async () => (await page.context().cookies()).some((cookie) => cookie.name === '__Host-traffic_rag_session')).toBe(true)
  const citation = await page.evaluate(async () => {
    const id = 'ND-168-2024::dieu_7::0150'
    const response = await fetch(`https://apipl.tuanpq.com/v1/citations/${encodeURIComponent(id)}`, {
      method: 'GET',
      credentials: 'include',
    })
    if (!response.ok) throw new Error(`citation resolve failed: ${response.status} ${await response.text()}`)
    return await response.json() as { source_url: string; page_start: number }
  })

  expect(citation.source_url).toMatch(/^\/v1\/documents\/ND-168-2024\/pdf#page=\d+$/)
  expect(citation.page_start).toBeGreaterThan(0)
  const pdfUrl = new URL(citation.source_url, 'https://apipl.tuanpq.com').toString()
  const response = await page.request.get(pdfUrl.split('#')[0])
  expect(response.ok()).toBe(true)
  expect(response.headers()['content-type']).toContain('application/pdf')
  expect(pdfUrl).toContain(`#page=${citation.page_start}`)
})
