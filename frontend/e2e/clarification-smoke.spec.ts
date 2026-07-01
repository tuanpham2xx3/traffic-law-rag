import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'

async function requestClarification(page: import('@playwright/test').Page) {
  await page.getByPlaceholder(/Dat cau hoi/).fill('Can clarification ve muc phat theo loai xe')
  await page.getByRole('button', { name: /Gui/ }).click()
  await expect(page.getByText(/Ban dang hoi ve loai xe nao/)).toBeVisible({ timeout: 10000 })
}

test('desktop clarification choice completes without final-answer affordances on prompt', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(baseUrl)

  await requestClarification(page)
  await expect(page.locator('.citation-row button')).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Danh dau huu ich/ })).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Bao cao cau tra loi/ })).toHaveCount(0)

  await page.getByRole('button', { name: /^Xe may$/ }).click()
  await expect(page.getByText(/Theo du lieu mau/)).toBeVisible({ timeout: 10000 })
  await expect(page.locator('.citation-row button')).toHaveCount(2)
})

test('mobile clarification controls fit without horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(baseUrl)

  await requestClarification(page)
  await expect(page.getByRole('button', { name: /^Xe may$/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /Hoi cau moi/ })).toBeVisible()

  const metrics = await page.evaluate(() => ({
    viewportWidth: window.innerWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }))
  expect(metrics.scrollWidth).toBeLessThanOrEqual(metrics.viewportWidth)
})

test('clarification free text, unknown, cancel, and new question actions are usable', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(baseUrl)

  await requestClarification(page)
  await page.getByLabel(/Tra loi bang noi dung khac/).fill('Xe dap dien')
  await page.getByRole('button', { name: /Gui lam ro/ }).click()
  await expect(page.getByText(/Theo du lieu mau/)).toBeVisible({ timeout: 10000 })

  await page.locator('.new-chat').click()
  await requestClarification(page)
  await page.locator('.clarification-actions').getByRole('button', { name: /^Toi khong biet$/ }).click()
  await expect(page.getByText(/Theo du lieu mau/)).toBeVisible({ timeout: 10000 })

  await page.locator('.new-chat').click()
  await requestClarification(page)
  await page.getByRole('button', { name: /^Huy$/ }).click()
  await expect(page.getByText(/Theo du lieu mau/)).toBeVisible({ timeout: 10000 })

  await page.locator('.new-chat').click()
  await requestClarification(page)
  await page.getByLabel(/Tra loi bang noi dung khac/).fill('Hoi cau moi ve toc do')
  await page.getByRole('button', { name: /Hoi cau moi/ }).click()
  await expect(page.getByText(/Theo du lieu mau/)).toBeVisible({ timeout: 10000 })
})

test('clarification choice double click sends one follow-up user message', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto(baseUrl)

  await requestClarification(page)
  await page.getByRole('button', { name: /^Xe may$/ }).dblclick()
  await expect(page.getByText(/Theo du lieu mau/)).toBeVisible({ timeout: 10000 })
  await expect(page.locator('.message[data-role="user"]').filter({ hasText: 'Xe may' })).toHaveCount(1)
})
