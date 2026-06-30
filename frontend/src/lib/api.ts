import type { AnswerPayload, AskAccepted, AskRequest, Citation, FeedbackRating, RequestStage, SessionState } from '../types'

const API_BASE = import.meta.env.VITE_TRAFFIC_RAG_API_BASE?.replace(/\/$/, '') ?? ''
const MOCK_API = import.meta.env.VITE_TRAFFIC_RAG_MOCK !== 'false' && !API_BASE
const PUBLIC_HOST = import.meta.env.VITE_TRAFFIC_RAG_PUBLIC_HOST ?? 'hoidapgiaothong.pqt69.site'
const TURNSTILE_SITE_KEY = import.meta.env.VITE_TURNSTILE_SITE_KEY ?? ''

const EVENT_TYPES: RequestStage[] = [
  'accepted',
  'queued',
  'retrieving',
  'verifying_sources',
  'generating',
  'verifying_answer',
  'completed',
  'refused',
  'failed',
]
const POLL_INTERVAL_MS = 1200
const POLL_TIMEOUT_MS = 45000

export type ApiUsageStatus = {
  project_id: string
  model_id: string
  limits: { rpm: number; rpd: number; tpm: number | null }
  usage: {
    rpm: number
    rpd: number
    input_tpm: number
    daily_input_tokens: number
    daily_output_tokens: number
    daily_thought_tokens: number
    daily_total_tokens: number
  }
  utilization: { rpm: number; rpd: number; tpm?: number }
  alert_level: 'normal' | 'notice' | 'warning' | 'critical'
  minute_reset_at: number
  daily_reset_at: number
}

export class ApiRequestError extends Error {
  readonly status: number
  readonly kind: string

  constructor(status: number, kind: string, message: string) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
    this.kind = kind
  }
}

export async function getApiUsage(): Promise<ApiUsageStatus[]> {
  const response = await fetch('/ops/api-usage', {
    method: 'GET',
    credentials: 'include',
    headers: { accept: 'application/json' },
  })
  if (!response.ok) {
    throw new ApiRequestError(
      response.status,
      classifyStatus(response.status),
      `API usage failed (${response.status})`,
    )
  }
  const payload = (await response.json()) as { models?: ApiUsageStatus[] }
  return Array.isArray(payload.models) ? payload.models : []
}

export async function createSession(turnstileToken?: string): Promise<SessionState> {
  if (MOCK_API) {
    return {
      status: 'ready',
      csrfToken: 'mock-csrf',
      expiresAt: Date.now() / 1000 + 1800,
      mock: true,
    }
  }

  if (!TURNSTILE_SITE_KEY) {
    return {
      status: 'missing',
      message: 'Real API mode requires VITE_TURNSTILE_SITE_KEY before a browser session can be created.',
    }
  }

  if (!turnstileToken) {
    return {
      status: 'missing',
      message: 'Turnstile verification is required before creating a chat session.',
    }
  }

  try {
    const response = await fetch(`${API_BASE}/v1/session`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ turnstile_token: turnstileToken, action: 'chat_session' }),
    })
    if (!response.ok) {
      return { status: 'error', message: `Session rejected (${response.status})` }
    }
    const payload = (await response.json()) as { csrf_token: string; expires_at: number }
    return {
      status: 'ready',
      csrfToken: payload.csrf_token,
      expiresAt: payload.expires_at,
      mock: false,
    }
  } catch (error) {
    return { status: 'error', message: error instanceof Error ? error.message : 'Session failed' }
  }
}

export async function ask(session: Extract<SessionState, { status: 'ready' }>, request: AskRequest): Promise<AskAccepted> {
  if (MOCK_API) {
    return {
      requestId: `mock-${request.idempotencyKey}`,
      eventUrl: `/mock/events/${request.idempotencyKey}`,
    }
  }

  const response = await fetch(`${API_BASE}/v1/ask`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'content-type': 'application/json',
      'x-csrf-token': session.csrfToken,
    },
    body: JSON.stringify({
      conversation_id: request.conversationId,
      idempotency_key: request.idempotencyKey,
      message: request.message,
      context: request.context,
    }),
  })

  if (!response.ok) {
    const retryAfter = response.headers.get('retry-after')
    const suffix = retryAfter ? ` Thu lai sau ${retryAfter}s.` : ''
    throw new ApiRequestError(response.status, classifyStatus(response.status), `${response.status}${suffix}`)
  }

  const payload = (await response.json()) as { request_id: string; event_url: string }
  return { requestId: payload.request_id, eventUrl: payload.event_url }
}

