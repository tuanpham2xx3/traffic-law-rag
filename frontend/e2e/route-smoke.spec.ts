import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'

function url(path: string) {
  return new URL(path, baseUrl).toString()
}

async function askMockQuestion(page: import('@playwright/test').Page) {
  await page.getByPlaceholder(/Dat cau hoi/).fill('Xe may khong doi mu bao hiem bi xu phat the nao?')
  await page.getByRole('button', { name: /Gui/ }).click()
  await expect(page.getByText(/Theo du lieu mau/)).toBeVisible({ timeout: 10000 })
}

test('direct /chat renders the chat workspace', async ({ page }) => {
  await page.goto(url('/chat'))

  await expect(page.locator('.workspace')).toBeVisible()
  await expect(page.getByRole('textbox', { name: /Nhap cau hoi/ })).toBeVisible()
  await expect(page).toHaveURL(/\/chat$/)
})

test('root aliases to /chat without losing the workspace', async ({ page }) => {
  await page.goto(baseUrl)

  await expect(page.locator('.workspace')).toBeVisible()
  await expect(page).toHaveURL(/\/chat$/)
})

test('direct /login is a Google-only account surface', async ({ page }) => {
  await page.goto(url('/login'))

  await expect(page.getByRole('heading', { name: /Dang nhap bang Google/ })).toBeVisible()
  await expect(page.locator('input[type="email"]')).toHaveCount(0)
  await expect(page.locator('input[type="password"]')).toHaveCount(0)
  await expect(page.getByText(/magic|phone|anonymous/i)).toHaveCount(0)
})

test('citation click updates the source deep link', async ({ page }) => {
  await page.goto(url('/chat'))
  await askMockQuestion(page)

  await page.locator('.citation-row button').first().click()

  await expect(page).toHaveURL(/\/chat\/mock-conversation-.+\/sources\/LAW-TTATGTDB-2024%3A57$/)
  await expect(page.getByRole('heading', { name: /Trich dan va hieu luc/ })).toBeVisible()
})

test('source deep link without loaded history shows a controlled unavailable state', async ({ page }) => {
  await page.goto(url('/chat/conversation-1/sources/LAW-1%3A%3Achunk-1'))

  await expect(page.getByRole('textbox', { name: /Nhap cau hoi/ })).toBeVisible()
  await expect(page.getByText(/Dang nhap bang Google de mo lich su hoi thoai nay/)).toBeVisible()
  await expect(page.getByText(/Chua tai duoc chi tiet nguon/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'LAW-1::chunk-1' })).toBeVisible()
})

test('public /ops routes do not render the protected ops surface', async ({ page }) => {
  await page.goto(url('/ops/usage'))

  await expect(page.getByRole('heading', { name: /Khong tim thay man hinh nay/ })).toBeVisible()
  await expect(page.getByText(/Traffic RAG API usage/i)).toHaveCount(0)
})
