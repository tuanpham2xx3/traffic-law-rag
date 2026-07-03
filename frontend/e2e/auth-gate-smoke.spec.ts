import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5175/'

test('configured auth prompt gates chat behind Google login', async ({ page }) => {
  await page.goto(baseUrl)

  await expect(page.locator('.home-page')).toBeVisible()
  await expect(page.locator('.google-login-button')).toBeVisible()
  await expect(page.locator('.workspace')).toHaveCount(0)
  await expect(page.getByRole('textbox')).toHaveCount(0)
  await expect(page.locator('input[type="email"]')).toHaveCount(0)
  await expect(page.locator('input[type="password"]')).toHaveCount(0)
  await expect(page.getByText(/magic|password|phone|anonymous/i)).toHaveCount(0)
})
