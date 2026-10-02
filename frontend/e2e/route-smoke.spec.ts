import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'

function url(path: string) {
  return new URL(path, baseUrl).toString()
}

async function expectPublicHome(page: import('@playwright/test').Page) {
  await expect(page.locator('.home-page')).toBeVisible()
  await expect(page.locator('.workspace')).toHaveCount(0)
  await expect(page.locator('input[type="email"]')).toHaveCount(0)
  await expect(page.locator('input[type="password"]')).toHaveCount(0)
}

test('direct /chat opens the anonymous chat surface without account auth', async ({ page }) => {
  await page.goto(url('/chat'))

  await expect(page.locator('.workspace')).toBeVisible()
  await expect(page.getByLabel('Nhập câu hỏi')).toBeVisible()
  await expect(page).toHaveURL(/\/chat$/)
})

test('root renders the guest landing page without account auth', async ({ page }) => {
  await page.goto(baseUrl)

  await expectPublicHome(page)
  await expect(page.getByRole('button', { name: 'Bắt đầu chat' })).toBeVisible()
  await expect(page.getByText(/đăng nhập|Google|nâng cấp/i)).toHaveCount(0)
  await expect(page).toHaveURL(/\/$/)
})

test('retired /login route exposes no account controls', async ({ page }) => {
  await page.goto(url('/login'))

  await expect(page.locator('.empty-state')).toBeVisible()
  await expect(page.getByText('/login')).toBeVisible()
  await expect(page.getByText(/đăng nhập|Google|nâng cấp/i)).toHaveCount(0)
})

test('source deep links stay in the guest chat workspace', async ({ page }) => {
  await page.goto(url('/chat/conversation-1/sources/LAW-1%3A%3Achunk-1'))

  await expect(page.locator('.workspace')).toBeVisible()
  await expect(page.getByLabel('Nhập câu hỏi')).toBeVisible()
  await expect(page).toHaveURL(/\/chat\/conversation-1\/sources\//)
})

test('public /ops routes do not render the protected ops surface', async ({ page }) => {
  await page.goto(url('/ops/usage'))

  await expect(page.locator('.empty-state')).toBeVisible()
  await expect(page.getByText('/ops/usage')).toBeVisible()
  await expect(page.getByText(/Traffic RAG API usage/i)).toHaveCount(0)
})
