export type Role = 'user' | 'assistant'

export type RequestStage =
  | 'idle'
  | 'accepted'
  | 'queued'
  | 'retrieving'
  | 'verifying_sources'
  | 'generating'
  | 'verifying_answer'
  | 'needs_clarification'
  | 'completed'
  | 'refused'
  | 'failed'
  | 'expired'
  | 'cancelled'
  | 'rejected'

export type Citation = {
  id: string
  docId?: string
  title?: string
  provision?: string
  effectiveDate?: string
  effectiveDateVerified?: boolean
  verifierStatus?: string
  excerpt?: string
  officialSymbol?: string
  articlePath?: Record<string, string | null>
  headingChain?: string[]
  text?: string
  fullText?: string
  contentHash?: string
  corpusVersion?: string
  corpusFingerprint?: string
  sourceUnavailable?: boolean
  pageStart?: number | null
  pageEnd?: number | null
  pdfUrl?: string
  pdfPageUrl?: string
  sourceUrl?: string
  scopeLabel?: string
}

export type FeedbackRating = 'like' | 'dislike'
export type FeedbackState = 'sending' | 'liked' | 'disliked' | 'detail_sending' | 'failed'
export type FeedbackCategory = 'helpful' | 'incorrect' | 'outdated_law' | 'wrong_citation' | 'unclear' | 'irrelevant'
export type ClarificationAction = 'answer' | 'cancel' | 'new_question'

export type OutcomeCategory = 'refusal' | 'operational_error'

export type PublicOutcome = {
  category: OutcomeCategory
  type: string
  reason_code: string
  retryable: boolean
  user_action: string
  user_message: string
}

export type ClarificationChoice = {
  value: string
  label: string
}

export type ClarificationPrompt = {
  clarification_id: string
  round?: number
  intent?: string
  slot?: string
  question: string
  choices?: ClarificationChoice[]
}

export type AnswerPayload = {
  ok?: boolean
  request_id?: string
  conversation_id?: string
  message_id?: string
  assistant_message_id?: string
  status?: string
  stage?: RequestStage
  updated_at?: number
  queue?: {
    position: number | null
    estimated_wait_seconds: number | null
  }
  result?: Record<string, unknown> | null
  outcome?: PublicOutcome
  answer?: string
  clarification?: ClarificationPrompt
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
  error?: { class?: string; subclass?: string; message?: string; user_message?: string } | null
}

export type ChatMessage = {
  id: string
  role: Role
  content: string
  createdAt: number
  requestId?: string
  backendMessageId?: string
  stage?: RequestStage
  citations?: Citation[]
  clarification?: ClarificationPrompt
  clarificationHandled?: boolean
  traceId?: string
  errorClass?: string
  outcome?: PublicOutcome
  animateResponse?: boolean
  feedbackState?: FeedbackState
  feedbackDetailOpen?: boolean
  feedbackCategories?: FeedbackCategory[]
  feedbackComment?: string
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
  idempotencyKey: string
  clientTags?: string[]
  clarificationId?: string
  clarificationAction?: ClarificationAction
}

export type AskAccepted = {
  requestId: string
  eventUrl: string
  conversationId: string
  status?: string
  stage?: RequestStage
  queue?: {
    position: number | null
    estimated_wait_seconds: number | null
  }
}
