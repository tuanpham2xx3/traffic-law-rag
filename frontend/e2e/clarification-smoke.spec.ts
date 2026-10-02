import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'

function clarificationPanel(page: import('@playwright/test').Page) {
  return page.getByLabel('Cần làm rõ câu hỏi')
}

async function requestClarification(page: import('@playwright/test').Page) {
  await page.waitForLoadState('networkidle')
  const composer = page.getByPlaceholder(/Đặt câu hỏi/)
  await expect(composer).toBeEnabled({ timeout: 10000 })
  await composer.fill('Can clarification ve muc phat theo loai xe')
  const send = page.locator('.send-button')
  await expect(send).toBeEnabled({ timeout: 10000 })
  await send.click()
  await expect(page.getByText(/Bạn đang hỏi về loại xe nào/)).toBeVisible({ timeout: 10000 })
}

async function expectMockAnswer(page: import('@playwright/test').Page) {
  await expect(page.getByText(/Người điều khiển xe máy/)).toBeVisible({ timeout: 10000 })
}

test('desktop clarification choice completes without final-answer affordances on prompt', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(new URL('/chat', baseUrl).toString())

  await requestClarification(page)
  await expect(page.locator('.citation-row button')).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Đánh dấu hữu ích/ })).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Báo cáo câu trả lời/ })).toHaveCount(0)

  await clarificationPanel(page).getByRole('button', { name: /^Xe máy$/ }).click()
  await expectMockAnswer(page)
  await expect(page.locator('.citation-row button')).toHaveCount(2)
})

test('mobile clarification controls fit without horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(new URL('/chat', baseUrl).toString())

  await requestClarification(page)
  await expect(clarificationPanel(page).getByRole('button', { name: /^Xe máy$/ })).toBeVisible()
  await expect(clarificationPanel(page).getByRole('button', { name: /Hỏi câu mới/ })).toBeVisible()

  const metrics = await page.evaluate(() => ({
    viewportWidth: window.innerWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }))
  expect(metrics.scrollWidth).toBeLessThanOrEqual(metrics.viewportWidth)
})

test('clarification free text, unknown, cancel, and new question actions are usable', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(new URL('/chat', baseUrl).toString())

  await requestClarification(page)
  await page.getByLabel(/Trả lời bằng nội dung khác/).fill('Xe dap dien')
  await clarificationPanel(page).getByRole('button', { name: /Gửi làm rõ/ }).click()
  await expectMockAnswer(page)

  await page.locator('.new-chat').click()
  await requestClarification(page)
  await clarificationPanel(page).locator('.inline-action').filter({ hasText: 'Tôi không biết' }).click()
  await expectMockAnswer(page)

  await page.locator('.new-chat').click()
  await requestClarification(page)
  await clarificationPanel(page).getByRole('button', { name: /^Hủy$/ }).click()
  await expectMockAnswer(page)

  await page.locator('.new-chat').click()
  await requestClarification(page)
  await page.getByLabel(/Trả lời bằng nội dung khác/).fill('Hỏi câu mới ve toc do')
  await clarificationPanel(page).getByRole('button', { name: /Hỏi câu mới/ }).click()
  await expectMockAnswer(page)
})

test('clarification choice double click sends one follow-up user message', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(new URL('/chat', baseUrl).toString())

  await requestClarification(page)
  await clarificationPanel(page).getByRole('button', { name: /^Xe máy$/ }).dblclick()
  await expectMockAnswer(page)
  await expect(page.locator('.message[data-role="user"]').filter({ hasText: 'Xe máy' })).toHaveCount(1)
})
