import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  answerTextFromPayload,
  mergeCitationDetails,
  normalizeCitations,
  resolveCitations,
} from './api'
import type { AnswerPayload } from '../types'

afterEach(() => {
  vi.unstubAllEnvs()
  vi.restoreAllMocks()
  vi.resetModules()
})

describe('normalizeCitations', () => {
  it('maps string citations into inspectable source records', () => {
    const citations = normalizeCitations({
      citations: ['chunk-1'],
      source_verdict: 'passed',
    })

    expect(citations[0]).toMatchObject({
      id: 'chunk-1',
      provision: 'chunk-1',
      verifierStatus: 'passed',
    })
  })

  it('formats structured legal citation IDs for display without changing the raw id', () => {
    const citations = normalizeCitations({
      citations: ['ND-168-2024::dieu_12::khoan_5::diem_a::0287'],
      source_verdict: 'passed',
    })

    expect(citations[0]).toMatchObject({
      id: 'ND-168-2024::dieu_12::khoan_5::diem_a::0287',
      title: 'Nghị định 168/2024/NĐ-CP',
      provision: 'Điều 12, khoản 5, điểm a',
    })
  })

  it('maps snake_case citation metadata from backend payloads', () => {
    const citations = normalizeCitations({
      citations: [
        {
          id: 'chunk-2',
          title: 'Van ban mau',
          provision: 'Dieu 6',
          effective_date: '2025-01-01',
          effective_date_verified: true,
          verifier_status: 'passed',
        } as never,
      ],
    })

    expect(citations[0]).toMatchObject({
      effectiveDate: '2025-01-01',
      effectiveDateVerified: true,
      verifierStatus: 'passed',
    })
  })

  it('merges resolved citation details without changing citation order', () => {
    const merged = mergeCitationDetails(
      [{ id: 'chunk-1', provision: 'chunk-1' }, { id: 'chunk-2', provision: 'chunk-2' }],
      [{ id: 'chunk-2', title: 'Van ban 2', fullText: 'Nguyen van 2' }],
    )

    expect(merged.map((citation) => citation.id)).toEqual(['chunk-1', 'chunk-2'])
    expect(merged[0]).toMatchObject({ provision: 'chunk-1', sourceUnavailable: true })
    expect(merged[1]).toMatchObject({ title: 'Van ban 2', fullText: 'Nguyen van 2' })
  })

  it('marks unresolved citations unavailable by exact ID only', () => {
    const merged = mergeCitationDetails(
      [{ id: 'chunk-1', provision: 'chunk-1' }, { id: 'chunk-10', provision: 'chunk-10' }],
      [{ id: 'chunk-10', title: 'Dung ID', fullText: 'Noi dung dung ID' }, { id: '', title: 'Bo qua' }],
    )

    expect(merged).toMatchObject([
      { id: 'chunk-1', sourceUnavailable: true },
      { id: 'chunk-10', title: 'Dung ID', sourceUnavailable: false },
    ])
  })
})

describe('resolveCitations', () => {
  it('sends only citation IDs and maps backend detail fields', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      citations: [{
        id: 'LAW-TEST::dieu_6::0001',
        doc_id: 'LAW-TEST',
        title: 'Luật kiểm thử',
        official_symbol: '01/2026/QH-TEST',
        provision: 'Điều 6 khoản 5 điểm d',
        text: 'Nội dung điều khoản.',
        content_hash: 'sha256:testhash',
        corpus_version: 'corpus-test',
        verifier_status: 'passed',
        effective_date_verified: true,
      }],
      missing: [],
    })))
    vi.stubGlobal('fetch', fetchMock)

    await expect(resolveCitations(['LAW-TEST::dieu_6::0001'])).resolves.toMatchObject([
      {
        id: 'LAW-TEST::dieu_6::0001',
        docId: 'LAW-TEST',
        officialSymbol: '01/2026/QH-TEST',
        text: 'Nội dung điều khoản.',
        contentHash: 'sha256:testhash',
        corpusVersion: 'corpus-test',
        verifierStatus: 'passed',
        effectiveDateVerified: true,
      },
    ])

    expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining('/v1/citations/resolve'), {
      method: 'POST',
      credentials: 'include',
      headers: {
        accept: 'application/json',
        'content-type': 'application/json',
        'x-tab-id': expect.any(String),
      },
      body: JSON.stringify({ citation_ids: ['LAW-TEST::dieu_6::0001'] }),
    })
    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(Object.keys(body)).toEqual(['citation_ids'])
    expect(body).not.toHaveProperty('answer')
    expect(body).not.toHaveProperty('message')
    expect(body).not.toHaveProperty('question')
  })
})

