import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'

function url(path: string) {
  return new URL(path, baseUrl).toString()
}

test('direct /chat opens the anonymous chat surface without account auth', async ({ page }) => {
  await page.goto(url('/chat'))

  await expect(page.locator('.workspace')).toBeVisible()
  await expect(page.getByPlaceholder(/Đặt câu hỏi/i)).toBeVisible()
  await expect(page).toHaveURL(/\/chat(?:\/[0-9a-f-]{36})?$/)
})

test('root opens the guest chat shell without an auth gate', async ({ page }) => {
  await page.goto(baseUrl)

  await expect(page.locator('.workspace')).toBeVisible()
  await expect(page.getByText(/đăng nhập/i)).toHaveCount(0)
  await expect(page).toHaveURL(/\/chat\/[0-9a-f-]{36}$/i)
})

test('legacy login route is not exposed by the guest demo', async ({ page }) => {
  await page.goto(url('/login'))

  await expect(page.getByText(/Đường dẫn không hỗ trợ/i)).toBeVisible()
  await expect(page.getByText(/đăng nhập/i)).toHaveCount(0)
})

test('unknown source deep links stay inside the guest chat shell', async ({ page }) => {
  await page.goto(url('/chat/conversation-1/sources/LAW-1%3A%3Achunk-1'))

  await expect(page.locator('.workspace')).toBeVisible()
  await expect(page).toHaveURL(/\/chat\/[0-9a-f-]{36}$/i)
})

test('public /ops routes do not render the protected ops surface', async ({ page }) => {
  await page.goto(url('/ops/usage'))

  await expect(page.locator('.empty-state')).toBeVisible()
  await expect(page.getByText('/ops/usage')).toBeVisible()
  await expect(page.getByText(/Traffic RAG API usage/i)).toHaveCount(0)
})
