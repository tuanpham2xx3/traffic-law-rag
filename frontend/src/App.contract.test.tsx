import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AnswerPayload, AskRequest, Conversation, SessionState } from './types'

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

const authMocks = vi.hoisted(() => ({
  authConfigured: false,
  currentAuthSession: vi.fn(),
  refreshAuthSession: vi.fn(),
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

vi.mock('./lib/auth', () => ({
  get authConfigured() {
    return authMocks.authConfigured
  },
  currentAuthSession: authMocks.currentAuthSession,
  refreshAuthSession: authMocks.refreshAuthSession,
  onAuthSessionChange: vi.fn(() => () => undefined),
  signInWithGoogle: vi.fn(),
  signOut: vi.fn(),
}))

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
  authMocks.authConfigured = false
  authMocks.currentAuthSession.mockResolvedValue(null)
  authMocks.refreshAuthSession.mockResolvedValue(null)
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

describe('App backend contract boundaries', () => {
  it('renders the login route as a Google-only account surface without credential controls', async () => {
    const App = (await import('./App')).default
    apiMocks.createSession.mockResolvedValue(readySession)

    window.history.replaceState(null, '', '/login')
    render(<App />)

    expect((await screen.findAllByText('Vượt đèn đỏ bằng xe máy bị phạt bao nhiêu?')).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Chưa cấu hình đăng nhập/).length).toBeGreaterThan(0)
    expect(screen.queryByLabelText('Nhập câu hỏi')).toBeNull()
    expect(document.querySelector('input[type="email"]')).toBeNull()
    expect(document.querySelector('input[type="password"]')).toBeNull()
    expect(screen.queryByText(/magic|phone|anonymous/i)).toBeNull()
  })

  it('keeps guest source deep links inside the chat workspace', async () => {
    const App = (await import('./App')).default
    apiMocks.createSession.mockResolvedValue(readySession)

    window.history.replaceState(null, '', '/chat/conversation-1/sources/LAW-1%3A%3Achunk-1')
    render(<App />)

    await waitFor(() => expect(apiMocks.loadConversations).toHaveBeenCalledTimes(1))
    expect(window.location.pathname).toBe('/chat/conversation-1/sources/LAW-1%3A%3Achunk-1')
    expect(screen.getByLabelText('Nhập câu hỏi')).toBeTruthy()
  })

  it('does not enable Google login when the initial ready session is already expired', async () => {
    const App = (await import('./App')).default
    authMocks.authConfigured = true
    apiMocks.isSessionExpired.mockReturnValue(true)
    apiMocks.createSession.mockResolvedValue({
      ...readySession,
      expiresAt: Date.now() / 1000 - 1,
    })
    const user = userEvent.setup()

    render(<App />)

    const googleButton = await screen.findByRole('button', { name: 'Đăng nhập với Google' })
    expect(googleButton.hasAttribute('disabled')).toBe(true)

    await user.click(googleButton)
    expect(screen.getByText(/Phiên bảo mật chưa sẵn sàng/)).toBeTruthy()
  })

  it('omits local thread IDs on the first ask, then uses the server conversation ID for follow-up asks', async () => {
    const App = (await import('./App')).default
    authMocks.authConfigured = true
    authMocks.currentAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
    authMocks.refreshAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
    apiMocks.hasAuthenticatedUser.mockReturnValue(true)
    apiMocks.createSession.mockResolvedValue(readySession)
    apiMocks.resolveCitations.mockRejectedValue(new Error('citation resolve unavailable'))
    apiMocks.ask
      .mockResolvedValueOnce({
        requestId: 'req-1',
        eventUrl: '/v1/requests/req-1/events',
        conversationId: 'conversation-1',
      })
      .mockResolvedValueOnce({
        requestId: 'req-2',
        eventUrl: '/v1/requests/req-2/events',
        conversationId: 'conversation-1',
      })
    apiMocks.subscribeToRequest.mockImplementation(
      (_eventUrl: string, handlers: { onStage: (stage: string) => void; onCompleted: (payload: AnswerPayload) => void }) => {
        handlers.onStage('completed')
        handlers.onCompleted({
          ok: true,
          status: 'completed',
          answer: 'Cau tra loi da xac minh.',
          citations: ['LAW-1::chunk-1'],
          source_verdict: 'passed',
          request_id: 'req-completed',
          assistant_message_id: 'assistant-message-1',
        })
        return vi.fn()
      },
    )

    const { container } = render(<App />)

    const firstComposer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect(firstComposer).toHaveProperty('disabled', false))
    await userEvent.type(firstComposer, 'Cau hoi dau tien')
    await userEvent.click(screen.getByRole('button', { name: /Gửi/ }))

    await waitFor(() => expect(apiMocks.ask).toHaveBeenCalledTimes(1))
    expect((apiMocks.ask.mock.calls[0][1] as AskRequest).conversationId).toBeUndefined()
    expect(screen.getByText('Cau tra loi da xac minh.')).toBeTruthy()
    expect(screen.getByRole('button', { name: /Mở nguồn 1: LAW-1, chunk-1/ })).toBeTruthy()
    expect(container.querySelector('.chat-grid')?.getAttribute('data-source-open')).toBe('false')

    await userEvent.click(screen.getByRole('button', { name: /Mở nguồn 1: LAW-1, chunk-1/ }))

    await waitFor(() => expect(container.querySelector('.chat-grid')?.getAttribute('data-source-open')).toBe('true'))
    expect(window.location.pathname).toBe('/chat/conversation-1/sources/LAW-1%3A%3Achunk-1')
    await waitFor(() => expect(screen.getByText(/Chưa tải được chi tiết nguồn/)).toBeTruthy())
    expect(screen.getByText('Cau tra loi da xac minh.')).toBeTruthy()
    expect(screen.getByRole('button', { name: /Mở nguồn 1: LAW-1, chunk-1/ })).toBeTruthy()

    await userEvent.type(screen.getByLabelText('Nhập câu hỏi'), 'Cau hoi tiep theo')
    await userEvent.click(screen.getByRole('button', { name: /Gửi/ }))

    await waitFor(() => expect(apiMocks.ask).toHaveBeenCalledTimes(2))
    expect((apiMocks.ask.mock.calls[1][1] as AskRequest).conversationId).toBe('conversation-1')
  }, 15000)

  it('keeps the draft and rolls back optimistic messages when session admission fails', async () => {
    const { ApiRequestError } = await import('./lib/api')
    const App = (await import('./App')).default
    authMocks.authConfigured = true
    authMocks.currentAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
    authMocks.refreshAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
    apiMocks.hasAuthenticatedUser.mockReturnValue(true)
    apiMocks.createSession.mockResolvedValue(readySession)
    apiMocks.ask.mockRejectedValue(
      new ApiRequestError(401, 'session', 'Phien bao mat can duoc xác minh lại. Cau hoi cua ban van duoc giu nguyen.'),
    )

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect(composer).toHaveProperty('disabled', false))
    await userEvent.type(composer, 'Cau hoi can gui lai')
    await userEvent.click(screen.getByRole('button', { name: /Gửi/ }))

    await waitFor(() => expect(apiMocks.ask).toHaveBeenCalledTimes(1))
    expect(apiMocks.ask.mock.calls[0][0]).toBeUndefined()
    expect(screen.getByLabelText('Nhập câu hỏi')).toHaveProperty('value', 'Cau hoi can gui lai')
    expect(screen.getByLabelText('Nội dung hội thoại').textContent).not.toContain('Cau hoi can gui lai')
    expect(screen.getAllByText('Đoạn chat mới').length).toBeGreaterThan(0)
    expect(screen.queryByRole('button', { name: 'Xác minh lại phiên' })).toBeNull()
  })

  it('falls back to polling when SSE construction throws after admission', async () => {
    const App = (await import('./App')).default
    authMocks.authConfigured = true
    authMocks.currentAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
    authMocks.refreshAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
    apiMocks.hasAuthenticatedUser.mockReturnValue(true)
    apiMocks.createSession.mockResolvedValue(readySession)
    apiMocks.ask.mockResolvedValue({
      requestId: 'req-sse-constructor',
      eventUrl: '://invalid-event-url',
      conversationId: 'conversation-sse',
    })
    apiMocks.subscribeToRequest.mockImplementation(() => {
      throw new Error('EventSource construction failed')
    })
    apiMocks.pollRequestStatus.mockResolvedValue({
      ok: true,
      status: 'completed',
      answer: 'Ket qua tu polling.',
      citations: [],
      request_id: 'req-sse-constructor',
    })

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect(composer).toHaveProperty('disabled', false))
    await userEvent.type(composer, 'Kiem tra fallback')
    await userEvent.click(screen.getByRole('button', { name: /Gửi/ }))

    expect(await screen.findByText('Ket qua tu polling.')).toBeTruthy()
    expect(apiMocks.pollRequestStatus).toHaveBeenCalledWith(
      'req-sse-constructor',
      expect.objectContaining({ onStage: expect.any(Function), shouldStop: expect.any(Function) }),
    )
  })

  it('stops the owned request after the user switches conversations', async () => {
    const App = (await import('./App')).default
    const cleanupSubscription = vi.fn()
    const conversations: Conversation[] = [
      { id: 'conversation-a', title: 'Hoi thoai A', createdAt: 1, updatedAt: 2, messages: [] },
      { id: 'conversation-b', title: 'Hoi thoai B', createdAt: 1, updatedAt: 1, messages: [] },
    ]
    authMocks.authConfigured = true
    authMocks.currentAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
    authMocks.refreshAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
    apiMocks.hasAuthenticatedUser.mockReturnValue(true)
    apiMocks.createSession.mockResolvedValue(readySession)
    apiMocks.loadConversations.mockResolvedValue(conversations)
    apiMocks.ask.mockResolvedValue({
      requestId: 'req-owned',
      eventUrl: '/v1/requests/req-owned/events',
      conversationId: 'conversation-a',
    })
    apiMocks.subscribeToRequest.mockReturnValue(cleanupSubscription)

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect(composer).toHaveProperty('disabled', false))
    await userEvent.type(composer, 'Cau hoi dang cho')
    await userEvent.click(screen.getByRole('button', { name: /Gửi/ }))
    await screen.findByRole('button', { name: /Dừng/ })

    await userEvent.click(screen.getByRole('button', { name: /Hoi thoai B/ }))
    await userEvent.click(screen.getByRole('button', { name: /Dừng/ }))
    await userEvent.click(screen.getByRole('button', { name: /Cau hoi dang cho/ }))

    expect(cleanupSubscription).toHaveBeenCalledTimes(1)
    expect(await screen.findByText('Đã dừng chờ kết quả trên thiết bị này.')).toBeTruthy()
  })
})
