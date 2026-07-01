import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'

const viewports = [
  { width: 390, height: 844 },
  { width: 430, height: 932 },
  { width: 768, height: 1024 },
  { width: 1440, height: 900 },
]

async function askMockQuestion(page: import('@playwright/test').Page) {
  await page.getByPlaceholder(/Đặt câu hỏi/).fill('Xe máy khong doi mu bao hiem bi xu phat the nao?')
  await page.getByRole('button', { name: /Gửi/ }).click()
  await expect(page.getByText(/Theo dữ liệu mẫu/)).toBeVisible({ timeout: 10000 })
  await expect(page.locator('.citation-row button')).toHaveCount(2)
}

for (const viewport of viewports) {
  test(`chat source flow has no horizontal overflow at ${viewport.width}px`, async ({ page }) => {
    await page.setViewportSize(viewport)
    await page.goto(new URL('/chat', baseUrl).toString())

    await expect(page.locator('.workspace')).toBeVisible()
    if (viewport.width < 1050) {
      await page.getByRole('button', { name: /Mở danh sách/ }).click()
      await expect(page.getByRole('dialog', { name: /Danh sách hội thoại/ })).toBeVisible()
      await page.keyboard.press('Escape')
    }
    await askMockQuestion(page)

    if (viewport.width < 1050) {
      await page.locator('.citation-row button').first().click()
      await expect(page.getByRole('dialog', { name: /Nguồn và trích dẫn/ })).toBeVisible()
    } else {
      await page.locator('.citation-row button').first().click()
      await expect(page.getByRole('heading', { name: /Trích dẫn và hiệu lực/ })).toBeVisible()
      await page.getByRole('button', { name: /Ẩn nguồn/ }).click()
    }

    const metrics = await page.evaluate(() => ({
      viewportWidth: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
    }))
    expect(metrics.scrollWidth).toBeLessThanOrEqual(metrics.viewportWidth)
  })
}
