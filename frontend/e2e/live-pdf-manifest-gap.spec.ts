import { expect, test } from '@playwright/test'
import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'

const enabled = process.env.LIVE_PENTEST === '1'
const frontendOrigin = process.env.PENTEST_FRONTEND_ORIGIN ?? 'https://pl.tuanpq.com'
const apiOrigin = process.env.PENTEST_API_ORIGIN ?? 'https://apipl.tuanpq.com'
const pdfOrigin = process.env.PENTEST_PDF_ORIGIN ?? 'https://pdf.tuanpq.com'
const outputDir = resolve(process.env.PENTEST_OUTPUT_DIR ?? '.tmp/pdf-manifest-gap')
const samplePath = resolve('../reports/final-acceptance/E4/baseline-pdf-inventory-v1/document-samples.jsonl')
const sampleSha = 'db31dd087f3968ab6cf79d047d577ccc1e1c5a8b937b316180c7bbf3c637164f'
const documentIds = new Set([
  'TT-13-2025-BCA-P1', 'TT-13-2025-BCA-P2', '08-VBHN-BTC-2023',
  'TT-11-2024-BGTVT', 'TT-238-2016-TT-BTC', 'TT-40-2025-BXD', 'TT-55-2022-TT-BTC',
])

type Sample = { doc_id: string; citationIds: string[]; corpus_page_start: number }
type Row = { doc_id: string; citation_id: string; page: number; passed: boolean; error?: string; iframe_src?: string; evidence_length?: number }

async function samples(): Promise<Sample[]> {
  const bytes = await readFile(samplePath)
  expect(createHash('sha256').update(bytes).digest('hex')).toBe(sampleSha)
  const all = bytes.toString('utf8').split(/\r?\n/).filter(Boolean).map(line => JSON.parse(line) as Sample)
  expect(all).toHaveLength(20)
  const selected = all.filter(row => documentIds.has(row.doc_id))
  expect(selected).toHaveLength(7)
  expect(new Set(selected.map(row => row.doc_id)).size).toBe(7)
  return selected
}

test.describe('seven formerly missing citation PDF mappings', () => {
  test.skip(!enabled, 'Set LIVE_PENTEST=1 after the reviewed resolver mapping rollout')

  for (const mode of ['desktop', 'mobile'] as const) {
    test(`${mode}: resolves the exact original seven IDs and displays source pages/evidence`, async ({ browser, request }) => {
      test.setTimeout(5 * 60_000)
      const selected = await samples()
      const resolved = await request.post(`${apiOrigin}/v1/citations/resolve`, {
        data: { citation_ids: selected.flatMap(row => row.citationIds) },
      })
      expect(resolved.status()).toBe(200)
      const payload = await resolved.json() as { citations: Array<{ id: string; doc_id: string; page_start: number; pdf_url: string | null; pdf_page_url: string | null }>; missing: string[] }
      expect(payload.missing).toEqual([])
      expect(payload.citations).toHaveLength(7)
      const details = new Map(payload.citations.map(row => [row.id, row]))
      const context = await browser.newContext(mode === 'desktop'
        ? { viewport: { width: 1440, height: 900 } }
        : { viewport: { width: 390, height: 844 }, isMobile: true })
      const page = await context.newPage()
      const rows: Row[] = []
      await mkdir(outputDir, { recursive: true })
      // Create-only report target: never overwrite a previous acceptance result.
      const reportPath = resolve(outputDir, `pdf-manifest-gap-${mode}.json`)
      const reportHandle = await import('node:fs/promises').then(fs => fs.open(reportPath, 'wx'))
      await reportHandle.close()
      try {
        for (const sample of selected) {
          const citationId = sample.citationIds[0]
          const row: Row = { doc_id: sample.doc_id, citation_id: citationId, page: sample.corpus_page_start, passed: false }
          try {
            const detail = details.get(citationId)
            expect(detail).toBeTruthy()
            expect(detail!.doc_id).toBe(sample.doc_id)
            expect(detail!.page_start).toBe(sample.corpus_page_start)
            expect(detail!.pdf_url).toBeTruthy()
            expect(detail!.pdf_page_url).toBe(`${detail!.pdf_url}#page=${sample.corpus_page_start}`)
            const navigation = await page.goto(`${frontendOrigin}/viewer?citation=${encodeURIComponent(citationId)}`, {
              waitUntil: 'domcontentloaded', timeout: 30_000,
            })
            expect(navigation?.status()).toBe(200)
            await expect(page.locator('.pdf-viewer-title small')).toContainText(`trang ${sample.corpus_page_start}`, { timeout: 20_000 })
            await expect(page.locator('.pdf-viewer-message[role=alert]')).toHaveCount(0)
            const evidence = page.locator('.pdf-evidence-card mark')
            await expect(evidence).toBeVisible()
            row.evidence_length = (await evidence.innerText()).trim().length
            expect(row.evidence_length).toBeGreaterThan(20)
            const iframe = page.locator('.pdf-native-frame iframe')
            await expect(iframe).toBeVisible()
            row.iframe_src = (await iframe.getAttribute('src')) ?? undefined
            const iframeUrl = new URL(row.iframe_src!)
            expect(iframeUrl.origin).toBe(pdfOrigin)
            expect(iframeUrl.hash).toBe(`#page=${sample.corpus_page_start}`)
            expect(`${iframeUrl.origin}${iframeUrl.pathname}`).toBe(detail!.pdf_url)
            const originalLink = page.locator('.pdf-viewer-original')
            await expect(originalLink).toHaveAttribute('target', '_blank')
            await expect(originalLink).toHaveAttribute('href', row.iframe_src!)
            const source = await request.get(detail!.pdf_url!, { headers: { Range: 'bytes=0-127', Origin: frontendOrigin } })
            expect(source.status()).toBe(206)
            expect(source.headers()['content-type']).toContain('application/pdf')
            expect(source.headers()['content-disposition'] ?? '').not.toContain('attachment')
            expect((await source.body()).subarray(0, 5).toString()).toBe('%PDF-')
            if (mode === 'mobile') {
              const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
              expect(overflow).toBeLessThanOrEqual(1)
            }
            // Native PDF plugins may paint after the surrounding app is ready.
            // Capture is evidence only; a visible iframe is not rendered-page proof.
            await page.waitForTimeout(Number(process.env.PENTEST_PDF_PAINT_WAIT_MS ?? '1500'))
            await page.screenshot({ path: resolve(outputDir, `${mode}-${sample.doc_id}.png`), fullPage: true })
            row.passed = true
          } catch (error) {
            row.error = error instanceof Error ? error.message : String(error)
          }
          rows.push(row)
          await page.waitForTimeout(150)
        }
      } finally {
        await context.close()
        await writeFile(reportPath, `${JSON.stringify({ mode, checked_at: new Date().toISOString(), sample_sha256: sampleSha,
          frontendOrigin, apiOrigin, pdfOrigin, total: rows.length, passed: rows.filter(row => row.passed).length,
          model_calls: 0, scope: 'Viewer route/source page/evidence/iframe/blank-target regression; not native-PDF text visual alignment or legal correctness.', rows }, null, 2)}\n`, 'utf8')
      }
      expect(rows.filter(row => row.passed), rows.filter(row => !row.passed).map(row => `${row.doc_id}: ${row.error}`).join('\n')).toHaveLength(7)
    })
  }
})
