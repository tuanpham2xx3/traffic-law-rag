import type {
  AnswerPayload,
  AskAccepted,
  AskRequest,
  ChatMessage,
  Citation,
  Conversation,
  FeedbackCategory,
  FeedbackRating,
  RequestStage,
  SessionState,
} from '../types'
import { displayTextFromCitationId } from './citationDisplay'

export function validatePublicApiBase(rawValue: string | undefined, mode: string): string {
  const value = (rawValue ?? '').trim().replace(/\/$/, '')
  if (!value) {
    if (mode === 'production') throw new Error('Production API base is required')
    return ''
  }

  let parsed: URL
  try {
    parsed = new URL(value)
  } catch {
    throw new Error('Production API base must be a valid URL')
  }
  if (parsed.username || parsed.password) {
    throw new Error('Production API base must not contain credentials')
  }
  if (mode === 'production') {
    const host = parsed.hostname.toLowerCase()
    const privateHost =
      host === 'localhost' ||
      host === '::1' ||
      host.endsWith('.local') ||
      /^127\./.test(host) ||
      /^10\./.test(host) ||
      /^192\.168\./.test(host) ||
      /^172\.(?:1[6-9]|2\d|3[01])\./.test(host)
    if (parsed.protocol !== 'https:' || privateHost) {
      throw new Error('Production API base must use public HTTPS')
    }
  }
  return value
}

const API_BASE = validatePublicApiBase(import.meta.env.VITE_TRAFFIC_RAG_API_BASE, import.meta.env.MODE)
const OPS_BASE =
  import.meta.env.VITE_TRAFFIC_RAG_OPS_BASE?.replace(/\/$/, '') ||
  (import.meta.env.VITE_TRAFFIC_RAG_OPS_HOST ? `https://${import.meta.env.VITE_TRAFFIC_RAG_OPS_HOST}` : '')
const EXPLICIT_MOCK_API = import.meta.env.VITE_TRAFFIC_RAG_MOCK === 'true'
// Keep the no-config mock convenient for local Vitest/dev runs, but never let
// a production build silently pretend that the backend is healthy.
const MOCK_API =
  EXPLICIT_MOCK_API ||
  (import.meta.env.MODE !== 'production' && import.meta.env.VITE_TRAFFIC_RAG_MOCK !== 'false' && !API_BASE)
const PUBLIC_HOST = import.meta.env.VITE_TRAFFIC_RAG_PUBLIC_HOST ?? 'pl.tuanpq.com'

const EVENT_TYPES: RequestStage[] = [
  'accepted',
  'queued',
  'retrieving',
  'verifying_sources',
  'generating',
  'verifying_answer',
  'needs_clarification',
  'completed',
  'refused',
  'failed',
  'expired',
  'cancelled',
  'rejected',
]
const TERMINAL_STATUSES = new Set(['completed', 'refused', 'failed', 'expired', 'cancelled', 'rejected'])
const POLL_INTERVAL_MS = 1200
const POLL_TIMEOUT_MS = 45000
const FEEDBACK_CATEGORY_ALLOWLIST = new Set<FeedbackCategory>([
  'helpful',
  'incorrect',
  'outdated_law',
  'wrong_citation',
  'unclear',
  'irrelevant',
])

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

export type UserFacingError = {
  message: string
  preserveComposer: boolean
  requiresSessionRecovery: boolean
}

export async function loadConversations(tabId: string): Promise<Conversation[]> {
  if (MOCK_API) return []
  const payload = await historyRequest<{ conversations?: BackendConversation[] }>('/v1/conversations', {}, tabId)
  return (payload.conversations ?? []).map(mapConversation)
}

export async function loadConversationMessages(conversationId: string, tabId: string): Promise<ChatMessage[]> {
  if (MOCK_API) return []
  const payload = await historyRequest<{ messages?: BackendMessage[] }>(
    `/v1/conversations/${encodeURIComponent(conversationId)}/messages`, {}, tabId,
  )
  return (payload.messages ?? []).map(mapMessage)
}

