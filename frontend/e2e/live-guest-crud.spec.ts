import { expect, test } from '@playwright/test'

const enabled = process.env.LIVE_PENTEST === '1'
const targetUrl = process.env.PENTEST_BASE_URL ?? 'https://pl.tuanpq.com/chat'
const apiOrigin = process.env.PENTEST_API_ORIGIN ?? 'https://apipl.tuanpq.com'

test.describe('deployed guest conversation CRUD', () => {
  test.skip(!enabled, 'Set LIVE_PENTEST=1 to exercise the deployed FE and BE')

  test('rename survives reload and delete survives reload', async ({ page }) => {
    test.setTimeout(120_000)
    const marker = Date.now()
    const question = `xe máy vượt đèn đỏ bị phạt thế nào ${marker}`
    const renamedTitle = `Guest CRUD ${marker}`

    await page.goto(targetUrl, { waitUntil: 'domcontentloaded', timeout: 30_000 })
    const composer = page.locator('#composer')
    await expect(composer).toBeEnabled({ timeout: 20_000 })

    const askResponsePromise = page.waitForResponse(
      response => response.url() === `${apiOrigin}/v1/ask` && response.request().method() === 'POST',
      { timeout: 30_000 },
    )
    await composer.fill(question)
    await composer.press('Enter')
    const askResponse = await askResponsePromise
    expect(askResponse.status()).toBe(202)
    const accepted = await askResponse.json()
    const conversationId = String(accepted.conversation_id ?? '')
    expect(conversationId).toMatch(/^[0-9a-f-]{36}$/i)
    await expect.poll(() => new URL(page.url()).pathname, { timeout: 60_000 }).toBe(`/chat/${conversationId}`)

    const activeRow = page.locator('.thread-row[data-active="true"]')
    await expect(activeRow).toBeVisible({ timeout: 20_000 })
    await activeRow.getByRole('button', { name: /Đổi tên hội thoại/i }).click()
    const renameInput = activeRow.locator('.rename-input')
    await renameInput.fill(renamedTitle)
    const renameResponsePromise = page.waitForResponse(
      response => response.url() === `${apiOrigin}/v1/conversations/${conversationId}` && response.request().method() === 'PATCH',
      { timeout: 20_000 },
    )
    await renameInput.press('Enter')
    expect((await renameResponsePromise).status()).toBe(200)

    await page.reload({ waitUntil: 'domcontentloaded', timeout: 30_000 })
    await expect(page.locator('.thread-row', { hasText: renamedTitle })).toBeVisible({ timeout: 20_000 })

    const renamedRow = page.locator('.thread-row', { hasText: renamedTitle })
    const deleteResponsePromise = page.waitForResponse(
      response => response.url() === `${apiOrigin}/v1/conversations/${conversationId}` && response.request().method() === 'DELETE',
      { timeout: 20_000 },
    )
    await renamedRow.getByRole('button', { name: /Xóa hội thoại/i }).click()
    expect((await deleteResponsePromise).status()).toBe(204)

    await page.reload({ waitUntil: 'domcontentloaded', timeout: 30_000 })
    await expect(page.locator('.thread-row', { hasText: renamedTitle })).toHaveCount(0)
  })
})
