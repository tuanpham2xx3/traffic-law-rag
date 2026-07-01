import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5175/'

test('configured auth gate exposes only Google login', async ({ page }) => {
  await page.goto(baseUrl)

  await expect(page.getByRole('button', { name: /Dang nhap bang Google/ })).toBeVisible()
  await expect(page.locator('input[type="email"]')).toHaveCount(0)
  await expect(page.locator('input[type="password"]')).toHaveCount(0)
  await expect(page.getByText(/lien ket dang nhap|magic|password|phone|anonymous/i)).toHaveCount(0)
})