export async function renameConversation(conversationId: string, title: string, csrfToken: string | undefined, tabId: string): Promise<Conversation> {
  if (MOCK_API) {
    const now = Date.now()
    return { id: conversationId, title, createdAt: now, updatedAt: now, messages: [] }
  }
  const headers: Record<string, string> = { 'content-type': 'application/json', 'x-tab-id': tabId }
  if (csrfToken) headers['x-csrf-token'] = csrfToken
  const payload = await historyRequest<BackendConversation>(
    `/v1/conversations/${encodeURIComponent(conversationId)}`,
    {
      method: 'PATCH',
      headers,
      body: JSON.stringify({ title }),
    }, tabId,
  )
  return mapConversation(payload)
}

export async function deleteConversation(conversationId: string, csrfToken: string | undefined, tabId: string): Promise<void> {
  if (MOCK_API) return
  const headers: Record<string, string> = { 'x-tab-id': tabId }
  if (csrfToken) headers['x-csrf-token'] = csrfToken
  await historyRequest<void>(`/v1/conversations/${encodeURIComponent(conversationId)}`, {
    method: 'DELETE',
    headers,
  }, tabId)
}

export async function getApiUsage(): Promise<ApiUsageStatus[]> {
  const response = await fetch(resolveOpsUrl('/ops/api-usage'), {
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

export async function createSession(): Promise<SessionState> {
  if (MOCK_API) {
    return {
      status: 'ready',
      csrfToken: 'mock-csrf',
      expiresAt: Date.now() / 1000 + 1800,
      mock: true,
    }
  }

  if (!API_BASE) {
    return {
      status: 'error',
      message: 'FE chưa được cấu hình địa chỉ máy chủ. Hãy kiểm tra VITE_TRAFFIC_RAG_API_BASE trên Vercel.',
    }
  }

  try {
    const response = await fetch(`${API_BASE}/v1/session`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ action: 'chat_session' }),
    })
    if (!response.ok) {
      return { status: 'error', message: `Không tạo được phiên bảo mật (${response.status}).` }
    }
    const payload = (await response.json()) as { csrf_token: string; expires_at: number }
    return {
      status: 'ready',
      csrfToken: payload.csrf_token,
      expiresAt: payload.expires_at,
      mock: false,
    }
  } catch (error) {
    return {
      status: 'error',
      message:
        error instanceof TypeError
          ? 'Không kết nối được máy chủ. Kiểm tra kết nối hoặc thử lại sau.'
          : 'Không tạo được phiên bảo mật. Vui lòng thử lại.',
    }
  }
}

export async function ask(session: Extract<SessionState, { status: 'ready' }> | undefined, request: AskRequest): Promise<AskAccepted> {
  if (MOCK_API) {
    const mockKind = request.clarificationAction
      ? 'clarified'
      : request.message.toLowerCase().includes('clarification') || request.message.toLowerCase().includes('lam ro')
        ? 'clarify'
        : 'answer'
    return {
      requestId: `mock-${mockKind}-${request.idempotencyKey}`,
      eventUrl: `/mock/events/${mockKind}-${request.idempotencyKey}`,
      conversationId: request.conversationId ?? `mock-conversation-${request.idempotencyKey}`,
    }
  }
  const body: Record<string, unknown> = {
    conversation_id: request.conversationId,
    ...(request.tabId ? { tab_id: request.tabId } : {}),
    idempotency_key: request.idempotencyKey,
    message: request.message,
  }
  if (request.clientTags?.length) body.client_tags = request.clientTags
  if (request.clarificationId) body.clarification_id = request.clarificationId
  if (request.clarificationAction) body.clarification_action = request.clarificationAction
  const response = await fetch(`${API_BASE}/v1/ask`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'content-type': 'application/json',
      ...(request.tabId ? { 'x-tab-id': request.tabId } : {}),
      ...(session ? { 'x-csrf-token': session.csrfToken } : {}),
    },
    body: JSON.stringify(body),
  })

  if (!response.ok) {
    const retryAfter = response.headers.get('retry-after')
    const suffix = retryAfter ? ` Thử lại sau ${retryAfter}s.` : ''
    throw new ApiRequestError(response.status, classifyStatus(response.status), `${response.status}${suffix}`)
  }

  const payload = (await response.json()) as {
    request_id: string
    event_url: string
    conversation_id: string | null
    status?: string
    stage?: string
    queue?: AskAccepted['queue']
  }
  return {
    requestId: payload.request_id,
    eventUrl: payload.event_url,
    conversationId: payload.conversation_id ?? request.conversationId ?? '',
    status: payload.status,
    stage: normalizeStage({ status: payload.status, stage: payload.stage as RequestStage | undefined }),
    queue: payload.queue,
  }
}

