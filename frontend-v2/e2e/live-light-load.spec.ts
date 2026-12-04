import { expect, test, type Browser } from '@playwright/test'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'

const enabled = process.env.LIVE_PENTEST === '1'
const targetUrl = process.env.PENTEST_BASE_URL ?? 'https://hoidapgiaothong.pqt69.site/chat'
const apiOrigin = process.env.PENTEST_API_ORIGIN ?? 'https://apihoidapgiaothong.pqt69.site'
const outputDir = resolve(process.env.PENTEST_OUTPUT_DIR ?? '.tmp/playwright-load')
const terminal = new Set(['completed', 'refused', 'failed', 'expired', 'cancelled', 'rejected'])

async function runGuest(browser: Browser, question: string) {
  const context = await browser.newContext()
  const page = await context.newPage()
  const started = Date.now()
  try {
    await page.goto(targetUrl, { waitUntil: 'domcontentloaded', timeout: 30_000 })
    const composer = page.locator('#composer')
    await expect(composer).toBeEnabled({ timeout: 20_000 })
    // Enabled is observable slightly before the guest bootstrap state has
    // settled. Match the Gold runner so the first submit is not dropped by a
    // concurrent plans/session update.
    await page.waitForTimeout(1_500)
    const responsePromise = page.waitForResponse(
      response => response.url() === `${apiOrigin}/v1/ask` && response.request().method() === 'POST',
      { timeout: 30_000 },
    )
    await composer.fill(question)
    await composer.press('Enter')
    const response = await responsePromise
    const accepted = await response.json().catch(() => ({}))
    if (response.status() === 429) {
      return { accepted: false, controlledRejection: true, httpStatus: 429, elapsedMs: Date.now() - started }
    }
    const requestId = typeof accepted.request_id === 'string' ? accepted.request_id : ''
    if (!requestId) return { accepted: false, controlledRejection: false, httpStatus: response.status(), elapsedMs: Date.now() - started }
    let payload: Record<string, any> = {}
    const deadline = Date.now() + 55_000
    while (Date.now() < deadline) {
      payload = await page.evaluate(async ({ api, id }) => {
        const response = await fetch(`${api}/v1/requests/${encodeURIComponent(id)}`, { credentials: 'include' })
        return response.json().catch(() => ({}))
      }, { api: apiOrigin, id: requestId })
      if (terminal.has(String(payload.status))) break
      await page.waitForTimeout(500)
    }
    return {
      accepted: true, controlledRejection: false, httpStatus: response.status(), requestId,
      status: payload.status ?? 'timeout', terminal: terminal.has(String(payload.status)), elapsedMs: Date.now() - started,
    }
  } catch (error) {
    return { accepted: false, controlledRejection: false, error: error instanceof Error ? error.message : String(error), elapsedMs: Date.now() - started }
  } finally {
    await context.close()
  }
}

test.describe('safe live light concurrency', () => {
  test.skip(!enabled, 'Set LIVE_PENTEST=1 to exercise the deployed system')

  test('2 guests, 5 guests, then recovery', async ({ browser, request }) => {
    test.setTimeout(7 * 60_000)
    const fixture = JSON.parse(await readFile(resolve('e2e/fixtures/live-gold-cases.json'), 'utf8'))
    const baseline = await runGuest(browser, fixture.cases[0].question)
    const two = await Promise.all(fixture.cases.slice(1, 3).map(item => runGuest(browser, item.question)))
    const five = await Promise.all(fixture.cases.slice(3, 8).map(item => runGuest(browser, item.question)))
    const health = await request.get(`${apiOrigin}/health/ready`, { timeout: 15_000 }).catch(() => null)
    const recovery = await runGuest(browser, fixture.cases[8].question)
    const all = [baseline, ...two, ...five, recovery]
    const requestIds = all.map(item => 'requestId' in item ? item.requestId : undefined).filter((id): id is string => Boolean(id))
    const duplicateRequestIds = requestIds.filter((id, index) => requestIds.indexOf(id) !== index)
    const failures = all.filter(item => !item.controlledRejection && (!item.accepted || ('terminal' in item && !item.terminal)))
    const report = {
      baseline, concurrency2: two, concurrency5: five, recovery,
      postBurstHealthStatus: health?.status() ?? null, duplicateRequestIds, failures,
      note: 'Controlled 429 responses are capacity signals, not transport failures.',
    }
    await mkdir(outputDir, { recursive: true })
    await writeFile(resolve(outputDir, 'load-results.json'), `${JSON.stringify(report, null, 2)}\n`, 'utf8')
    expect(health?.status()).toBe(200)
    expect(duplicateRequestIds).toEqual([])
    expect(failures).toEqual([])
  })
})
