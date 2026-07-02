import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'

function url(path: string) {
  return new URL(path, baseUrl).toString()
}

test('direct /chat redirects unauthenticated users home', async ({ page }) => {
  await page.goto(url('/chat'))

  await expect(page.locator('.home-page')).toBeVisible()
  await expect(page.locator('.workspace')).toHaveCount(0)
  await expect(page.getByText('Vượt đèn đỏ bằng xe máy bị phạt bao nhiêu?')).toBeVisible()
  await expect(page.getByRole('textbox', { name: /Nhập câu hỏi/ })).toHaveCount(0)
  await expect(page).toHaveURL(/\/$/)
})

test('root renders the home auth gate', async ({ page }) => {
  await page.goto(baseUrl)

  await expect(page.locator('.home-page')).toBeVisible()
  await expect(page.locator('.workspace')).toHaveCount(0)
  await expect(page.getByText('Vượt đèn đỏ bằng xe máy bị phạt bao nhiêu?')).toBeVisible()
  await expect(page).toHaveURL(/\/$/)
})

test('direct /login is a Google-only account surface', async ({ page }) => {
  await page.goto(url('/login'))

  await expect(page.getByText('Vượt đèn đỏ bằng xe máy bị phạt bao nhiêu?')).toBeVisible()
  await expect(page.locator('input[type="email"]')).toHaveCount(0)
  await expect(page.locator('input[type="password"]')).toHaveCount(0)
  await expect(page.getByText(/magic|phone|anonymous/i)).toHaveCount(0)
})

test('source deep links redirect unauthenticated users home', async ({ page }) => {
  await page.goto(url('/chat/conversation-1/sources/LAW-1%3A%3Achunk-1'))

  await expect(page.getByText('Vượt đèn đỏ bằng xe máy bị phạt bao nhiêu?')).toBeVisible()
  await expect(page.getByRole('textbox', { name: /Nhập câu hỏi/ })).toHaveCount(0)
  await expect(page).toHaveURL(/\/$/)
})

test('public /ops routes do not render the protected ops surface', async ({ page }) => {
  await page.goto(url('/ops/usage'))

  await expect(page.getByRole('heading', { name: /Không tim thay man hinh nay/ })).toBeVisible()
  await expect(page.getByText(/Traffic RAG API usage/i)).toHaveCount(0)
})
