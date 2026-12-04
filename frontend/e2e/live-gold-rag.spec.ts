import { test, type Response } from '@playwright/test'
import { appendFile, mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { selectRequestedGoldCases } from './support/goldSelection'

const enabled = process.env.LIVE_PENTEST === '1'
const targetUrl = process.env.PENTEST_BASE_URL ?? 'https://hoidapgiaothong.pqt69.site/chat'
const apiOrigin = process.env.PENTEST_API_ORIGIN ?? 'https://apihoidapgiaothong.pqt69.site'
const outputDir = resolve(process.env.PENTEST_OUTPUT_DIR ?? '.tmp/playwright-gold')
const fixturePath = resolve(process.env.PENTEST_GOLD_FIXTURE ?? 'e2e/fixtures/live-gold-cases.json')
const terminal = new Set(['completed', 'refused', 'failed', 'expired', 'cancelled', 'rejected'])
const caseDelayMs = Math.max(0, Number(process.env.PENTEST_CASE_DELAY_MS ?? 4500))
const askRetryLimit = Math.max(1, Number(process.env.PENTEST_ASK_RETRY_LIMIT ?? 3))
const selectedCaseIds = new Set(
  (process.env.PENTEST_CASE_IDS ?? '')
    .split(',')
    .map(value => value.trim())
    .filter(Boolean),
)

test.describe('live Gold RAG through deployed FE', () => {
  test.skip(!enabled, 'Set LIVE_PENTEST=1 to exercise the deployed system')
  test.describe.configure({ mode: 'serial' })

  test('runs the selected approved Gold fixture sequentially', async ({ browser }) => {
    // The expanded approved fixture contains 90 cases. Keep one uninterrupted
    // artifact instead of timing out at the pinned sample's old 16-minute cap.
    test.setTimeout(45 * 60_000)
    await mkdir(resolve(outputDir, 'screenshots'), { recursive: true })
    await mkdir(resolve(outputDir, 'traces'), { recursive: true })
    const resultsPath = resolve(outputDir, 'gold-results.jsonl')
    await writeFile(resultsPath, '', 'utf8')
    const fixture = JSON.parse(await readFile(fixturePath, 'utf8'))

    const selectedCases = selectRequestedGoldCases(fixture.cases, selectedCaseIds)

    for (const goldCase of selectedCases) {
      const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
      const page = await context.newPage()
      const consoleErrors: string[] = []
      const failedRequests: Array<{ url: string; error: string }> = []
      page.on('console', message => {
        if (message.type() === 'error') consoleErrors.push(message.text().slice(0, 500))
      })
      page.on('requestfailed', request => {
        if (request.url().startsWith(apiOrigin)) {
          failedRequests.push({ url: new URL(request.url()).pathname, error: request.failure()?.errorText ?? 'unknown' })
        }
      })
      await context.tracing.start({ screenshots: true, snapshots: true })
      const startedAt = Date.now()
      const row: Record<string, unknown> = {
        caseId: goldCase.id,
        split: goldCase.split,
        reasoningType: goldCase.reasoning_type,
        answerable: goldCase.answerable,
      }

      try {
        const navigation = await page.goto(targetUrl, { waitUntil: 'domcontentloaded', timeout: 30_000 })
        row.navigationStatus = navigation?.status() ?? null
        const composer = page.locator('#composer')
        await composer.waitFor({ state: 'visible', timeout: 20_000 })
        await page.waitForFunction(() => {
          const node = document.querySelector('#composer')
          return node instanceof HTMLTextAreaElement && !node.disabled
        }, undefined, { timeout: 25_000 })
        // The composer becomes visible before the guest session/plans bootstrap
        // finishes. Give those requests a short settling window so the first
        // submit is not dropped by the FE state machine.
        await page.waitForTimeout(1_500)

        let askResponse: Response | null = null
        let askTimeoutRetries = 0
        for (let attempt = 1; attempt <= askRetryLimit; attempt += 1) {
          const askPromise = page.waitForResponse(
            response => response.url() === `${apiOrigin}/v1/ask` && response.request().method() === 'POST',
            { timeout: 30_000 },
          )
          await composer.fill(goldCase.question)
          await composer.press('Enter')
          try {
            askResponse = await askPromise
          } catch (error) {
            if (attempt >= askRetryLimit || !(error instanceof Error) || error.name !== 'TimeoutError') throw error
            askTimeoutRetries += 1
            await page.waitForTimeout(Math.max(caseDelayMs, attempt * 5_000))
            await page.waitForFunction(() => {
              const node = document.querySelector('#composer')
              return node instanceof HTMLTextAreaElement && !node.disabled
            }, undefined, { timeout: 25_000 })
            continue
          }
          if (askResponse.status() !== 429 && askResponse.status() !== 503) break
          const retryAfter = Number(askResponse.headers()['retry-after'] ?? 0)
          const backoffMs = Math.max(caseDelayMs, retryAfter > 0 ? retryAfter * 1000 : attempt * 5000)
          await page.waitForTimeout(backoffMs)
          await page.waitForFunction(() => {
            const node = document.querySelector('#composer')
            return node instanceof HTMLTextAreaElement && !node.disabled
          }, undefined, { timeout: 25_000 })
        }
        if (!askResponse) throw new Error('ask did not produce a response')
        row.askTimeoutRetries = askTimeoutRetries
        row.acceptedStatus = askResponse.status()
        row.initialResponseMs = Date.now() - startedAt
        const accepted = await askResponse.json().catch(() => ({}))
        const requestId = typeof accepted.request_id === 'string' ? accepted.request_id : ''
        if (!requestId) throw new Error(`ask did not return request_id (${askResponse.status()})`)

        let payload: Record<string, any> = {}
        let statusPollCount = 0
        const deadline = Date.now() + 55_000
        while (Date.now() < deadline) {
          const probe = await page.evaluate(async ({ api, id }) => {
            const response = await fetch(`${api}/v1/requests/${encodeURIComponent(id)}`, { credentials: 'include' })
            return { status: response.status, body: await response.json().catch(() => ({})) }
          }, { api: apiOrigin, id: requestId })
          statusPollCount += 1
          if (probe.status >= 500) row.failureLayer = 'api'
          payload = probe.body
          if (terminal.has(String(payload.status)) || payload.status === 'clarification_pending') break
          await page.waitForTimeout(500)
        }

        const result = payload.result && typeof payload.result === 'object' ? payload.result : {}
        const normalized = { ...payload, ...result }
        row.status = payload.status ?? normalized.status ?? 'timeout'
        row.stage = normalized.stage ?? null
        row.answer = typeof normalized.answer === 'string' ? normalized.answer : ''
        row.statusPollCount = statusPollCount
        row.terminalMs = Date.now() - startedAt
        row.clarificationReturned = payload.status === 'clarification_pending'
        // Retain only diagnostic fields, never session/provider credentials.
        row.runtimeDiagnostics = {
          errorClass: normalized.error?.class ?? normalized.error_class ?? null,
          errorSubclass: normalized.error?.subclass ?? normalized.error_subclass ?? null,
          failureStage: normalized.meta?.failure_stage ?? normalized.failure_stage ?? null,
          sourceVerdict: normalized.source_verdict ?? null,
          sourceIssueCodes: normalized.meta?.source_verification?.issue_codes ?? [],
          sourceMetrics: normalized.meta?.source_verification?.metrics ?? null,
          cacheHit: normalized.meta?.cache_hit ?? normalized.meta?.gemini?.cache_hit ?? null,
          providerAttempts: normalized.meta?.gemini?.provider_attempts ?? null,
          providerUsage: normalized.meta?.gemini?.usage ?? null,
          routeDecision: normalized.meta?.route_decision ?? normalized.route_decision ?? null,
          rf15: normalized.meta?.rf15 ?? null,
          rf15Multi: normalized.meta?.rf15_mi ?? null,
          retrievalDiagnostics: normalized.meta?.safe_retrieval_diagnostics ?? null,
          evidenceGate: normalized.meta?.evidence_gate ?? null,
        }

        const rawCitations = Array.isArray(normalized.citations) ? normalized.citations : []
        const citationIds = rawCitations
          .map((citation: any) => typeof citation === 'string' ? citation : citation?.id)
          .filter((id: unknown): id is string => typeof id === 'string' && Boolean(id))
        row.citationIds = [...new Set(citationIds)]
        const retrieved = normalized.meta?.retrieved_chunk_ids
        row.retrievedChunkIds = Array.isArray(retrieved) ? retrieved.filter((id: unknown) => typeof id === 'string') : []
        row.evidencePackObserved = Array.isArray(retrieved)
        row.outsideEvidencePackCitationIds = Array.isArray(retrieved)
          ? citationIds.filter(id => !retrieved.includes(id))
          : []

        const resolution = citationIds.length === 0 ? { status: 200, ids: [] } : await page.evaluate(async ({ api, ids }) => {
          const tabId = window.sessionStorage.getItem('traffic-rag-tab-id')?.trim()
          const response = await fetch(`${api}/v1/citations/resolve`, {
            method: 'POST',
            credentials: 'include',
            headers: {
              'content-type': 'application/json',
              ...(tabId ? { 'x-tab-id': tabId } : {}),
            },
            body: JSON.stringify({ citation_ids: ids }),
          })
          const body = await response.json().catch(() => ({}))
          return { status: response.status, ids: Array.isArray(body.citations) ? body.citations.map((item: any) => item.id) : [] }
        }, { api: apiOrigin, ids: citationIds })
        const resolved = new Set(resolution.ids.filter((id: unknown) => typeof id === 'string'))
        row.unresolvedCitationIds = resolution.status === 200 ? citationIds.filter(id => !resolved.has(id)) : citationIds

        // API terminal state may precede delivery of its SSE event to the FE.
        // Give completion a bounded window; keep genuine stuck controls visible.
        const uiSettlementStarted = Date.now()
        row.uiSettled = await page.waitForFunction(() => {
          const composerNode = document.querySelector('#composer')
          const composerForm = document.querySelector('form.composer')
          const stop = composerForm
            ? [...composerForm.querySelectorAll('button')].some(button =>
                /^Dừng$/i.test((button.getAttribute('aria-label') ?? button.textContent ?? '').trim()),
              )
            : false
          return composerNode instanceof HTMLTextAreaElement && !composerNode.disabled && !stop
        }, undefined, { timeout: 10_000 }).then(() => true).catch(() => false)
        row.uiSettlementMs = Date.now() - uiSettlementStarted
        const assistant = page.locator('.message[data-role="assistant"]').last()
        if (citationIds.length > 0) {
          await assistant.locator('.citation-row').waitFor({ state: 'visible', timeout: 15_000 }).catch(() => undefined)
        }
        row.visibleAnswer = (await assistant.locator('.message-body > p').textContent().catch(() => null))?.trim() ?? ''
        row.visibleCitationCount = await assistant.locator('.citation-row button').count()
        row.skeletonCount = await page.locator('.skeleton-line, [class*="skeleton"]').count()
        row.composerDisabled = await composer.isDisabled()
        row.stopButtonVisible = await page.locator('form.composer').getByRole('button', { name: /^Dừng$/i }).isVisible().catch(() => false)
        row.consoleErrors = consoleErrors
        row.failedRequests = failedRequests
      } catch (error) {
        row.error = error instanceof Error ? { name: error.name, message: error.message } : String(error)
        row.failureLayer = row.failureLayer ?? (String(error).includes('goto') ? 'fe' : 'unknown')
      }

      const failed = Boolean(row.error) || !terminal.has(String(row.status)) || row.composerDisabled === true || row.stopButtonVisible === true
      if (failed) {
        await page.screenshot({ path: resolve(outputDir, 'screenshots', `${goldCase.id}.png`), fullPage: true }).catch(() => undefined)
        await context.tracing.stop({ path: resolve(outputDir, 'traces', `${goldCase.id}.zip`) }).catch(() => undefined)
      } else {
        await context.tracing.stop().catch(() => undefined)
      }
      await appendFile(resultsPath, `${JSON.stringify(row)}\n`, 'utf8')
      await context.close()
      if (caseDelayMs > 0) await new Promise(resolveDelay => setTimeout(resolveDelay, caseDelayMs))
    }
  })
})