export async function getRequestStatus(requestId: string): Promise<AnswerPayload> {
  if (MOCK_API || requestId.startsWith('mock-')) {
    return requestId.includes('clarify-') ? mockClarification() : mockAnswer()
  }

  const response = await fetch(`${API_BASE}/v1/requests/${encodeURIComponent(requestId)}`, {
    method: 'GET',
    credentials: 'include',
  })

  if (!response.ok) {
    throw new ApiRequestError(response.status, classifyStatus(response.status), `Request status failed (${response.status})`)
  }

  return normalizeProgressPayload((await response.json()) as AnswerPayload)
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
    const stage = normalizeStage(payload)
    if (stage) handlers.onStage?.(stage)
    if (isCompletePayload(payload)) {
      return payload
    }
    if (Date.now() - started > POLL_TIMEOUT_MS) {
      throw new ApiRequestError(408, 'poll_timeout', 'Qua thoi gian cho ket qua xac minh.')
    }
    await delay(POLL_INTERVAL_MS)
  }

  throw new ApiRequestError(499, 'request_cancelled', 'Đã dừng theo dõi yêu cầu.')
}

export function subscribeToRequest(
  eventUrl: string,
  handlers: {
    onStage: (stage: RequestStage) => void
    onDelta?: (text: string, sequence: number) => void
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
      if (eventUrl.includes('clarify-')) {
        handlers.onStage('needs_clarification')
        handlers.onCompleted(mockClarification())
        return
      }
      handlers.onStage('completed')
      handlers.onCompleted(mockAnswer())
    }
    void run()
    return () => {
      closed = true
    }
  }

  const events = new EventSource(resolveApiUrl(eventUrl), { withCredentials: true })
  let lastDeltaSequence = 0
  events.addEventListener('answer_delta', (event) => {
    try {
      const payload = JSON.parse((event as MessageEvent).data || '{}') as { text?: unknown; seq?: unknown }
      const sequence = Number(payload.seq)
      if (typeof payload.text !== 'string' || !Number.isSafeInteger(sequence) || sequence <= lastDeltaSequence) return
      lastDeltaSequence = sequence
      handlers.onDelta?.(payload.text, sequence)
    } catch {
      // The authoritative completed event still follows a malformed optional delta.
    }
  })
  events.addEventListener('status', (event) => {
    try {
      const payload = normalizeProgressPayload(JSON.parse((event as MessageEvent).data || '{}') as AnswerPayload)
      const stage = normalizeStage(payload)
      if (stage) handlers.onStage(stage)
      if (isCompletePayload(payload)) {
        handlers.onCompleted(payload)
        events.close()
      }
    } catch {
      handlers.onError('Không đọc được dữ liệu phản hồi trực tiếp.')
      events.close()
    }
  })
  events.onerror = () => {
    handlers.onError('Mat ket noi SSE hoac phien da het han.')
    events.close()
  }
  return () => events.close()
}

export async function submitFeedback(input: {
  messageId?: string
  requestId?: string
  csrfToken?: string
  rating: FeedbackRating
  categories?: FeedbackCategory[]
  comment?: string
}): Promise<void> {
  if (MOCK_API) return
  if (!input.requestId) {
    throw new ApiRequestError(400, 'feedback_unavailable', 'Feedback requires an owned backend identifier')
  }
  if (input.categories?.some((category) => !FEEDBACK_CATEGORY_ALLOWLIST.has(category))) {
    throw new ApiRequestError(400, 'invalid_feedback_category', 'Feedback category is not allowed')
  }
  const headers: Record<string, string> = { 'content-type': 'application/json' }
  if (input.csrfToken) headers['x-csrf-token'] = input.csrfToken
  const response = await fetch(`${API_BASE}/v1/feedback`, {
    method: 'POST',
    credentials: 'include',
    headers,
    body: JSON.stringify({
      request_id: input.requestId,
      rating: input.rating,
      categories: input.categories,
    }),
  })
  if (!response.ok) {
    throw new ApiRequestError(response.status, classifyStatus(response.status), `Feedback failed (${response.status})`)
  }
}

