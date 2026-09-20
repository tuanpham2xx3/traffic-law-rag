import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'https://pl.tuanpq.com/'

test('deployed guest chat carries context into a follow-up and restores both turns', async ({ page }) => {
  test.setTimeout(180_000)
  await page.goto(new URL('/chat', baseUrl).toString(), { waitUntil: 'domcontentloaded' })
  const composer = page.getByPlaceholder(/Đặt câu hỏi/i)

  await composer.fill('Xe máy vượt đèn đỏ bị xử phạt thế nào?')
  await composer.press('Enter')
  await expect(page.locator('[data-role="assistant"]').last()).toContainText(/Nghị định 168\/2024|4\.000\.000|6\.000\.000/, {
    timeout: 90_000,
  })
  const assistantCount = await page.locator('[data-role="assistant"]').count()
  await composer.fill('Còn ô tô thì sao?')
  await expect(page.getByRole('button', { name: 'Gửi', exact: true })).toBeEnabled({ timeout: 90_000 })
  await composer.press('Enter')
  await expect(page.locator('[data-role="assistant"]')).toHaveCount(assistantCount + 1, { timeout: 15_000 })
  await expect(page.locator('[data-role="assistant"]').nth(assistantCount)).toContainText(/ô tô|18\.000\.000|20\.000\.000/i, {
    timeout: 90_000,
  })
  const conversationPath = new URL(page.url()).pathname
  expect(conversationPath).toMatch(/^\/chat\/[0-9a-f-]{36}$/)
  await page.reload({ waitUntil: 'domcontentloaded' })
  const timeline = page.getByLabel('Nội dung hội thoại')
  await expect(timeline.getByText('Xe máy vượt đèn đỏ bị xử phạt thế nào?', { exact: true })).toBeVisible({ timeout: 15_000 })
  await expect(timeline.getByText('Còn ô tô thì sao?', { exact: true })).toBeVisible({ timeout: 15_000 })
})