describe('commercial APIs', () => {
  it('loads public plan catalog without auth headers', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      currency: 'VND',
      plans: [],
      cache: { version: 'plans-test', max_age_seconds: 300 },
    })))
    vi.stubGlobal('fetch', fetchMock)

    const { loadPlanCatalog } = await import('./api')
    await expect(loadPlanCatalog()).resolves.toMatchObject({ currency: 'VND' })

    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/plans', {
      method: 'GET',
      credentials: 'include',
      headers: { accept: 'application/json' },
    })
  })

  it('loads account plan with bearer credentials', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      current_plan_code: 'free',
      status: 'active',
      current_period_end: null,
      entitlements: { questions_per_day: 20 },
      eligible_promotions: [],
      catalog_version: 'plans-test',
      price: null,
    })))
    vi.stubGlobal('fetch', fetchMock)

    const { loadAccountPlan, setSupabaseAccessToken } = await import('./api')
    setSupabaseAccessToken('jwt-value')
    await expect(loadAccountPlan()).resolves.toMatchObject({ current_plan_code: 'free' })

    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/account/plan', {
      method: 'GET',
      credentials: 'include',
      headers: {
        accept: 'application/json',
        authorization: 'Bearer jwt-value',
        'x-tab-id': expect.stringMatching(/^[0-9a-f-]{36}$/),
      },
    })
  })

  it('validates promotions without sending client-side price fields', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      valid: true,
      promotion_id: 'promo_gproad20',
      display_label: 'Giam 20%',
    })))
    vi.stubGlobal('fetch', fetchMock)

    const { setSupabaseAccessToken, validatePromotion } = await import('./api')
    setSupabaseAccessToken('jwt-value')
    await validatePromotion('GPROAD20', 'pro', 'month', 'csrf-value')

    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/promotions/validate', {
      method: 'POST',
      credentials: 'include',
      headers: {
        accept: 'application/json',
        'content-type': 'application/json',
        'x-csrf-token': 'csrf-value',
        authorization: 'Bearer jwt-value',
      },
      body: expect.any(String),
    })
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      coupon_code: 'GPROAD20',
      target_plan_code: 'pro',
      billing_interval: 'month',
    })
  })

  it('creates checkout intents without trusting price fields', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      status: 'not_available',
      message: 'Coming soon',
      checkout_id: 'chk_test',
      idempotency_replayed: false,
    })))
    vi.stubGlobal('fetch', fetchMock)

    const { createCheckout, setSupabaseAccessToken } = await import('./api')
    setSupabaseAccessToken('jwt-value')
    await createCheckout('pro', 'month', 'csrf-value', 'promo_gproad20', 'checkout-1')

    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/billing/checkout', {
      method: 'POST',
      credentials: 'include',
      headers: {
        accept: 'application/json',
        'content-type': 'application/json',
        'x-csrf-token': 'csrf-value',
        authorization: 'Bearer jwt-value',
      },
      body: expect.any(String),
    })
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      target_plan_code: 'pro',
      billing_interval: 'month',
      promotion_id: 'promo_gproad20',
      idempotency_key: 'checkout-1',
    })
  })
})