export async function resolveCitations(citationIds: string[]): Promise<Citation[]> {
  const uniqueIds = [...new Set(citationIds.map((id) => id.trim()).filter(Boolean))]
  if (uniqueIds.length === 0) return []
  if (MOCK_API) {
    return uniqueIds.map((id, index) => {
      const display = displayTextFromCitationId(id)
      return {
        id,
        title: display?.title ?? `Nguồn ${index + 1}`,
        provision: display?.provision ?? id,
        verifierStatus: 'mock',
        sourceUnavailable: true,
      }
    })
  }
  const response = await fetch(`${API_BASE}/v1/citations/resolve`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'content-type': 'application/json',
      accept: 'application/json',
    },
    body: JSON.stringify({ citation_ids: uniqueIds }),
  })
  if (!response.ok) {
    throw new ApiRequestError(response.status, classifyStatus(response.status), `Citation resolve failed (${response.status})`)
  }
  const payload = (await response.json()) as { citations?: Array<Record<string, unknown>> }
  return (payload.citations ?? []).map(mapCitationDetail)
}

export function normalizeCitations(payload: AnswerPayload): Citation[] {
  const raw = payload.citations ?? []
  return raw.map((item, index) => {
    if (typeof item === 'string') {
      const display = displayTextFromCitationId(item)
      return {
        id: item,
        title: display?.title ?? `Nguồn ${index + 1}`,
        provision: display?.provision ?? item,
        verifierStatus: payload.source_verdict,
      }
    }
    const display = displayTextFromCitationId(item.id)
    return {
      id: item.id,
      docId: item.docId ?? field<string>(item, 'doc_id'),
      title: item.title ?? display?.title ?? `Nguồn ${index + 1}`,
      provision: item.provision ?? display?.provision,
      effectiveDate: item.effectiveDate ?? field<string>(item, 'effective_date'),
      effectiveDateVerified:
        item.effectiveDateVerified ?? field<boolean>(item, 'effective_date_verified'),
      verifierStatus: item.verifierStatus ?? field<string>(item, 'verifier_status') ?? payload.source_verdict,
      excerpt: item.excerpt,
      officialSymbol: item.officialSymbol ?? field<string>(item, 'official_symbol'),
      articlePath: item.articlePath ?? field<Record<string, string | null>>(item, 'article_path'),
      headingChain: item.headingChain ?? field<string[]>(item, 'heading_chain'),
      text: item.text,
      fullText: item.fullText ?? field<string>(item, 'full_text') ?? item.text,
      pageStart: item.pageStart ?? field<number>(item, 'page_start'),
      pageEnd: item.pageEnd ?? field<number>(item, 'page_end'),
      sourceUrl: normalizeSourceUrl(item.sourceUrl ?? field<string>(item, 'source_url')),
      contentHash: item.contentHash ?? field<string>(item, 'content_hash'),
      corpusVersion: item.corpusVersion ?? field<string>(item, 'corpus_version'),
      corpusFingerprint: item.corpusFingerprint ?? field<string>(item, 'corpus_fingerprint'),
      sourceUnavailable: item.sourceUnavailable ?? field<boolean>(item, 'source_unavailable'),
    }
  })
}

export function mergeCitationDetails(citations: Citation[], details: Citation[]): Citation[] {
  const byId = new Map(details.filter((detail) => detail.id).map((detail) => [detail.id, detail]))
  return citations.map((citation) => {
    const detail = byId.get(citation.id)
    return detail ? { ...citation, ...detail, sourceUnavailable: false } : { ...citation, sourceUnavailable: true }
  })
}

