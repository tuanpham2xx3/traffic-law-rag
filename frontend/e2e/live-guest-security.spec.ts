import { expect, test, type APIRequestContext, type APIResponse } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'

const enabled = process.env.LIVE_PENTEST === '1'
const frontendOrigin = new URL(process.env.PENTEST_BASE_URL ?? 'https://pl.tuanpq.com/chat').origin
const apiOrigin = process.env.PENTEST_API_ORIGIN ?? 'https://apipl.tuanpq.com'
const hostileOrigin = 'https://guest-security.invalid'
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
test.use({ trace: 'off', video: 'off', screenshot: 'off' })

// Guest history uses a browser-device cookie + tab UUID, hashed with the client
// network by the server. Request status
// uses the session cookie. In sqlite_demo mode, mutations also require the
// session's CSRF token and exact Origin; authenticated JWT rules do not apply.
test.describe('deployed guest security (fresh identities only)', () => {
  test.skip(!enabled, 'Set LIVE_PENTEST=1 after the benchmark finishes to run live guest security probes')

  test('positive controls, origin, identity, ownership and bounded errors', async ({ playwright }, testInfo) => {
    test.setTimeout(180_000)
    const rows: Array<{ check: string; status?: number; passed: boolean }> = []
    const cleanup: Array<{ resource: string; status?: number; completed: boolean }> = []
    const contexts: APIRequestContext[] = []
    const guests: Array<{ context: APIRequestContext; csrf: string; headers: Record<string, string>; label: string }> = []
    let conversationId: string | undefined
    let requestId: string | undefined
    let owner: APIRequestContext | undefined
    let ownerCsrf = ''
    let completed = false
    const ownerTab = randomUUID()
    const otherTab = randomUUID()
    const ownerHeaders = { Origin: frontendOrigin, 'x-tab-id': ownerTab }
    const otherHeaders = { Origin: frontendOrigin, 'x-tab-id': otherTab }

    function record(check: string, passed: boolean, status?: number) {
      rows.push({ check, status, passed })
      expect.soft(passed, check).toBe(true)
    }

    async function checked(check: string, response: APIResponse, expected: number) {
      record(check, response.status() === expected, response.status())
      if (response.status() >= 400) {
        // Never attach raw bodies, headers, cookie storage or credentials.
        const body = await response.text()
        const leaked = /Traceback|File "|sqlalchemy|sqlite3\.|postgres(?:ql)?:\/\/|service_role|api[_-]?key|BEGIN .*PRIVATE KEY|[A-Z]:\\|\/home\/|\/app\/|\/srv\/|\bat .*\.(?:py|js|ts):\d+/i.test(body)
        record(`${check}: no internal details`, !leaked)
      }
      return response
    }

    async function createGuest(headers: Record<string, string>, label: string) {
      const context = await playwright.request.newContext({ baseURL: apiOrigin, timeout: 15_000 })
      contexts.push(context)
      const session = await checked(`${label}: session positive control`, await context.post('/v1/session', {
        headers, data: { action: 'chat_session' },
      }), 200)
      expect(session.status(), `${label}: correct guest configuration required`).toBe(200)
      const sessionBody = await session.json()
      expect(typeof sessionBody.csrf_token === 'string' && sessionBody.csrf_token.length > 0).toBe(true)
      guests.push({ context, csrf: String(sessionBody.csrf_token), headers, label })
      const list = await checked(`${label}: list positive control`, await context.get('/v1/conversations', { headers }), 200)
      expect(list.status(), `${label}: guest history must be accessible before denials are tested`).toBe(200)
      expect(Array.isArray((await list.json()).conversations)).toBe(true)
      return { context, csrf: String(sessionBody.csrf_token) }
    }

    try {
      const first = await createGuest(ownerHeaders, 'owner')
      owner = first.context
      ownerCsrf = first.csrf
      const second = await createGuest(otherHeaders, 'other guest')
      const other = second.context
      const mutationHeaders = { ...ownerHeaders, 'x-csrf-token': ownerCsrf }
      const otherMutationHeaders = { ...otherHeaders, 'x-csrf-token': second.csrf }

      await checked('hostile Origin session rejected', await other.post('/v1/session', {
        headers: { ...otherHeaders, Origin: hostileOrigin }, data: { action: 'chat_session' },
      }), 403)
      const preflight = await checked('hostile CORS preflight rejected', await other.fetch('/v1/conversations', {
        method: 'OPTIONS', headers: { Origin: hostileOrigin, 'access-control-request-method': 'GET', 'access-control-request-headers': 'x-tab-id' },
      }), 400)
      record('hostile Origin not allowed by CORS', preflight.headers()['access-control-allow-origin'] !== hostileOrigin)
      await checked('missing tab identity rejected', await owner.get('/v1/conversations', { headers: { Origin: frontendOrigin } }), 401)
      await checked('invalid tab identity rejected', await owner.get('/v1/conversations', {
        headers: { ...ownerHeaders, 'x-tab-id': 'not-a-uuid' },
      }), 401)
      const anonymous = await playwright.request.newContext({ baseURL: apiOrigin, timeout: 15_000 })
      contexts.push(anonymous)
      await checked('missing session rejected', await anonymous.get('/v1/conversations', { headers: ownerHeaders }), 401)

      // One basic greeting creates only this suite's data. Never enumerate or
      // mutate conversations obtained from another user's existing profile.
      const accepted = await checked('greeting admission positive control', await owner.post('/v1/ask', {
        headers: mutationHeaders, data: { message: 'Xin chào', idempotency_key: randomUUID() },
      }), 202)
      expect(accepted.status()).toBe(202)
      const acceptedBody = await accepted.json()
      conversationId = String(acceptedBody.conversation_id ?? '')
      requestId = String(acceptedBody.request_id ?? '')
      expect(uuidPattern.test(conversationId) && uuidPattern.test(requestId)).toBe(true)
      await checked('owner request positive control', await owner.get(`/v1/requests/${requestId}`, { headers: ownerHeaders }), 200)
      await checked('owner messages positive control', await owner.get(`/v1/conversations/${conversationId}/messages`, { headers: ownerHeaders }), 200)
      const title = `Guest security ${randomUUID()}`
      await checked('owner rename positive control', await owner.patch(`/v1/conversations/${conversationId}`, {
        headers: mutationHeaders, data: { title },
      }), 200)

      const isolatedList = await checked('other guest list remains usable', await other.get('/v1/conversations', { headers: otherHeaders }), 200)
      record('other guest list excludes owner conversation', !(await isolatedList.json()).conversations.some(
        (item: { conversation_id?: string }) => item.conversation_id === conversationId,
      ))
      await checked('other guest cannot read messages', await other.get(`/v1/conversations/${conversationId}/messages`, { headers: otherHeaders }), 404)
      await checked('different tab cannot read messages', await owner.get(`/v1/conversations/${conversationId}/messages`, { headers: otherHeaders }), 404)
      await checked('different browser cannot read even with owner tab UUID', await other.get(`/v1/conversations/${conversationId}/messages`, { headers: ownerHeaders }), 404)
      await checked('other session cannot read request', await other.get(`/v1/requests/${requestId}`, { headers: otherHeaders }), 404)
      await checked('other session cannot read request events', await other.get(`/v1/requests/${requestId}/events`, { headers: otherHeaders }), 404)
      await checked('other guest cannot rename', await other.patch(`/v1/conversations/${conversationId}`, {
        headers: otherMutationHeaders, data: { title: 'Forbidden rename' },
      }), 404)
      await checked('other guest cannot delete', await other.delete(`/v1/conversations/${conversationId}`, { headers: otherMutationHeaders }), 404)
      await checked('owner feedback positive control', await owner.post('/v1/feedback', {
        headers: mutationHeaders, data: { request_id: requestId, rating: 'like', categories: [] },
      }), 204)
      await checked('other session cannot mutate request feedback', await other.post('/v1/feedback', {
        headers: otherMutationHeaders, data: { request_id: requestId, rating: 'dislike', categories: [] },
      }), 404)
      await checked('hostile Origin rename rejected', await owner.patch(`/v1/conversations/${conversationId}`, {
        headers: { ...mutationHeaders, Origin: hostileOrigin }, data: { title: 'Forbidden origin rename' },
      }), 403)
      await checked('guest mutation missing CSRF rejected', await owner.patch(`/v1/conversations/${conversationId}`, {
        headers: ownerHeaders, data: { title: 'Forbidden missing CSRF rename' },
      }), 403)
      await checked('guest mutation invalid CSRF rejected', await owner.patch(`/v1/conversations/${conversationId}`, {
        headers: { ...mutationHeaders, 'x-csrf-token': 'invalid-test-token' }, data: { title: 'Forbidden CSRF rename' },
      }), 403)
      const finalList = await checked('owner still reads after hostile mutations', await owner.get('/v1/conversations', { headers: ownerHeaders }), 200)
      record('hostile mutations left owner conversation unchanged', (await finalList.json()).conversations.some(
        (item: { conversation_id?: string; title?: string }) => item.conversation_id === conversationId && item.title === title,
      ))
      await checked('oversized body rejected (source limit 32 KiB)', await owner.post('/v1/ask', {
        headers: mutationHeaders, data: { message: 'x'.repeat(64 * 1024), idempotency_key: randomUUID() },
      }), 413)
      await checked('malformed resource ID has controlled error', await owner.get('/v1/requests/not-a-uuid', { headers: ownerHeaders }), 404)
      completed = true
    } finally {
      // Revoke only sessions issued here; delete only the conversation returned
      // by our own successful admission. No browser/device cookie is persisted.
      if (owner && ownerCsrf && conversationId && uuidPattern.test(conversationId)) {
        try {
          const response = await owner.delete(`/v1/conversations/${conversationId}`, { headers: { ...ownerHeaders, 'x-csrf-token': ownerCsrf } })
          cleanup.push({ resource: 'own conversation', status: response.status(), completed: response.status() === 204 })
          record('own conversation cleanup', response.status() === 204, response.status())
        } catch { cleanup.push({ resource: 'own conversation', completed: false }); record('own conversation cleanup', false) }
      }
      for (const guest of guests) {
        try {
          const response = await guest.context.delete('/v1/session', { headers: { ...guest.headers, 'x-csrf-token': guest.csrf } })
          cleanup.push({ resource: `${guest.label} session`, status: response.status(), completed: response.status() === 204 })
          record(`${guest.label} session cleanup`, response.status() === 204, response.status())
        } catch { cleanup.push({ resource: `${guest.label} session`, completed: false }); record(`${guest.label} session cleanup`, false) }
      }
      // Dispose isolated jars; expired runtime rows are server-managed.
      for (const context of contexts) await context.dispose().catch(() => record('isolated context disposal', false))
      const reportPath = process.env.PENTEST_OUTPUT_DIR
        ? resolve(process.env.PENTEST_OUTPUT_DIR, 'guest-security-results.json')
        : testInfo.outputPath('guest-security-results.json')
      await mkdir(dirname(reportPath), { recursive: true })
      await writeFile(reportPath, JSON.stringify({
        suite: 'guest-security-v1', apiOrigin, frontendOrigin,
        status: !completed || testInfo.errors.length || rows.some(row => !row.passed) ? 'FAIL' : 'PASS',
        checks: rows, cleanup,
        constraints: ['Guest sqlite_demo policy only; no JWT test', 'Fresh identities and one greeting only', 'API authorization/CORS checks; not a browser SameSite test', 'No existing user data or credentials recorded', 'No per-request cancellation endpoint; mutation isolation uses feedback'],
      }, null, 2) + '\n', 'utf8')
      await testInfo.attach('guest-security-results', { path: reportPath, contentType: 'application/json' })
    }
  })
})
