import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AnswerPayload, AskRequest, SessionState } from './types'

const apiMocks = vi.hoisted(() => ({
  ask: vi.fn(),
  createCheckout: vi.fn(),
  createSession: vi.fn(),
  hasAuthenticatedUser: vi.fn(),
  isSessionExpired: vi.fn(),
  loadAccountPlan: vi.fn(),
  loadConversationMessages: vi.fn(),
  loadConversations: vi.fn(),
  loadPlanCatalog: vi.fn(),
  pollRequestStatus: vi.fn(),
  resolveCitations: vi.fn(),
  subscribeToRequest: vi.fn(),
  validatePromotion: vi.fn(),
}))

vi.mock('./lib/api', () => {
  class ApiRequestError extends Error {
    readonly status: number
    readonly kind: string

    constructor(status: number, kind: string, message: string) {
      super(message)
      this.status = status
      this.kind = kind
    }
  }

  return {
    ApiRequestError,
    answerTextFromPayload: (payload: AnswerPayload) => payload.answer ?? payload.clarification?.question ?? '',
    apiModeLabel: () => 'Local mock',
    ask: apiMocks.ask,
    createCheckout: apiMocks.createCheckout,
    createSession: apiMocks.createSession,
    deleteConversation: vi.fn(),
    hasAuthenticatedUser: apiMocks.hasAuthenticatedUser,
    isSessionExpired: apiMocks.isSessionExpired,
    loadAccountPlan: apiMocks.loadAccountPlan,
    loadConversationMessages: apiMocks.loadConversationMessages,
    loadConversations: apiMocks.loadConversations,
    loadPlanCatalog: apiMocks.loadPlanCatalog,
    mergeCitationDetails: vi.fn((citations, details) =>
      citations.map((citation: { id: string }) => {
        const detail = details.find((item: { id: string }) => item.id === citation.id)
        return detail ? { ...citation, ...detail, sourceUnavailable: false } : { ...citation, sourceUnavailable: true }
      }),
    ),
    normalizeCitations: (payload: AnswerPayload) =>
      (payload.citations ?? []).map((citation, index) =>
        typeof citation === 'string'
          ? { id: citation, title: `Nguon ${index + 1}`, provision: citation, verifierStatus: payload.source_verdict }
          : citation,
      ),
    pollRequestStatus: apiMocks.pollRequestStatus,
    renameConversation: vi.fn(),
    resolveCitations: apiMocks.resolveCitations,
    setSupabaseAccessToken: vi.fn(),
    submitFeedback: vi.fn(),
    subscribeToRequest: apiMocks.subscribeToRequest,
    validatePromotion: apiMocks.validatePromotion,
    userFacingError: (error: unknown) => (error instanceof Error ? error.message : 'Yeu cau that bai'),
    userFacingErrorState: (error: unknown) => ({
      message: error instanceof Error ? error.message : 'Yeu cau that bai',
      preserveComposer: true,
      requiresSessionRecovery: error instanceof ApiRequestError && (error.status === 401 || error.status === 403),
    }),
  }
})

vi.mock('./lib/analytics', () => ({
  analyticsAvailable: () => false,
  getAnalyticsConsent: () => null,
  setAnalyticsConsent: vi.fn(),
  trackAnswerCompleted: vi.fn(),
  trackAnswerFeedback: vi.fn(),
  trackChatStarted: vi.fn(),
  trackFeedbackDetailSent: vi.fn(),
  trackQuestionSubmitted: vi.fn(),
}))

const readySession: SessionState = {
  status: 'ready',
  csrfToken: 'csrf-test',
  expiresAt: Date.now() / 1000 + 1800,
  mock: true,
}

beforeEach(() => {
  window.history.replaceState(null, '', '/')
  apiMocks.hasAuthenticatedUser.mockReturnValue(false)
  apiMocks.isSessionExpired.mockReturnValue(false)
  apiMocks.loadAccountPlan.mockResolvedValue({
    current_plan_code: 'free',
    status: 'active',
    current_period_end: null,
    entitlements: {},
    eligible_promotions: [],
    catalog_version: 'plans-test',
    price: null,
  })
  apiMocks.loadConversationMessages.mockResolvedValue([])
  apiMocks.loadConversations.mockResolvedValue([])
  apiMocks.loadPlanCatalog.mockResolvedValue({ currency: 'VND', plans: [] })
  Element.prototype.scrollTo = vi.fn()
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    addListener: vi.fn(),
    removeListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }))
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('App guest-only contract', () => {
  it('renders the public home without login, account, or upgrade controls', async () => {
    const App = (await import('./App')).default
    apiMocks.createSession.mockResolvedValue(readySession)

    render(<App />)

    expect(await screen.findByRole('button', { name: 'Bắt đầu chat' })).toBeTruthy()
    expect(screen.queryByText(/đăng nhập/i)).toBeNull()
    expect(screen.queryByText(/Google/i)).toBeNull()
    expect(screen.queryByText(/nâng cấp/i)).toBeNull()
  })

  it('sends the first message through the guest session contract', async () => {
    const App = (await import('./App')).default
    apiMocks.createSession.mockResolvedValue(readySession)
    apiMocks.ask.mockResolvedValue({
      requestId: 'req-1',
      eventUrl: '/v1/requests/req-1/events',
      conversationId: 'conversation-1',
    })
    apiMocks.subscribeToRequest.mockReturnValue(vi.fn())
    window.history.replaceState(null, '', '/chat')

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))
    await userEvent.type(composer, 'Vượt đèn đỏ phạt bao nhiêu?')
    await userEvent.click(screen.getByRole('button', { name: /Gửi/ }))

    await waitFor(() => expect(apiMocks.ask).toHaveBeenCalledTimes(1))
    expect(apiMocks.ask.mock.calls[0][0]).toMatchObject({ status: 'ready', csrfToken: 'csrf-test' })
    expect((apiMocks.ask.mock.calls[0][1] as AskRequest).conversationId).toBeUndefined()
  })

  it('keeps the draft when guest admission fails', async () => {
    const App = (await import('./App')).default
    apiMocks.createSession.mockResolvedValue(readySession)
    apiMocks.ask.mockRejectedValue(new Error('Yêu cầu thử thất bại'))
    window.history.replaceState(null, '', '/chat')

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))
    await userEvent.type(composer, 'Câu hỏi cần giữ')
    await userEvent.click(screen.getByRole('button', { name: /Gửi/ }))

    await waitFor(() => expect((composer as HTMLTextAreaElement).value).toBe('Câu hỏi cần giữ'))
    expect(screen.getByRole('alert').textContent).toContain('Yêu cầu thử thất bại')
  })
})