export function answerTextFromPayload(payload: AnswerPayload): string {
  if (isClarificationPayload(payload)) return payload.clarification?.question ?? 'Cần làm rõ thêm trước khi trả lời.'
  if (payload.status === 'expired') return payload.answer || payload.error?.message || 'Yêu cầu đã hết hạn. Vui lòng gửi lại câu hỏi.'
  if (payload.status === 'cancelled') return payload.answer || payload.error?.message || 'Yêu cầu đã được hủy.'
  if (payload.status === 'rejected') {
    return payload.answer || payload.error?.message || 'Yêu cầu bị từ chối trước khi xử lý. Vui lòng kiểm tra nội dung và thử lại.'
  }
  const failed = payload.ok === false || payload.status === 'failed'
  const refused = payload.status === 'refused'
  return (
    payload.answer ||
    payload.error?.message ||
    (refused
      ? 'Hệ thống từ chối trả lời vì chưa đủ dữ liệu đã xác minh hoặc câu hỏi nằm ngoài phạm vi an toàn.'
      : failed
        ? 'Hệ thống không thể trả lời an toàn cho yêu cầu này. Vui lòng thử lại sau.'
        : '')
  )
}

export function userFacingErrorState(error: unknown): UserFacingError {
  if (error instanceof ApiRequestError) {
    if (error.status === 400 || error.status === 422) {
      return {
        message: 'Nội dung chưa thể gửi. Hãy kiểm tra lại câu hỏi và thử lại.',
        preserveComposer: true,
        requiresSessionRecovery: false,
      }
    }
    if (error.status === 401 || error.status === 403) {
      return {
        message: 'Kết nối đang được khôi phục. Câu hỏi của bạn vẫn được giữ nguyên để gửi lại.',
        preserveComposer: true,
        requiresSessionRecovery: true,
      }
    }
    if (error.status === 429) {
      return {
        message: `Hệ thống đang tiếp nhận nhiều câu hỏi. ${error.message}`,
        preserveComposer: true,
        requiresSessionRecovery: false,
      }
    }
    if (error.status === 503) {
      if (error.kind === 'history_unavailable') {
        return {
          message: 'Lịch sử hội thoại chưa được bật trong môi trường này. Bạn vẫn có thể bắt đầu đoạn chat mới.',
          preserveComposer: true,
          requiresSessionRecovery: false,
        }
      }
      return {
        message: 'Hệ thống tạm thời chưa thể trả lời an toàn. Câu hỏi của bạn vẫn được giữ để thử lại sau.',
        preserveComposer: true,
        requiresSessionRecovery: false,
      }
    }
    return {
      message: `Chưa gửi được yêu cầu: ${error.message}`,
      preserveComposer: true,
      requiresSessionRecovery: false,
    }
  }
  if (!navigator.onLine) {
    return {
      message: 'Bạn đang ngoại tuyến. Kiểm tra kết nối, sau đó thử lại câu hỏi đã được giữ.',
      preserveComposer: true,
      requiresSessionRecovery: false,
    }
  }
  return {
    message: error instanceof Error ? error.message : 'Chưa gửi được yêu cầu.',
    preserveComposer: true,
    requiresSessionRecovery: false,
  }
}

export function userFacingError(error: unknown): string {
  return userFacingErrorState(error).message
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
  if (status === 400 || status === 422) return 'invalid_request'
  if (status === 401) return 'session'
  if (status === 403) return 'forbidden'
  if (status === 429) return 'queue_or_rate_limit'
  if (status === 503) return 'runtime_unavailable'
  return 'http_error'
}

function normalizeStage(payload?: Pick<AnswerPayload, 'stage' | 'status'> | string): RequestStage | undefined {
  const stage = typeof payload === 'string' ? payload : payload?.stage
  const status = typeof payload === 'string' ? undefined : payload?.status
  const normalizedStage = EVENT_TYPES.find((item) => item === stage)
  if (normalizedStage) return normalizedStage
  if (status === 'clarification_pending') return 'needs_clarification'
  if (status === 'processing') return undefined
  return EVENT_TYPES.find((item) => item === status)
}

function normalizeProgressPayload(payload: AnswerPayload): AnswerPayload {
  const result = payload.result && typeof payload.result === 'object' && !Array.isArray(payload.result)
    ? payload.result
    : {}
  return {
    ...payload,
    ...result,
    request_id: payload.request_id ?? stringField(result, 'request_id'),
    conversation_id: payload.conversation_id ?? stringField(result, 'conversation_id'),
    message_id: payload.message_id ?? stringField(result, 'message_id'),
    assistant_message_id: payload.assistant_message_id ?? stringField(result, 'assistant_message_id'),
    status: payload.status,
    stage: normalizeStage(payload),
    result: payload.result,
  } as AnswerPayload
}