describe('answerTextFromPayload', () => {
  it('uses a controlled refused fallback when no answer is present', () => {
    expect(answerTextFromPayload({ status: 'refused' })).toContain('từ chối trả lời')
  })

  it('prefers the typed refusal message over the legacy generic fallback', () => {
    expect(answerTextFromPayload({
      ok: false,
      status: 'refused',
      outcome: {
        category: 'refusal',
        type: 'corpus_gap',
        reason_code: 'corpus_document_missing',
        retryable: true,
        user_action: 'rephrase_or_view_scope',
        user_message: 'Bộ tài liệu hiện tại chưa đủ căn cứ.',
      },
    })).toBe('Bộ tài liệu hiện tại chưa đủ căn cứ.')
  })

  it('uses a controlled failed fallback when no answer is present', () => {
    expect(answerTextFromPayload({ status: 'failed', ok: false })).toContain('không thể trả lời an toàn')
  })
})

describe('session and ask API', () => {
  it('creates a mock session without secrets in local mode', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', '')
    vi.stubEnv('VITE_TRAFFIC_RAG_MOCK', '')

    const { createSession: createMockSession } = await import('./api')
    await expect(createMockSession()).resolves.toMatchObject({
      status: 'ready',
      csrfToken: 'mock-csrf',
      mock: true,
    })
  })

  it('lets explicit mock mode override a configured API base for local smoke tests', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    vi.stubEnv('VITE_TRAFFIC_RAG_MOCK', 'true')

    const { createSession: createMockSession } = await import('./api')
    await expect(createMockSession()).resolves.toMatchObject({
      status: 'ready',
      csrfToken: 'mock-csrf',
      mock: true,
    })
  })

  it('sends ask requests with credentials, csrf, idempotency, and no client-built context', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({
        request_id: 'req-1',
        event_url: '/v1/requests/req-1/events',
        conversation_id: 'conversation-1',
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const { ask } = await import('./api')
    await expect(
      ask(
        { status: 'ready', csrfToken: 'csrf-1', expiresAt: 9999999999, mock: false },
        {
          conversationId: 'thread-1',
          idempotencyKey: 'msg-1',
          message: 'question',
        },
      ),
    ).resolves.toEqual({
      requestId: 'req-1',
      eventUrl: '/v1/requests/req-1/events',
      conversationId: 'conversation-1',
    })

    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/ask', {
      method: 'POST',
      credentials: 'include',
      headers: {
        'content-type': 'application/json',
        'x-csrf-token': 'csrf-1',
        'x-tab-id': expect.stringMatching(/^[0-9a-f-]{36}$/),
      },
      body: JSON.stringify({
        conversation_id: 'thread-1',
        idempotency_key: 'msg-1',
        message: 'question',
      }),
    })
    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(Object.keys(body).sort()).toEqual(['conversation_id', 'idempotency_key', 'message'])
    expect(body).not.toHaveProperty('context')
    expect(body).not.toHaveProperty('messages')
    expect(body).not.toHaveProperty('model_id')
    expect(body).not.toHaveProperty('task_role')
    expect(body).not.toHaveProperty('user_id')
    expect(body).not.toHaveProperty('memory')
    expect(body).not.toHaveProperty('slot')
  })

  it('omits conversation_id when the caller has no server conversation id yet', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({
        request_id: 'req-new-chat',
        event_url: '/v1/requests/req-new-chat/events',
        conversation_id: 'conversation-1',
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const { ask } = await import('./api')
    await ask(
      { status: 'ready', csrfToken: 'csrf-1', expiresAt: 9999999999, mock: false },
      {
        idempotencyKey: 'msg-new-chat',
        message: 'first question',
      },
    )

    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(body).toEqual({
      idempotency_key: 'msg-new-chat',
      message: 'first question',
    })
    expect(body).not.toHaveProperty('conversation_id')
  })

  it('sends selected client tags as untrusted ask metadata', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({
        request_id: 'req-tags',
        event_url: '/v1/requests/req-tags/events',
        conversation_id: 'conversation-1',
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const { ask } = await import('./api')
    await ask(
      { status: 'ready', csrfToken: 'csrf-1', expiresAt: 9999999999, mock: false },
      {
        idempotencyKey: 'msg-tags',
        message: 'nộp phạt ở đâu?',
        clientTags: ['motorbike', 'driver_points'],
      },
    )

    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(body.client_tags).toEqual(['motorbike', 'driver_points'])
  })

  it.each([
    ['answer', { clarification_id: 'clarify-1', clarification_action: 'answer' }],
    ['cancel', { clarification_id: 'clarify-1', clarification_action: 'cancel' }],
    ['new_question', { clarification_id: 'clarify-1', clarification_action: 'new_question' }],
  ] as const)('sends exact clarification %s ask payload', async (action, expectedClarificationFields) => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({
        request_id: 'req-clarify',
        event_url: '/v1/requests/req-clarify/events',
        conversation_id: 'conversation-1',
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const { ask } = await import('./api')
    await ask(
      { status: 'ready', csrfToken: 'csrf-1', expiresAt: 9999999999, mock: false },
      {
        conversationId: 'conversation-1',
        idempotencyKey: `msg-${action}`,
        message: action === 'new_question' ? 'new question' : 'clarifying reply',
        clarificationId: 'clarify-1',
        clarificationAction: action,
      },
    )

    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(Object.keys(body).sort()).toEqual([
      'clarification_action',
      'clarification_id',
      'conversation_id',
      'idempotency_key',
      'message',
    ])
    expect(body).toEqual({
      conversation_id: 'conversation-1',
      idempotency_key: `msg-${action}`,
      message: action === 'new_question' ? 'new question' : 'clarifying reply',
      ...expectedClarificationFields,
    })
  })
})

describe('ops API usage', () => {
  it('loads protected usage rows without sending provider credentials', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    vi.stubEnv('VITE_TRAFFIC_RAG_OPS_BASE', 'https://ops.example.test')
    vi.resetModules()
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({
        models: [{
          project_id: 'project-a',
          model_id: 'gemini-3.1-flash-lite',
          limits: { rpm: 12, rpd: 450, tpm: 225000 },
          usage: {
            rpm: 4,
            rpd: 120,
            input_tpm: 1200,
            daily_input_tokens: 40000,
            daily_output_tokens: 8000,
            daily_thought_tokens: 3000,
            daily_total_tokens: 51000,
          },
          utilization: { rpm: 0.3333, rpd: 0.2667, tpm: 0.0053 },
          alert_level: 'normal',
          minute_reset_at: 1,
          daily_reset_at: 2,
        }],
      }), { status: 200 }),
    )

    const { getApiUsage } = await import('./api')
    await expect(getApiUsage()).resolves.toHaveLength(1)
    expect(fetchMock).toHaveBeenCalledWith('https://ops.example.test/ops/api-usage', {
      method: 'GET',
      credentials: 'include',
      headers: { accept: 'application/json' },
    })
  })
})

