export type Role = 'user' | 'assistant'

export type RequestStage =
  | 'idle'
  | 'accepted'
  | 'queued'
  | 'retrieving'
  | 'verifying_sources'
  | 'generating'
  | 'verifying_answer'
  | 'completed'
  | 'refused'
  | 'failed'

export type Citation = {
  id: string
  title?: string
  provision?: string
  effectiveDate?: string
  verifierStatus?: string
  excerpt?: string
}

export type FeedbackRating = 'accepted' | 'reported'
export type FeedbackState = 'sending' | 'accepted' | 'reported' | 'failed'

export type AnswerPayload = {
  ok?: boolean
  request_id?: string
  status?: string
  answer?: string
  citations?: Array<string | Citation>
  source_verdict?: string
  safe_trace_id?: string
  meta?: {
    source_verification?: Record<string, unknown>
    retrieved_chunk_ids?: string[]
    route_decision?: Record<string, unknown>
    rollback_used?: boolean
    [key: string]: unknown
  }
  error?: { class?: string; message?: string } | null
}

export type ChatMessage = {
  id: string
  role: Role
  content: string
  createdAt: number
  requestId?: string
  stage?: RequestStage
  citations?: Citation[]
  traceId?: string
  errorClass?: string
  feedbackState?: FeedbackState
}

export type Conversation = {
  id: string
  title: string
  createdAt: number
  updatedAt: number
  messages: ChatMessage[]
}

export type SessionState =
  | { status: 'checking' }
  | { status: 'ready'; csrfToken: string; expiresAt: number; mock: boolean }
  | { status: 'missing'; message: string }
  | { status: 'error'; message: string }

export type AskRequest = {
  conversationId?: string
  message: string
  context: Array<{ role: Role; content: string }>
  idempotencyKey: string
}

export type AskAccepted = {
  requestId: string
  eventUrl: string
  conversationId: string
}