function isClarificationPayload(payload: Pick<AnswerPayload, 'status' | 'stage' | 'clarification'>): boolean {
  return Boolean(
    payload.clarification &&
      isClarificationState(payload),
  )
}

function isClarificationState(payload: Pick<AnswerPayload, 'status' | 'stage'>): boolean {
  return (
    payload.status === 'clarification_pending' ||
    payload.status === 'needs_clarification' ||
    payload.stage === 'needs_clarification'
  )
}

function isCompletePayload(payload: AnswerPayload): boolean {
  return TERMINAL_STATUSES.has(payload.status ?? '') || isClarificationState(payload)
}

function resolveApiUrl(pathOrUrl: string): string {
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl
  return `${API_BASE}${pathOrUrl.startsWith('/') ? pathOrUrl : `/${pathOrUrl}`}`
}

function resolveOpsUrl(pathOrUrl: string): string {
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl
  const path = pathOrUrl.startsWith('/') ? pathOrUrl : `/${pathOrUrl}`
  return OPS_BASE ? `${OPS_BASE}${path}` : path
}

function field<T>(item: Citation, key: string): T | undefined {
  return (item as unknown as Record<string, T | undefined>)[key]
}

function stringField(item: Record<string, unknown>, key: string): string | undefined {
  const value = item[key]
  return typeof value === 'string' ? value : undefined
}

function booleanField(item: Record<string, unknown>, key: string): boolean | undefined {
  const value = item[key]
  return typeof value === 'boolean' ? value : undefined
}

function stringArrayField(item: Record<string, unknown>, key: string): string[] | undefined {
  const value = item[key]
  return Array.isArray(value) ? value.filter((entry): entry is string => typeof entry === 'string') : undefined
}

function numberField(item: Record<string, unknown>, key: string): number | undefined {
  const value = item[key]
  return typeof value === 'number' && Number.isFinite(value) ? value : undefined
}

function normalizeSourceUrl(value?: string): string | undefined {
  if (!value) return undefined
  if (!value.startsWith('/v1/documents/') || !value.includes('/pdf')) return undefined
  return resolveApiUrl(value)
}

function articlePathField(item: Record<string, unknown>, key: string): Record<string, string | null> | undefined {
  const value = item[key]
  if (!value || typeof value !== 'object' || Array.isArray(value)) return undefined
  const result: Record<string, string | null> = {}
  for (const [entryKey, entryValue] of Object.entries(value)) {
    if (typeof entryValue === 'string' || entryValue === null) result[entryKey] = entryValue
  }
  return result
}

function mapCitationDetail(item: Record<string, unknown>): Citation {
  const id = stringField(item, 'id') ?? ''
  const display = displayTextFromCitationId(id)
  return {
    id,
    docId: stringField(item, 'doc_id'),
    title: stringField(item, 'title') ?? display?.title,
    provision: stringField(item, 'provision') ?? display?.provision,
    effectiveDate: stringField(item, 'effective_date'),
    effectiveDateVerified: booleanField(item, 'effective_date_verified'),
    verifierStatus: stringField(item, 'verifier_status'),
    officialSymbol: stringField(item, 'official_symbol'),
    articlePath: articlePathField(item, 'article_path'),
    headingChain: stringArrayField(item, 'heading_chain'),
    text: stringField(item, 'text'),
    fullText: stringField(item, 'full_text') ?? stringField(item, 'text'),
    pageStart: numberField(item, 'page_start'),
    pageEnd: numberField(item, 'page_end'),
    sourceUrl: normalizeSourceUrl(stringField(item, 'source_url')),
    contentHash: stringField(item, 'content_hash'),
    corpusVersion: stringField(item, 'corpus_version'),
    corpusFingerprint: stringField(item, 'corpus_fingerprint'),
    sourceUnavailable: item.source_unavailable === true,
  }
}

type BackendConversation = {
  conversation_id: string
  title: string
  created_at: string | number
  updated_at: string | number
}

type BackendMessage = {
  message_id: string
  conversation_id: string
  role: 'user' | 'assistant'
  content: string
  status: string
  request_id?: string
  source_verdict?: string
  citation_ids?: string[]
  created_at: string | number
}