describe('authenticated conversation history', () => {
  it('loads and maps owner-scoped conversations with the bearer token', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      conversations: [{
        conversation_id: 'conversation-1',
        title: 'Muc phat',
        created_at: '2026-06-30T00:00:00Z',
        updated_at: '2026-06-30T01:00:00Z',
      }],
      next_cursor: null,
    })))
    vi.stubGlobal('fetch', fetchMock)

    const historyApi = await import('./api')
    historyApi.setSupabaseAccessToken('jwt-value')
    await expect(historyApi.loadConversations()).resolves.toMatchObject([
      { id: 'conversation-1', title: 'Muc phat', messages: [] },
    ])
    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/conversations', {
      method: 'GET',
      credentials: 'include',
      headers: {
        accept: 'application/json',
        authorization: 'Bearer jwt-value',
        'x-tab-id': expect.stringMatching(/^[0-9a-f-]{36}$/),
      },
    })
  })

  it('lets the backend select guest or authenticated history from the request', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      conversations: [],
      next_cursor: null,
    })))
    vi.stubGlobal('fetch', fetchMock)
    const historyApi = await import('./api')
    historyApi.setSupabaseAccessToken(null)
    await expect(historyApi.loadConversations()).resolves.toEqual([])
    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/conversations', {
      method: 'GET',
      credentials: 'include',
      headers: {
        accept: 'application/json',
        'x-tab-id': expect.stringMatching(/^[0-9a-f-]{36}$/),
      },
    })
  })

  it('sends title-only patches with bearer and csrf credentials', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      conversation_id: 'conversation-1',
      title: 'Ten moi',
      created_at: 1,
      updated_at: 2,
    })))
    vi.stubGlobal('fetch', fetchMock)

    const historyApi = await import('./api')
    historyApi.setSupabaseAccessToken('jwt-value')
    await historyApi.renameConversation('conversation-1', 'Ten moi', 'csrf-value')
    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/conversations/conversation-1', {
      method: 'PATCH',
      credentials: 'include',
      headers: {
        accept: 'application/json',
        authorization: 'Bearer jwt-value',
        'content-type': 'application/json',
        'x-csrf-token': 'csrf-value',
        'x-tab-id': expect.stringMatching(/^[0-9a-f-]{36}$/),
      },
      body: JSON.stringify({ title: 'Ten moi' }),
    })
  })

  it('deletes conversations with bearer credentials without requiring csrf', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }))
    vi.stubGlobal('fetch', fetchMock)

    const historyApi = await import('./api')
    historyApi.setSupabaseAccessToken('jwt-value')
    await historyApi.deleteConversation('conversation-1')
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/v1\/conversations\/conversation-1$/)
    expect(fetchMock.mock.calls[0][1]).toEqual({
      method: 'DELETE',
      credentials: 'include',
      headers: {
        accept: 'application/json',
        authorization: 'Bearer jwt-value',
        'x-tab-id': expect.stringMatching(/^[0-9a-f-]{36}$/),
      },
    })
  })
})

