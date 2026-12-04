import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Conversation, SessionState } from './types'

const apiMocks = vi.hoisted(() => ({
  ask: vi.fn(),
  createCheckout: vi.fn(),
  createSession: vi.fn(),
  deleteConversation: vi.fn(),
  hasAuthenticatedUser: vi.fn(),
  loadAccountPlan: vi.fn(),
  loadConversationMessages: vi.fn(),
  loadConversations: vi.fn(),
  loadPlanCatalog: vi.fn(),
  mergeCitationDetails: vi.fn(),
  resolveCitations: vi.fn(),
  renameConversation: vi.fn(),
  setSupabaseAccessToken: vi.fn(),
  validatePromotion: vi.fn(),
  subscribeToRequest: vi.fn(),
}))

vi.mock('./lib/api', () => ({
  ApiRequestError: class ApiRequestError extends Error {
    readonly status: number
    constructor(status: number, _kind: string, message: string) {
      super(message)
      this.status = status
    }
  },
  answerTextFromPayload: vi.fn(),
  apiModeLabel: () => 'Local mock',
  ask: apiMocks.ask,
  createCheckout: apiMocks.createCheckout,
  createSession: apiMocks.createSession,
  deleteConversation: apiMocks.deleteConversation,
  hasAuthenticatedUser: apiMocks.hasAuthenticatedUser,
  isSessionExpired: () => false,
  loadAccountPlan: apiMocks.loadAccountPlan,
  loadConversationMessages: apiMocks.loadConversationMessages,
  loadConversations: apiMocks.loadConversations,
  loadPlanCatalog: apiMocks.loadPlanCatalog,
  mergeCitationDetails: apiMocks.mergeCitationDetails,
  normalizeCitations: vi.fn(),
  pollRequestStatus: vi.fn(),
  renameConversation: apiMocks.renameConversation,
  resolveCitations: apiMocks.resolveCitations,
  setSupabaseAccessToken: apiMocks.setSupabaseAccessToken,
  submitFeedback: vi.fn(),
  subscribeToRequest: apiMocks.subscribeToRequest,
  validatePromotion: apiMocks.validatePromotion,
  userFacingError: (error: unknown) => (error instanceof Error ? error.message : 'Yeu cau that bai'),
  userFacingErrorState: (error: unknown) => ({
    message: error instanceof Error ? error.message : 'Yeu cau that bai',
    preserveComposer: true,
    requiresSessionRecovery: false,
  }),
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

const serverConversation: Conversation = {
  id: 'conversation-1',
  title: 'Loaded history',
  createdAt: 1,
  updatedAt: 2,
  messages: [],
}

beforeEach(() => {
  window.history.replaceState(null, '', '/')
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
  apiMocks.createSession.mockResolvedValue(readySession)
  apiMocks.ask.mockReset()
  apiMocks.deleteConversation.mockResolvedValue(undefined)
  apiMocks.renameConversation.mockResolvedValue(serverConversation)
  apiMocks.hasAuthenticatedUser.mockReturnValue(true)
  apiMocks.loadAccountPlan.mockResolvedValue({
    current_plan_code: 'free',
    status: 'active',
    current_period_end: null,
    entitlements: {},
    eligible_promotions: [],
    catalog_version: 'plans-test',
    price: null,
  })
  apiMocks.loadConversations.mockResolvedValue([serverConversation])
  apiMocks.loadPlanCatalog.mockResolvedValue({ currency: 'VND', plans: [] })
  apiMocks.mergeCitationDetails.mockImplementation((citations, details) =>
    citations.map((citation: { id: string }) => {
      const detail = details.find((item: { id: string }) => item.id === citation.id)
      return detail ? { ...citation, ...detail, sourceUnavailable: false } : { ...citation, sourceUnavailable: true }
    }),
  )
  apiMocks.resolveCitations.mockResolvedValue([])
  apiMocks.subscribeToRequest.mockReturnValue(vi.fn())
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('App guest-only routes', () => {
  it('loads browser-scoped history on /chat', async () => {
    window.history.replaceState(null, '', '/chat')
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByText('Loaded history')).toBeTruthy()
    expect(apiMocks.loadConversations).toHaveBeenCalledTimes(1)
  })

  it('creates a local conversation when guest history is empty', async () => {
    apiMocks.loadConversations.mockResolvedValue([])
    window.history.replaceState(null, '', '/chat')
    const App = (await import('./App')).default

    render(<App />)

    const composer = await screen.findByRole('textbox', { name: 'Nhập câu hỏi' })
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))
    expect(screen.getByText('Cuộc trò chuyện mới')).toBeTruthy()
  })

  it.each(['/login', '/history'])('does not expose the retired account route %s', async (path) => {
    window.history.replaceState(null, '', path)
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByText('Không tìm thấy màn hình này.')).toBeTruthy()
    expect(screen.queryByText(/đăng nhập/i)).toBeNull()
    expect(screen.queryByText(/nâng cấp/i)).toBeNull()
  })

  it('keeps guest source deep links inside the chat workspace', async () => {
    apiMocks.loadConversationMessages.mockResolvedValue([])
    window.history.replaceState(null, '', '/chat/conversation-1/sources/LAW-1%3A%3Achunk-1')
    const App = (await import('./App')).default

    render(<App />)

    await waitFor(() => expect(apiMocks.loadConversations).toHaveBeenCalledTimes(1))
    expect(screen.getByLabelText('Nhập câu hỏi')).toBeTruthy()
    expect(window.location.pathname).toContain('/chat/conversation-1/sources/')
  })

  it('persists guest rename and delete through the server history API', async () => {
    window.history.replaceState(null, '', '/chat/conversation-1')
    const user = userEvent.setup()
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByText('Loaded history')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Đổi tên hội thoại' }))
    const rename = screen.getByRole('textbox', { name: /Đổi tên hội thoại/ })
    await user.clear(rename)
    await user.type(rename, 'Tên guest mới{Enter}')
    await waitFor(() => expect(apiMocks.renameConversation).toHaveBeenCalledWith('conversation-1', 'Tên guest mới', 'csrf-test'))

    await user.click(screen.getByRole('button', { name: 'Xóa hội thoại' }))
    await waitFor(() => expect(apiMocks.deleteConversation).toHaveBeenCalledWith('conversation-1', 'csrf-test'))
  })
})
