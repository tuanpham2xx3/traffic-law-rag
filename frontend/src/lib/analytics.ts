import type { FeedbackRating } from '../types'

type AnalyticsEventName =
  | 'chat_started'
  | 'question_submitted'
  | 'answer_completed'
  | 'answer_feedback'
  | 'feedback_detail_sent'
type AnalyticsParams = Record<string, string | number | boolean>
type AnalyticsConsent = 'granted' | 'denied' | null

const GA4_ENABLED = import.meta.env.VITE_GA4_ENABLED === 'true'
const MEASUREMENT_ID = import.meta.env.VITE_GA4_MEASUREMENT_ID ?? ''
const CONSENT_KEY = 'traffic-rag-ga4-consent'
const ALLOWED_PARAMS: Record<AnalyticsEventName, Set<string>> = {
  chat_started: new Set(),
  question_submitted: new Set(),
  answer_completed: new Set(['status', 'model_family', 'cache_hit']),
  answer_feedback: new Set(['rating', 'has_reason', 'model_family', 'response_status']),
  feedback_detail_sent: new Set(['rating', 'category_count']),
}
const FORBIDDEN_KEY_PATTERN = /(text|comment|email|phone|name|jwt|token|claim|user|request|message|conversation|trace|citation|excerpt|prompt|payload|key|secret|id)$/i
const ALLOWED_STRING_VALUES = new Set([
  'completed',
  'refused',
  'failed',
  'unknown',
  'gemini',
  'gemma',
  'like',
  'dislike',
])

declare global {
  interface Window {
    dataLayer?: unknown[]
    gtag?: (...args: unknown[]) => void
  }
}

export function analyticsAvailable(): boolean {
  return GA4_ENABLED && /^G-[A-Z0-9]+$/i.test(MEASUREMENT_ID)
}

export function getAnalyticsConsent(): AnalyticsConsent {
  try {
    const value = window.localStorage.getItem(CONSENT_KEY)
    return value === 'granted' || value === 'denied' ? value : null
  } catch {
    return null
  }
}

export function setAnalyticsConsent(consent: Exclude<AnalyticsConsent, null> | boolean): void {
  const value = consent === true ? 'granted' : consent === false ? 'denied' : consent
  try {
    window.localStorage.setItem(CONSENT_KEY, value)
  } catch {
    // Analytics consent persistence is optional; app functionality must remain.
  }
}

export function trackChatStarted(): void {
  emitAnalytics('chat_started', {})
}

export function trackQuestionSubmitted(): void {
  emitAnalytics('question_submitted', {})
}

export function trackAnswerCompleted(input: { status?: string; modelId?: string; cacheHit?: boolean }): void {
  emitAnalytics('answer_completed', {
    status: normalizeStatus(input.status),
    model_family: modelFamily(input.modelId),
    cache_hit: Boolean(input.cacheHit),
  })
}

export function trackAnswerFeedback(input: {
  rating: FeedbackRating
  hasReason?: boolean
  modelId?: string
  responseStatus?: string
}): void {
  emitAnalytics('answer_feedback', {
    rating: input.rating,
    has_reason: Boolean(input.hasReason),
    model_family: modelFamily(input.modelId),
    response_status: normalizeStatus(input.responseStatus),
  })
}

export function trackFeedbackDetailSent(input: { rating: FeedbackRating; categoryCount: number }): void {
  emitAnalytics('feedback_detail_sent', {
    rating: input.rating,
    category_count: Math.max(0, Math.min(6, Math.floor(input.categoryCount))),
  })
}

export function emitAnalytics(eventName: AnalyticsEventName, params: AnalyticsParams): void {
  if (!analyticsAvailable() || getAnalyticsConsent() !== 'granted') return
  try {
    const safeParams = sanitizeAnalyticsPayload(eventName, params)
    ensureGtag()
    window.gtag?.('event', eventName, safeParams)
  } catch {
    // Telemetry failure must never affect chat, auth, history, or feedback.
  }
}

export function sanitizeAnalyticsPayload(eventName: AnalyticsEventName, params: AnalyticsParams): AnalyticsParams {
  const allowed = ALLOWED_PARAMS[eventName]
  const safe: AnalyticsParams = {}
  for (const [key, value] of Object.entries(params)) {
    if (!allowed.has(key) || FORBIDDEN_KEY_PATTERN.test(key)) {
      throw new Error(`Forbidden analytics parameter: ${key}`)
    }
    if (typeof value === 'string') {
      if (!ALLOWED_STRING_VALUES.has(value)) {
        throw new Error(`Forbidden analytics value: ${key}`)
      }
      safe[key] = value
    } else {
      safe[key] = typeof value === 'number' ? Math.max(0, value) : Boolean(value)
    }
  }
  return safe
}

export const validateAnalyticsPayload = sanitizeAnalyticsPayload

export function modelFamily(modelId?: string): 'gemini' | 'gemma' | 'unknown' {
  const normalized = String(modelId ?? '').toLowerCase()
  if (normalized.startsWith('gemma')) return 'gemma'
  if (normalized.startsWith('gemini')) return 'gemini'
  return 'unknown'
}

function normalizeStatus(status?: string): 'completed' | 'refused' | 'failed' | 'unknown' {
  return status === 'completed' || status === 'refused' || status === 'failed' ? status : 'unknown'
}

function ensureGtag(): void {
  if (!document.querySelector('script[data-ga4="true"]')) {
    const script = document.createElement('script')
    script.async = true
    script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(MEASUREMENT_ID)}`
    script.dataset.ga4 = 'true'
    script.dataset.trafficRagGa4 = 'true'
    document.head.appendChild(script)
  }
  if (window.gtag) return
  window.dataLayer = window.dataLayer ?? []
  window.gtag = (...args: unknown[]) => {
    window.dataLayer?.push(args)
  }
  window.gtag('js', new Date())
  window.gtag('config', MEASUREMENT_ID, {
    anonymize_ip: true,
    allow_google_signals: false,
    allow_ad_personalization_signals: false,
    send_page_view: false,
  })
}