describe('request status, errors, and feedback API', () => {
  it('fetches request status with credentials in real API mode', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ status: 'completed', answer: 'done' }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const { getRequestStatus } = await import('./api')
    const payload = await getRequestStatus('request 1')

    expect(payload).toMatchObject({ status: 'completed', answer: 'done' })
    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/requests/request%201', {
      method: 'GET',
      credentials: 'include',
    })
  })

  it('polls until a terminal request status', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: () => Promise.resolve({ status: 'completed', answer: 'done' }),
      }),
    )

    const { pollRequestStatus } = await import('./api')
    const stages: string[] = []
    const payload = await pollRequestStatus('request-2', { onStage: (stage) => stages.push(stage) })

    expect(payload.answer).toBe('done')
    expect(stages).toEqual(['completed'])
  })

  it('uses backend stage for polling progress and unwraps terminal result payloads', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ status: 'processing', stage: 'generating' }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({
          request_id: 'request-stage',
          status: 'completed',
          stage: 'completed',
          result: { ok: true, answer: 'done from result', citations: ['LAW-1'] },
        }),
      })
    vi.stubGlobal('fetch', fetchMock)

    const { pollRequestStatus } = await import('./api')
    const stages: string[] = []
    const payload = await pollRequestStatus('request-stage', { onStage: (stage) => stages.push(stage) })

    expect(payload.answer).toBe('done from result')
    expect(payload.citations).toEqual(['LAW-1'])
    expect(stages).toEqual(['generating', 'completed'])
  })

  it('polls until a needs_clarification user-action payload', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: () => Promise.resolve({
          status: 'clarification_pending',
          stage: 'needs_clarification',
          request_id: 'request-clarify',
          clarification: {
            clarification_id: 'clarify-1',
            question: 'Ban dang hoi ve loai xe nao?',
            choices: [{ value: 'motorcycle', label: 'Xe may' }],
          },
        }),
      }),
    )

    const { pollRequestStatus } = await import('./api')
    const stages: string[] = []
    const payload = await pollRequestStatus('request-clarify', { onStage: (stage) => stages.push(stage) })

    expect(payload.status).toBe('clarification_pending')
    expect(payload.clarification?.clarification_id).toBe('clarify-1')
    expect(stages).toEqual(['needs_clarification'])
  })

  it('stops polling on a malformed clarification status so the UI can fail safely', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({
          status: 'clarification_pending',
          stage: 'needs_clarification',
          request_id: 'request-malformed-clarify',
          answer: 'Ban vui long bo sung loai phuong tien.',
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve({ status: 'completed', answer: 'should not be polled' }),
      })
    vi.stubGlobal('fetch', fetchMock)

    const { pollRequestStatus } = await import('./api')
    const payload = await pollRequestStatus('request-malformed-clarify')

    expect(payload.status).toBe('clarification_pending')
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it.each(['refused', 'failed', 'expired', 'cancelled', 'rejected'])('polls until terminal %s status', async (status) => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: () => Promise.resolve({ status }),
      }),
    )

    const { pollRequestStatus } = await import('./api')
    const payload = await pollRequestStatus(`request-${status}`)

    expect(payload.status).toBe(status)
  })

  it('subscribes to the BE-16 status SSE event and completes from payload status', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const listeners = new Map<string, (event: MessageEvent) => void>()
    const close = vi.fn()
    const EventSourceMock = vi.fn(function EventSourceMock(this: {
      addEventListener: (type: string, listener: (event: MessageEvent) => void) => void
      close: () => void
      onerror: null
    }) {
      this.addEventListener = vi.fn((type: string, listener: (event: MessageEvent) => void) => {
        listeners.set(type, listener)
      })
      this.close = close
      this.onerror = null
    })
    vi.stubGlobal('EventSource', EventSourceMock)

    const { subscribeToRequest } = await import('./api')
    const stages: string[] = []
    const completed: unknown[] = []
    subscribeToRequest('/v1/requests/request-sse/events', {
      onStage: (stage) => stages.push(stage),
      onCompleted: (payload) => completed.push(payload),
      onError: (message) => {
        throw new Error(message)
      },
    })

    expect(EventSourceMock).toHaveBeenCalledWith('https://api.example.test/v1/requests/request-sse/events', {
      withCredentials: true,
    })
    expect([...listeners.keys()]).toEqual(['status'])

    listeners.get('status')?.(new MessageEvent('status', {
      data: JSON.stringify({
        request_id: 'request-sse',
        status: 'completed',
        stage: 'completed',
        result: { ok: true, answer: 'done over sse' },
      }),
    }))

    expect(stages).toEqual(['completed'])
    expect(completed).toMatchObject([{ status: 'completed', answer: 'done over sse' }])
    expect(close).toHaveBeenCalled()
  })

  it('completes SSE on a malformed clarification status so the UI can fail safely', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const listeners = new Map<string, (event: MessageEvent) => void>()
    const close = vi.fn()
    const EventSourceMock = vi.fn(function EventSourceMock(this: {
      addEventListener: (type: string, listener: (event: MessageEvent) => void) => void
      close: () => void
      onerror: null
    }) {
      this.addEventListener = vi.fn((type: string, listener: (event: MessageEvent) => void) => {
        listeners.set(type, listener)
      })
      this.close = close
      this.onerror = null
    })
    vi.stubGlobal('EventSource', EventSourceMock)

    const { subscribeToRequest } = await import('./api')
    const completed: AnswerPayload[] = []
    subscribeToRequest('/v1/requests/request-malformed-sse/events', {
      onStage: vi.fn(),
      onCompleted: (payload) => completed.push(payload),
      onError: (message) => {
        throw new Error(message)
      },
    })

    listeners.get('status')?.(new MessageEvent('status', {
      data: JSON.stringify({
        request_id: 'request-malformed-sse',
        status: 'clarification_pending',
        stage: 'needs_clarification',
        answer: 'Ban vui long bo sung loai phuong tien.',
      }),
    }))

    expect(completed).toHaveLength(1)
    expect(completed[0].status).toBe('clarification_pending')
    expect(close).toHaveBeenCalledTimes(1)
  })

  it('completes SSE when stage is terminal even without a terminal status field', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const listeners = new Map<string, (event: MessageEvent) => void>()
    const close = vi.fn()
    const EventSourceMock = vi.fn(function EventSourceMock(this: {
      addEventListener: (type: string, listener: (event: MessageEvent) => void) => void
      close: () => void
      onerror: null
    }) {
      this.addEventListener = vi.fn((type: string, listener: (event: MessageEvent) => void) => {
        listeners.set(type, listener)
      })
      this.close = close
      this.onerror = null
    })
    vi.stubGlobal('EventSource', EventSourceMock)

    const { subscribeToRequest } = await import('./api')
    const completed: AnswerPayload[] = []
    const onError = vi.fn()
    subscribeToRequest('/v1/requests/request-stage-terminal/events', {
      onStage: vi.fn(),
      onCompleted: (payload) => completed.push(payload),
      onError,
    })

    listeners.get('status')?.(new MessageEvent('status', {
      data: JSON.stringify({
        request_id: 'request-stage-terminal',
        status: 'processing',
        stage: 'refused',
        answer: 'Tu choi.',
      }),
    }))

    expect(completed).toHaveLength(1)
    expect(completed[0].stage).toBe('refused')
    expect(close).toHaveBeenCalledTimes(1)
    expect(onError).not.toHaveBeenCalled()
  })

  it('triggers SSE error fallback on idle stream timeout and deduplicates callbacks', async () => {
    vi.useFakeTimers()
    try {
      vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
      const close = vi.fn()
      const instances: Array<{
        addEventListener: (type: string, listener: (event: MessageEvent) => void) => void
        close: () => void
        onerror: (() => void) | null
      }> = []
      const EventSourceMock = vi.fn(function EventSourceMock(this: {
        addEventListener: (type: string, listener: (event: MessageEvent) => void) => void
        close: () => void
        onerror: (() => void) | null
      }) {
        this.addEventListener = vi.fn()
        this.close = close
        this.onerror = null
        instances.push(this)
      })
      vi.stubGlobal('EventSource', EventSourceMock)

      const { subscribeToRequest } = await import('./api')
      const onError = vi.fn()
      subscribeToRequest('/v1/requests/request-sse-timeout/events', {
        onStage: vi.fn(),
        onCompleted: vi.fn(),
        onError,
      })

      vi.advanceTimersByTime(65_000)
      instances[0]?.onerror?.()

      expect(onError).toHaveBeenCalledTimes(1)
      expect(close).toHaveBeenCalledTimes(1)
    } finally {
      vi.useRealTimers()
    }
  })

  it('returns an empty list when normalizeCitations receives a non-array citations value', async () => {
    const { normalizeCitations: norm } = await import('./api')
    expect(norm({ citations: 'unexpected-string' as unknown as string[] })).toEqual([])
  })

  it('sends authenticated message-scoped feedback without forbidden identifiers', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal('fetch', fetchMock)

    const { setSupabaseAccessToken, submitFeedback } = await import('./api')
    setSupabaseAccessToken('jwt-value')
    await submitFeedback({
      messageId: 'message-1',
      csrfToken: 'csrf-1',
      rating: 'like',
      categories: ['helpful'],
    })

    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/feedback', {
      method: 'POST',
      credentials: 'include',
      headers: {
        authorization: 'Bearer jwt-value',
        'content-type': 'application/json',
        'x-csrf-token': 'csrf-1',
      },
      body: JSON.stringify({
        message_id: 'message-1',
        rating: 'like',
        categories: ['helpful'],
        comment: undefined,
      }),
    })
    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(Object.keys(body).sort()).toEqual(['categories', 'message_id', 'rating'])
    expect(body).not.toHaveProperty('conversation_id')
    expect(body).not.toHaveProperty('request_id')
    expect(body).not.toHaveProperty('user_id')
    expect(body).not.toHaveProperty('model_id')
    expect(body).not.toHaveProperty('task_role')
  })

  it('sends guest feedback once using the session-owned request id', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal('fetch', fetchMock)

    const { setSupabaseAccessToken, submitFeedback } = await import('./api')
    setSupabaseAccessToken(null)
    await submitFeedback({
      requestId: '8999a1ea-88ab-46a5-abc9-795000000001',
      csrfToken: 'csrf-guest',
      rating: 'like',
      categories: ['helpful'],
    })

    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/feedback', expect.objectContaining({
      method: 'POST',
      credentials: 'include',
      headers: {
        'content-type': 'application/json',
        'x-csrf-token': 'csrf-guest',
      },
      body: JSON.stringify({
        request_id: '8999a1ea-88ab-46a5-abc9-795000000001',
        rating: 'like',
        categories: ['helpful'],
      }),
    }))
  })

  it('resolves citation detail through the backend only', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      citations: [{
        id: 'chunk-1',
        doc_id: 'LAW-1',
        title: 'Van ban 1',
        official_symbol: '01/2026/QH',
        provision: 'Dieu 6 khoan 5 diem d',
        text: 'Nguyen van diem d',
        content_hash: 'sha256:test',
        corpus_version: 'corpus-v1-test',
      }],
      missing: [],
    })))
    vi.stubGlobal('fetch', fetchMock)

    const { resolveCitations } = await import('./api')
    await expect(resolveCitations(['chunk-1', 'chunk-1'])).resolves.toMatchObject([
      {
        id: 'chunk-1',
        docId: 'LAW-1',
        officialSymbol: '01/2026/QH',
        fullText: 'Nguyen van diem d',
      },
    ])
    expect(fetchMock).toHaveBeenCalledWith('https://api.example.test/v1/citations/resolve', {
      method: 'POST',
      credentials: 'include',
      headers: { 'content-type': 'application/json', accept: 'application/json', 'x-tab-id': expect.any(String) },
      body: JSON.stringify({ citation_ids: ['chunk-1'] }),
    })
    expect(Object.keys(JSON.parse(fetchMock.mock.calls[0][1].body))).toEqual(['citation_ids'])
  })

  it('surfaces feedback failures without returning a successful acknowledgement', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 503 }))

    const { submitFeedback } = await import('./api')

    const { setSupabaseAccessToken } = await import('./api')
    setSupabaseAccessToken('jwt-value')

    await expect(submitFeedback({ messageId: 'message-1', rating: 'dislike' })).rejects.toMatchObject({
      status: 503,
      kind: 'runtime_unavailable',
    })
  })

  it.each([
    [400, 'Nội dung chưa thể gửi', true, false],
    [422, 'Nội dung chưa thể gửi', true, false],
    [401, 'xác minh lại', true, true],
    [403, 'xác minh lại', true, true],
    [429, 'tiếp nhận nhiều câu hỏi', true, false],
    [503, 'tạm thời chưa thể trả lời an toàn', true, false],
  ])('maps HTTP %i into a product recovery state', async (status, expected, preserveComposer, requiresSessionRecovery) => {
    const { ApiRequestError, userFacingErrorState } = await import('./api')
    const recovery = userFacingErrorState(new ApiRequestError(status, 'kind', `${status}`))

    expect(recovery.message).toContain(expected)
    expect(recovery.preserveComposer).toBe(preserveComposer)
    expect(recovery.requiresSessionRecovery).toBe(requiresSessionRecovery)
    expect(recovery.message).not.toMatch(/CSRF|CORS|provider|fail closed/i)
  })

  it('maps disabled backend history to a history-specific recovery message', async () => {
    vi.stubEnv('VITE_TRAFFIC_RAG_API_BASE', 'https://api.example.test')
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'history unavailable' }), { status: 503 }),
    ))

    const historyApi = await import('./api')
    historyApi.setSupabaseAccessToken('jwt-value')

    await expect(historyApi.loadConversations()).rejects.toMatchObject({
      status: 503,
      kind: 'history_unavailable',
    })

    try {
      await historyApi.loadConversations()
    } catch (error) {
      expect(historyApi.userFacingError(error)).toContain('Lịch sử hội thoại chưa được bật')
    }
  })
})