async function historyRequest<T>(path: string, init: RequestInit, tabId: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: init.method ?? 'GET',
    credentials: 'include',
    ...init,
    headers: init.headers ?? { accept: 'application/json', 'x-tab-id': tabId },
  })
  if (!response.ok) throw await historyError(response)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

async function historyError(response: Response): Promise<ApiRequestError> {
  let detail = ''
  try {
    const payload = (await response.clone().json()) as { detail?: unknown }
    detail = typeof payload.detail === 'string' ? payload.detail : ''
  } catch {
    // Some intermediaries can return HTML or an empty body; keep the status-based fallback.
  }
  const kind = response.status === 503 && detail === 'history unavailable'
    ? 'history_unavailable'
    : classifyStatus(response.status)
  return new ApiRequestError(response.status, kind, `History request failed (${response.status})`)
}

function timestamp(value: string | number): number {
  if (typeof value === 'number') return value
  const parsed = Date.parse(value)
  return Number.isFinite(parsed) ? parsed : 0
}

function mapConversation(row: BackendConversation): Conversation {
  return {
    id: row.conversation_id,
    title: row.title,
    createdAt: timestamp(row.created_at),
    updatedAt: timestamp(row.updated_at),
    messages: [],
  }
}

function mapMessage(row: BackendMessage): ChatMessage {
  return {
    id: row.message_id,
    backendMessageId: row.message_id,
    role: row.role,
    content: row.content,
    createdAt: timestamp(row.created_at),
    requestId: row.request_id,
    stage: normalizeStage(row.status) ?? (row.role === 'assistant' ? 'completed' : undefined),
    citations: (row.citation_ids ?? []).map((id) => ({ id, provision: id, verifierStatus: row.source_verdict })),
  }
}

function mockAnswer(): AnswerPayload {
  return {
    ok: true,
    message_id: 'mock-assistant-message',
    assistant_message_id: 'mock-assistant-message',
    status: 'completed',
    answer:
      'Người điều khiển xe máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông có thể bị phạt:\n\n4–6 triệu đồng\nCó thể bị trừ 4 điểm giấy phép lái xe.',
    citations: [
      {
        id: 'LAW-TTATGTDB-2024:57',
        title: 'Luật Trật tự, an toàn giao thông đường bộ 2024',
        officialSymbol: '36/2024/QH15',
        provision: 'Điều 57',
        effectiveDate: '2025-01-01',
        verifierStatus: 'passed',
        excerpt: 'Quy định về điểm của giấy phép lái xe, căn cứ đối chiếu khi câu trả lời nêu việc trừ điểm.',
      },
      {
        id: 'ND-168-2024:diem-c-khoan-7-dieu-7',
        title: 'Nghị định 168/2024/NĐ-CP',
        officialSymbol: '168/2024/NĐ-CP',
        provision: 'điểm c khoản 7 Điều 7',
        effectiveDate: '2025-01-01',
        verifierStatus: 'passed',
        excerpt:
          'Nguồn mẫu: hành vi vượt đèn đỏ bằng xe máy có mức phạt tiền 4–6 triệu đồng và có thể bị trừ 4 điểm giấy phép lái xe.',
      },
    ],
    source_verdict: 'passed',
    safe_trace_id: 'mock-trace-verified',
    meta: { retrieved_chunk_ids: ['LAW-TTATGTDB-2024:57', 'ND-168-2024:diem-c-khoan-7-dieu-7'] },
    error: null,
  }
}

function mockClarification(): AnswerPayload {
  return {
    ok: true,
    status: 'clarification_pending',
    stage: 'needs_clarification',
    request_id: 'mock-request-needs-clarification',
    conversation_id: 'mock-conversation-needs-clarification',
    clarification: {
      clarification_id: 'mock-clarification-vehicle-type',
      round: 1,
      intent: 'traffic_penalty',
      slot: 'vehicle_type',
      question: 'Bạn đang hỏi về loại xe nào?',
      choices: [
        { value: 'motorcycle', label: 'Xe máy' },
        { value: 'car', label: 'Ô tô' },
        { value: 'unknown', label: 'Tôi không biết' },
      ],
    },
    error: null,
  }
}
