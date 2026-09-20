import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'

async function askMockQuestion(page: import('@playwright/test').Page) {
  await page.getByPlaceholder(/Đặt câu hỏi/).fill('Xe máy khong doi mu bao hiem bi xu phat the nao?')
  await page.getByRole('button', { name: /Gửi/ }).click()
  await expect(page.locator('[data-role="assistant"]').last()).toContainText(/4.6 triệu đồng|4–6 triệu đồng/, { timeout: 10000 })
}

async function ga4ScriptCount(page: import('@playwright/test').Page) {
  return page.evaluate(() => document.querySelectorAll('script[data-traffic-rag-ga4="true"]').length)
}

test.describe('BE-12B GA4 production activation smoke', () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.clear()
    })
  })

  test('does not load GA4 before consent and opt-out keeps chat usable', async ({ page }) => {
    await page.goto(new URL('/chat', baseUrl).toString())

    await expect(page.getByRole('region', { name: /Lựa chọn phân tích sản phẩm/ })).toBeVisible()
    await expect.poll(() => ga4ScriptCount(page)).toBe(0)

    await askMockQuestion(page)
    await expect.poll(() => ga4ScriptCount(page)).toBe(0)

    await page.getByRole('button', { name: /Không/ }).click()
    await expect.poll(() => ga4ScriptCount(page)).toBe(0)
  })

  test('opt-in loads GA4 once and blocked GA4 does not break chat or feedback', async ({ page }) => {
    await page.route('https://www.googletagmanager.com/gtag/js**', (route) => route.abort())
    await page.goto(new URL('/chat', baseUrl).toString())

    await page.getByRole('button', { name: /Đồng ý/ }).click()
    await expect.poll(() => ga4ScriptCount(page)).toBe(1)

    await askMockQuestion(page)
    await page.getByRole('button', { name: /Đánh dấu hữu ích/ }).click()
    await expect(page.getByRole('button', { name: /Đã ghi nhận hữu ích/ })).toBeVisible()

    const eventNames = await page.evaluate(() =>
      (window.dataLayer ?? [])
        .filter((entry): entry is unknown[] => Array.isArray(entry))
        .filter((entry) => entry[0] === 'event')
        .map((entry) => entry[1]),
    )
    expect(eventNames).toEqual(expect.arrayContaining(['question_submitted', 'answer_completed', 'answer_feedback']))
  })
})
