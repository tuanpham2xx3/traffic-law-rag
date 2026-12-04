import { afterEach, describe, expect, it, vi } from 'vitest'

afterEach(() => {
  vi.unstubAllEnvs()
  vi.restoreAllMocks()
  vi.resetModules()
  window.localStorage.clear()
  document.head.innerHTML = ''
  delete window.gtag
  delete window.dataLayer
})

describe('BE-12B sanitized GA4 analytics', () => {
  it('is disabled by default and does not load GA4', async () => {
    const analytics = await import('./analytics')

    expect(analytics.analyticsAvailable()).toBe(false)
    analytics.trackQuestionSubmitted()
    expect(document.querySelector('script[data-traffic-rag-ga4="true"]')).toBeNull()
  })

  it('does not load script or emit events before consent', async () => {
    vi.stubEnv('VITE_GA4_ENABLED', 'true')
    vi.stubEnv('VITE_GA4_MEASUREMENT_ID', 'G-ABC123')

    const analytics = await import('./analytics')
    analytics.trackAnswerCompleted({ status: 'completed', modelId: 'gemini-3.1-flash-lite', cacheHit: false })

    expect(window.dataLayer).toBeUndefined()
    expect(document.querySelector('script[data-traffic-rag-ga4="true"]')).toBeNull()
  })

  it('loads GA4 only after opt-in and emits allowlisted payloads', async () => {
    vi.stubEnv('VITE_GA4_ENABLED', 'true')
    vi.stubEnv('VITE_GA4_MEASUREMENT_ID', 'G-ABC123')

    const analytics = await import('./analytics')
    analytics.setAnalyticsConsent('granted')
    analytics.trackAnswerFeedback({
      rating: 'like',
      hasReason: false,
      modelId: 'gemini-3.1-flash-lite',
      responseStatus: 'completed',
    })

    expect(document.querySelector('script[data-traffic-rag-ga4="true"]')).not.toBeNull()
    expect(window.dataLayer).toContainEqual([
      'event',
      'answer_feedback',
      { rating: 'like', has_reason: false, model_family: 'gemini', response_status: 'completed' },
    ])
  })

  it('respects opt-out', async () => {
    vi.stubEnv('VITE_GA4_ENABLED', 'true')
    vi.stubEnv('VITE_GA4_MEASUREMENT_ID', 'G-ABC123')

    const analytics = await import('./analytics')
    analytics.setAnalyticsConsent('denied')
    analytics.trackChatStarted()

    expect(document.querySelector('script[data-traffic-rag-ga4="true"]')).toBeNull()
    expect(window.dataLayer).toBeUndefined()
  })

  it('rejects forbidden identifiers and free text payload keys', async () => {
    vi.stubEnv('VITE_GA4_ENABLED', 'true')
    vi.stubEnv('VITE_GA4_MEASUREMENT_ID', 'G-ABC123')

    const analytics = await import('./analytics')

    expect(() =>
      analytics.sanitizeAnalyticsPayload('answer_completed', {
        status: 'completed',
        model_family: 'gemini',
        cache_hit: false,
        request_id: 'req-1',
      }),
    ).toThrow(/Forbidden/)
    expect(() =>
      analytics.sanitizeAnalyticsPayload('answer_feedback', {
        rating: 'like',
        has_reason: false,
        model_family: 'gemini',
        response_status: 'completed',
        comment: 'raw user text',
      }),
    ).toThrow(/Forbidden/)
  })
})