export async function getRequestStatus(requestId: string): Promise<AnswerPayload> {
  if (MOCK_API || requestId.startsWith('mock-')) return mockAnswer()

  const response = await fetch(`${API_BASE}/v1/requests/${encodeURIComponent(requestId)}`, {
    method: 'GET',
    credentials: 'include',
  })

  if (!response.ok) {
    throw new ApiRequestError(response.status, classifyStatus(response.status), `Request status failed (${response.status})`)
  }

  return (await response.json()) as AnswerPayload
}

export async function pollRequestStatus(
  requestId: string,
  handlers: {
    onStage?: (stage: RequestStage) => void
    shouldStop?: () => boolean
  } = {},
): Promise<AnswerPayload> {
  const started = Date.now()

  while (!handlers.shouldStop?.()) {
    const payload = await getRequestStatus(requestId)
    const stage = normalizeStage(payload.status)
    if (stage) handlers.onStage?.(stage)
    if (stage === 'completed' || stage === 'refused' || stage === 'failed') return payload
    if (Date.now() - started > POLL_TIMEOUT_MS) {
      throw new ApiRequestError(408, 'poll_timeout', 'Qua thoi gian cho ket qua xac minh.')
    }
    await delay(POLL_INTERVAL_MS)
  }

  throw new ApiRequestError(499, 'request_cancelled', 'Da dung theo doi yeu cau.')
}

export function subscribeToRequest(
  eventUrl: string,
  handlers: {
    onStage: (stage: RequestStage) => void
    onCompleted: (payload: AnswerPayload) => void
    onError: (message: string) => void
  },
): () => void {
  if (MOCK_API || eventUrl.startsWith('/mock/')) {
    let closed = false
    const run = async () => {
      const stages: RequestStage[] = ['accepted', 'queued', 'retrieving', 'verifying_sources', 'generating', 'verifying_answer']
      for (const stage of stages) {
        if (closed) return
        handlers.onStage(stage)
        await delay(stage === 'queued' ? 420 : 280)
      }
      if (closed) return
      handlers.onStage('completed')
      handlers.onCompleted(mockAnswer())
    }
    void run()
    return () => {
      closed = true
    }
  }

  const events = new EventSource(resolveApiUrl(eventUrl), { withCredentials: true })
  for (const type of EVENT_TYPES) {
    events.addEventListener(type, (event) => {
      handlers.onStage(type)
      if (type === 'completed' || type === 'refused' || type === 'failed') {
        try {
          handlers.onCompleted(JSON.parse((event as MessageEvent).data || '{}') as AnswerPayload)
        } catch {
          handlers.onError('Khong doc duoc SSE payload.')
        } finally {
          events.close()
        }
      }
    })
  }
  events.onerror = () => {
    handlers.onError('Mat ket noi SSE hoac phien da het han.')
    events.close()
  }
  return () => events.close()
}

export async function submitFeedback(input: {
  requestId?: string
  csrfToken?: string
  rating: FeedbackRating
  categories?: string[]
  comment?: string
}): Promise<void> {
  if (MOCK_API) return
  const headers: Record<string, string> = { 'content-type': 'application/json' }
  if (input.csrfToken) headers['x-csrf-token'] = input.csrfToken
  const response = await fetch(`${API_BASE}/v1/feedback`, {
    method: 'POST',
    credentials: 'include',
    headers,
    body: JSON.stringify({
      requestId: input.requestId,
      request_id: input.requestId,
      rating: input.rating,
      categories: input.categories,
      comment: input.comment,
    }),
  })
  if (!response.ok) {
    throw new ApiRequestError(response.status, classifyStatus(response.status), `Feedback failed (${response.status})`)
  }
}

