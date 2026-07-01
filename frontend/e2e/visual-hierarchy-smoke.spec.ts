import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'http://localhost:5173/'
const viewports = [
  { width: 1440, height: 900 },
  { width: 768, height: 1024 },
  { width: 430, height: 932 },
  { width: 390, height: 844 },
]

for (const viewport of viewports) {
  test(`public shell stays usable at ${viewport.width}x${viewport.height}`, async ({ page }) => {
    const severeErrors: string[] = []
    page.on('console', (message) => {
      if (message.type() === 'error') severeErrors.push(message.text())
    })

    await page.setViewportSize(viewport)
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto(baseUrl)

    await expect(page.locator('.home-page')).toBeVisible()
    await expect(page.locator('.workspace')).toHaveCount(0)
    await expect(page.getByRole('textbox', { name: /Nhập câu hỏi/ })).toHaveCount(0)
    await expect(page.getByRole('heading', { name: /Đăng nhập bằng Google/ })).toBeVisible()
    await expect(page.getByText(/Trace |State |Session \+ CSRF|API/i)).toHaveCount(0)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)

    await page.keyboard.press('Tab')
    await expect(page.locator(':focus')).not.toHaveCount(0)
    expect(severeErrors).toEqual([])
  })
}
