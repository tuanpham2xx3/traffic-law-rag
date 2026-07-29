import { expect, test } from '@playwright/test'

test('live public demo keeps a headless bot behind Turnstile', async ({ page }) => {
  let sessionRequests = 0
  const turnstileErrors: string[] = []
  page.on('request', (request) => {
    if (request.url().endsWith('/v1/session') && request.method() === 'POST') {
      sessionRequests += 1
    }
  })
  page.on('console', (message) => {
    if (message.type() === 'error' && /turnstile|110\d{3}/i.test(message.text())) {
      turnstileErrors.push(message.text())
    }
  })

  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Xác minh trước khi truy cập' })).toBeVisible()
  await expect(page.getByText(/Đăng nhập bằng Google/)).toHaveCount(0)
  await expect(page.getByLabel('Xác minh Turnstile')).toBeVisible()
  await expect(page.locator('.app-shell')).toHaveCount(0)
  await expect(page.getByRole('textbox', { name: 'Nhập câu hỏi' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Xóa toàn bộ lịch sử' })).toHaveCount(0)
  await page.waitForTimeout(5_000)

  expect(turnstileErrors).toEqual([])
  expect(sessionRequests).toBe(0)
})
