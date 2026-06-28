import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'

const viewports = [
  { width: 390, height: 844 },
  { width: 430, height: 932 },
  { width: 768, height: 1024 },
  { width: 1440, height: 900 },
]

async function askMockQuestion(page: import('@playwright/test').Page) {
  await page.getByPlaceholder(/Dat cau hoi/).fill('Xe may khong doi mu bao hiem bi xu phat the nao?')
  await page.getByRole('button', { name: /Gui/ }).click()
  await expect(page.getByText(/Theo du lieu mau/)).toBeVisible({ timeout: 10000 })
  await expect(page.locator('.citation-row button')).toHaveCount(2)
}

for (const viewport of viewports) {
  test(`chat source flow has no horizontal overflow at ${viewport.width}px`, async ({ page }) => {
    await page.setViewportSize(viewport)
    await page.goto(baseUrl)

    await expect(page.locator('.workspace')).toBeVisible()
    if (viewport.width < 1050) {
      await page.getByRole('button', { name: /Mo danh sach/ }).click()
      await expect(page.getByRole('dialog', { name: /Danh sach hoi thoai/ })).toBeVisible()
      await page.keyboard.press('Escape')
    }
    await askMockQuestion(page)

    if (viewport.width < 1050) {
      await page.locator('.citation-row button').first().click()
      await expect(page.getByRole('dialog', { name: /Nguon va trich dan/ })).toBeVisible()
    } else {
      await page.locator('.citation-row button').first().click()
      await expect(page.getByRole('heading', { name: /Trich dan va hieu luc/ })).toBeVisible()
      await page.getByRole('button', { name: /An nguon/ }).click()
    }

    const metrics = await page.evaluate(() => ({
      viewportWidth: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
    }))
    expect(metrics.scrollWidth).toBeLessThanOrEqual(metrics.viewportWidth)
  })
}
