import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://127.0.0.1:5173/'

test('shows progress immediately and reveals only the verified final answer', async ({ page }) => {
  await page.goto(new URL('/chat', baseUrl).toString())
  await page.getByPlaceholder(/Đặt câu hỏi/).fill('Diem c khoan 7 Dieu 7 Nghi dinh 168/2024 quy dinh gi?')
  await page.getByRole('button', { name: /Gửi/ }).click()

  const assistant = page.locator('[data-role="assistant"]').last()
  await expect(assistant.locator('.progress-strip')).toBeVisible({ timeout: 2_000 })
  await expect(assistant.locator('.answer-revealing')).toBeVisible({ timeout: 90_000 })
  await expect(assistant.locator('.answer-caret')).toBeVisible()
  await expect(assistant.locator('.citation-row')).toBeVisible({ timeout: 10_000 })
  await expect(assistant.locator('.answer-revealing')).toHaveCount(0)

  const metrics = await assistant.evaluate((element) => ({
    text: element.textContent,
    horizontalOverflow: element.scrollWidth > element.clientWidth,
  }))
  expect(metrics.text?.length).toBeGreaterThan(80)
  expect(metrics.horizontalOverflow).toBe(false)
})
