import { expect, test } from '@playwright/test'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'

const enabled = process.env.LIVE_PENTEST === '1'
const frontendOrigin = process.env.PENTEST_FRONTEND_ORIGIN ?? 'https://pl.tuanpq.com'
const apiOrigin = process.env.PENTEST_API_ORIGIN ?? 'https://apipl.tuanpq.com'
const pdfOrigin = process.env.PENTEST_PDF_ORIGIN ?? 'https://pdf.tuanpq.com'
const outputDir = resolve(process.env.PENTEST_OUTPUT_DIR ?? '.tmp/citation-viewer')

type ViewerCase = { id: string; doc_id: string; page: number }
type ViewerRow = ViewerCase & {
  status: 'passed' | 'failed'
  resolvedPage?: number
  pdfUrl?: string
  evidenceLength?: number
  pdfStatus?: number
  elapsedMs: number
  error?: string
}

test.describe('production citation viewer', () => {
  test.skip(!enabled, 'Set LIVE_PENTEST=1 to exercise production')

  test('validates 20 reviewed citations end to end', async ({ browser, request }) => {
    test.setTimeout(8 * 60_000)
    await mkdir(outputDir, { recursive: true })
    const fixture = JSON.parse(await readFile(resolve('e2e/fixtures/live-citation-viewer-cases.json'), 'utf8')) as { cases: ViewerCase[] }
    expect(fixture.cases).toHaveLength(20)
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
    const page = await context.newPage()
    const rows: ViewerRow[] = []

    for (const viewerCase of fixture.cases) {
      const startedAt = Date.now()
      const row: ViewerRow = { ...viewerCase, status: 'failed', elapsedMs: 0 }
      try {
        const viewerUrl = `${frontendOrigin}/viewer?citation=${encodeURIComponent(viewerCase.id)}`
        const response = await page.goto(viewerUrl, { waitUntil: 'domcontentloaded', timeout: 30_000 })
        expect(response?.status()).toBe(200)
        await expect(page.locator('.pdf-viewer-title strong')).not.toHaveText('Nguồn trích dẫn', { timeout: 20_000 })
        await expect(page.locator('.pdf-viewer-title small')).toContainText(`trang ${viewerCase.page}`)
        await expect(page.locator('.pdf-evidence-card mark')).toBeVisible()
        const evidence = (await page.locator('.pdf-evidence-card mark').innerText()).trim()
        expect(evidence.length).toBeGreaterThan(20)
        const iframeSrc = await page.locator('.pdf-native-frame iframe').getAttribute('src')
        expect(iframeSrc).toBeTruthy()
        const pdfUrl = new URL(iframeSrc!, frontendOrigin)
        expect(pdfUrl.origin).toBe(pdfOrigin)
        expect(pdfUrl.hash).toBe(`#page=${viewerCase.page}`)
        const pdfResponse = await request.get(`${pdfUrl.origin}${pdfUrl.pathname}`, { headers: { Range: 'bytes=0-127' } })
        expect([200, 206]).toContain(pdfResponse.status())
        expect(pdfResponse.headers()['content-type']).toContain('application/pdf')
        expect(pdfResponse.headers()['content-disposition'] ?? '').not.toContain('attachment')
        row.status = 'passed'
        row.resolvedPage = viewerCase.page
        row.pdfUrl = iframeSrc!
        row.evidenceLength = evidence.length
        row.pdfStatus = pdfResponse.status()
      } catch (error) {
        row.error = error instanceof Error ? error.message : String(error)
      }
      row.elapsedMs = Date.now() - startedAt
      rows.push(row)
      await page.waitForTimeout(150)
    }

    await context.close()
    const passed = rows.filter((row) => row.status === 'passed').length
    const summary = {
      checkedAt: new Date().toISOString(),
      frontendOrigin,
      apiOrigin,
      pdfOrigin,
      total: rows.length,
      passed,
      failed: rows.length - passed,
      distinctDocuments: new Set(rows.map((row) => row.doc_id)).size,
      rows,
    }
    await writeFile(resolve(outputDir, 'citation-viewer-results.json'), `${JSON.stringify(summary, null, 2)}\n`, 'utf8')
    await writeFile(
      resolve(outputDir, 'citation-viewer-report.md'),
      `# Production citation viewer acceptance\n\n- Result: **${passed}/${rows.length} passed**\n- Documents: ${summary.distinctDocuments}\n- FE: ${frontendOrigin}\n- API: ${apiOrigin}\n- PDF: ${pdfOrigin}\n\n` +
        rows.map((row) => `- ${row.status === 'passed' ? 'PASS' : 'FAIL'} \`${row.id}\` — page ${row.page}${row.error ? ` — ${row.error.replace(/\s+/g, ' ')}` : ''}`).join('\n') + '\n',
      'utf8',
    )
    expect(passed, rows.filter((row) => row.status === 'failed').map((row) => `${row.id}: ${row.error}`).join('\n')).toBe(rows.length)
  })

  test('keeps the citation viewer usable on a phone viewport', async ({ browser }) => {
    test.setTimeout(90_000)
    const fixture = JSON.parse(await readFile(resolve('e2e/fixtures/live-citation-viewer-cases.json'), 'utf8')) as { cases: ViewerCase[] }
    const samples = [fixture.cases[0], fixture.cases[11], fixture.cases[19]]
    const context = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true })
    const page = await context.newPage()

    for (const viewerCase of samples) {
      await page.goto(`${frontendOrigin}/viewer?citation=${encodeURIComponent(viewerCase.id)}`, {
        waitUntil: 'domcontentloaded',
        timeout: 30_000,
      })
      await expect(page.locator('.pdf-viewer-title small')).toContainText(`trang ${viewerCase.page}`)
      await expect(page.locator('.pdf-evidence-card mark')).toBeVisible()
      await expect(page.locator('.pdf-native-frame iframe')).toBeVisible()
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      expect(overflow).toBeLessThanOrEqual(1)
    }

    await context.close()
  })
})
