import { expect, test } from '@playwright/test'

test('public demo opens chat without login and exposes privacy controls', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByText('Demo công khai', { exact: true })).toBeVisible()
  await expect(page.getByText(/Không cần đăng nhập/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Xóa toàn bộ lịch sử' })).toBeVisible()
  await expect(page.getByRole('textbox', { name: 'Nhập câu hỏi' })).toBeVisible()
  await expect(page.getByText(/Đăng nhập bằng Google/)).toHaveCount(0)
  await expect(page).toHaveURL(/\/chat$/)
})

test('public demo does not expose account, upgrade, or ops surfaces', async ({ page }) => {
  await page.goto('/history')

  await expect(page).toHaveURL(/\/chat$/)
  await expect(page.getByText(/Nâng cấp/)).toHaveCount(0)
  await expect(page.locator('.account-menu')).toHaveCount(0)

  await page.goto('/ops/usage')
  await expect(page.locator('.empty-state')).toBeVisible()
  await expect(page.getByText(/Traffic RAG API usage/i)).toHaveCount(0)
})
