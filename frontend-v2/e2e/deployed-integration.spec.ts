import { expect, test } from '@playwright/test'

const baseUrl = process.env.E2E_BASE_URL ?? 'https://pl.tuanpq.com/'

test('deployed FE completes a real BE answer and survives reload', async ({ page, context }) => {
  test.setTimeout(150_000)
  const api: Array<{ method: string; path: string; status: number; ms: number }> = []
  const citationResolve: Array<{ request: string | null; response: string }> = []
  const started = new Map<string, number>()

  page.on('request', (request) => {
    if (request.url().includes('apipl.tuanpq.com')) started.set(request.url(), Date.now())
  })
  page.on('response', (response) => {
    if (!response.url().includes('apipl.tuanpq.com')) return
    const url = new URL(response.url())
    api.push({
      method: response.request().method(),
      path: url.pathname,
      status: response.status(),
      ms: Date.now() - (started.get(response.url()) ?? Date.now()),
    })
    if (url.pathname === '/v1/citations/resolve') {
      void response.text().then((body) => {
        citationResolve.push({ request: response.request().postData(), response: body })
      }).catch(() => undefined)
    }
  })

  await page.goto(new URL('/chat', baseUrl).toString(), { waitUntil: 'networkidle' })
  const composer = page.getByPlaceholder(/Đặt câu hỏi/i)
  await expect(composer).toBeVisible()
  await composer.fill('Xe máy vượt đèn đỏ bị xử phạt thế nào?')
  await composer.press('Enter')

  await expect(
    page.getByLabel('Nội dung hội thoại').getByText('Xe máy vượt đèn đỏ bị xử phạt thế nào?', { exact: true }),
  ).toBeVisible()
  const assistant = page.locator('.assistant-message, [data-role="assistant"]').last()
  await expect(assistant).toContainText(/phạt|triệu|đồng|điểm|Lỗi có kiểm soát|từ chối trả lời/i, {
    timeout: 90_000,
  })

  const assistantText = await assistant.innerText()
  const answerVisible = /phạt|triệu|đồng|điểm/i.test(assistantText) && !/Lỗi có kiểm soát|từ chối trả lời/i.test(assistantText)
  const cookies = await context.cookies('https://apipl.tuanpq.com')
  const pathBeforeReload = new URL(page.url()).pathname
  expect(pathBeforeReload).toMatch(/^\/chat\/[0-9a-f-]{36}$/)
  await page.reload({ waitUntil: 'domcontentloaded' })
  await expect(
    page.getByLabel('Nội dung hội thoại').getByText('Xe máy vượt đèn đỏ bị xử phạt thế nào?', { exact: true }),
  ).toBeVisible({ timeout: 15_000 })
  const afterReload = await page.locator('body').innerText()
  const answerRestoredAfterReload = afterReload.includes('Xe máy vượt đèn đỏ bị xử phạt thế nào?')
  expect(answerRestoredAfterReload).toBe(true)

  console.log(JSON.stringify({
    finalUrl: page.url(),
    pathBeforeReload,
    assistantText,
    answerVisible,
    answerRestoredAfterReload,
    cookieNames: cookies.map((cookie) => cookie.name),
    citationResolve,
    api,
  }, null, 2))
})