export function normalizeCitations(payload: AnswerPayload): Citation[] {
  const raw = payload.citations ?? []
  return raw.map((item, index) => {
    if (typeof item === 'string') {
      return {
        id: item,
        title: `Nguon ${index + 1}`,
        provision: item,
        verifierStatus: payload.source_verdict ?? 'verified',
      }
    }
    return {
      id: item.id,
      title: item.title ?? `Nguon ${index + 1}`,
      provision: item.provision,
        effectiveDate: item.effectiveDate ?? field<string>(item, 'effective_date'),
        verifierStatus: item.verifierStatus ?? field<string>(item, 'verifier_status') ?? payload.source_verdict ?? 'verified',
        excerpt: item.excerpt,
    }
  })
}

export function answerTextFromPayload(payload: AnswerPayload): string {
  const failed = payload.ok === false || payload.status === 'failed'
  const refused = payload.status === 'refused'
  return (
    payload.answer ||
    payload.error?.message ||
    (refused
      ? 'He thong tu choi tra loi vi chua du du lieu da xac minh hoac cau hoi nam ngoai pham vi an toan.'
      : failed
        ? 'He thong khong the tra loi an toan cho yeu cau nay. Vui long thu lai sau.'
        : '')
  )
}

export function userFacingError(error: unknown): string {
  if (error instanceof ApiRequestError) {
    if (error.status === 401) return 'Phien da het han hoac chua duoc xac thuc. Tao lai phien va gui lai cau hoi.'
    if (error.status === 403) return 'Phien bi tu choi boi CSRF, CORS hoac Turnstile. Kiem tra cau hinh public/API host.'
    if (error.status === 429) return `Hang doi dang day hoac vuot gioi han tan suat. ${error.message}`
    if (error.status === 503) return 'Provider hoac runtime tam thoi khong san sang. He thong da fail closed.'
    return `Yeu cau that bai: ${error.message}`
  }
  if (!navigator.onLine) return 'Trinh duyet dang offline. Kiem tra ket noi roi thu lai.'
  return error instanceof Error ? error.message : 'Yeu cau that bai.'
}

export function apiModeLabel(): string {
  if (MOCK_API) return 'Local mock'
  try {
    return `API ${new URL(API_BASE).host || PUBLIC_HOST}`
  } catch {
    return `API ${PUBLIC_HOST}`
  }
}

export function isSessionExpired(session: SessionState): boolean {
  return session.status === 'ready' && !session.mock && session.expiresAt * 1000 <= Date.now() + 30000
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

function classifyStatus(status: number): string {
  if (status === 401) return 'session'
  if (status === 403) return 'forbidden'
  if (status === 429) return 'queue_or_rate_limit'
  if (status === 503) return 'runtime_unavailable'
  return 'http_error'
}

function normalizeStage(status?: string): RequestStage | undefined {
  return EVENT_TYPES.find((stage) => stage === status)
}

function resolveApiUrl(pathOrUrl: string): string {
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl
  return `${API_BASE}${pathOrUrl.startsWith('/') ? pathOrUrl : `/${pathOrUrl}`}`
}

function field<T>(item: Citation, key: string): T | undefined {
  return (item as unknown as Record<string, T | undefined>)[key]
}

function mockAnswer(): AnswerPayload {
  return {
    ok: true,
    status: 'completed',
    answer:
      'Theo du lieu mau, cau tra loi chi nen duoc hien thi sau khi truy xuat, kiem tra nguon va kiem tra trich dan hoan tat. Khi ket noi API that, noi dung nay se duoc thay bang cau tra loi da xac minh.',
    citations: [
      {
        id: 'LAW-TTATGTDB-2024:57',
        title: 'Luat Trat tu, an toan giao thong duong bo 2024',
        provision: 'Dieu 57',
        effectiveDate: '2025-01-01',
        verifierStatus: 'passed',
        excerpt: 'Nguon mau dung de kiem tra citation panel va effective date.',
      },
      {
        id: 'ND-168-2024:6',
        title: 'Nghi dinh 168/2024/ND-CP',
        provision: 'Dieu 6',
        effectiveDate: '2025-01-01',
        verifierStatus: 'passed',
      },
    ],
    source_verdict: 'passed',
    safe_trace_id: 'mock-trace-verified',
    meta: { retrieved_chunk_ids: ['LAW-TTATGTDB-2024:57', 'ND-168-2024:6'] },
    error: null,
  }
}
