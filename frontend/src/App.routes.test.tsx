import { act, cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ChatMessage, Conversation, SessionState } from './types'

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
  setSupabaseAccessToken: vi.fn(),
  validatePromotion: vi.fn(),
  subscribeToRequest: vi.fn(),
}))

const authMocks = vi.hoisted(() => ({
  currentAuthSession: vi.fn(),
  onAuthSessionChange: vi.fn(),
  refreshAuthSession: vi.fn(),
  signInWithGoogle: vi.fn(),
  signOut: vi.fn(),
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
  renameConversation: vi.fn(),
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

vi.mock('./lib/auth', () => ({
  authConfigured: true,
  currentAuthSession: authMocks.currentAuthSession,
  onAuthSessionChange: authMocks.onAuthSessionChange,
  refreshAuthSession: authMocks.refreshAuthSession,
  signInWithGoogle: authMocks.signInWithGoogle,
  signOut: authMocks.signOut,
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

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise
    reject = rejectPromise
  })
  return { promise, resolve, reject }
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
  authMocks.currentAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
  authMocks.refreshAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
  authMocks.onAuthSessionChange.mockReturnValue(() => undefined)
  authMocks.signInWithGoogle.mockResolvedValue(undefined)
  authMocks.signOut.mockResolvedValue(undefined)
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('App route integration', () => {
  it('loads guest history and messages for a direct /chat/:conversationId route', async () => {
    apiMocks.hasAuthenticatedUser.mockReturnValue(false)
    authMocks.currentAuthSession.mockResolvedValue(null)
    apiMocks.loadConversationMessages.mockResolvedValue([
      {
        id: 'guest-message-1',
        role: 'user',
        content: 'Câu há»i guest đã lưu',
        createdAt: 3,
        stage: 'completed',
      },
    ])
    window.history.replaceState(null, '', '/chat/conversation-1')
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByText('Loaded history')).toBeTruthy()
    await waitFor(() => expect(apiMocks.loadConversations).toHaveBeenCalledTimes(1))
    await waitFor(() => expect(apiMocks.loadConversationMessages).toHaveBeenCalledWith('conversation-1'))
    expect(await screen.findByText('Câu há»i guest đã lưu')).toBeTruthy()
    expect(window.location.pathname).toBe('/chat/conversation-1')
  })

  it('creates a local anonymous conversation when /chat is opened directly', async () => {
    apiMocks.hasAuthenticatedUser.mockReturnValue(false)
    authMocks.currentAuthSession.mockResolvedValue(null)
    apiMocks.loadConversations.mockResolvedValue([])
    apiMocks.ask.mockRejectedValue(new Error('test request'))
    window.history.replaceState(null, '', '/chat')
    const user = userEvent.setup()
    const App = (await import('./App')).default

    render(<App />)

    const composer = await screen.findByRole('textbox', { name: 'Nhập câu hỏi' })
    await user.type(composer, 'Câu hỏi thử nghiệm')
    await user.click(screen.getByRole('button', { name: 'Gửi' }))

    await waitFor(() => expect(apiMocks.ask).toHaveBeenCalledTimes(1))
    expect(window.location.pathname).toBe('/chat')
  })

  it('does not expose guest session failures or a manual verification action', async () => {
    apiMocks.hasAuthenticatedUser.mockReturnValue(false)
    authMocks.currentAuthSession.mockResolvedValue(null)
    apiMocks.createSession.mockResolvedValue({
      status: 'error',
      message: 'Không kết nối được máy chủ. Kiểm tra kết nối hoặc thử lại sau.',
    })
    window.history.replaceState(null, '', '/chat')
    const App = (await import('./App')).default

    render(<App />)

    await waitFor(() => expect(apiMocks.createSession).toHaveBeenCalled())
    await act(async () => Promise.resolve())
    expect(screen.queryByText('Không kết nối được máy chủ. Kiểm tra kết nối hoặc thử lại sau.')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Xác minh lại phiên' })).toBeNull()
  })

  it('reconnects a failed guest session in the background and unlocks chat', async () => {
    apiMocks.hasAuthenticatedUser.mockReturnValue(false)
    authMocks.currentAuthSession.mockResolvedValue(null)
    apiMocks.createSession
      .mockResolvedValueOnce({
        status: 'error',
        message: 'Không kết nối được máy chủ. Kiểm tra kết nối hoặc thử lại sau.',
      })
      .mockResolvedValueOnce(readySession)
    window.history.replaceState(null, '', '/chat')
    const App = (await import('./App')).default

    render(<App />)

    await waitFor(() => expect(apiMocks.createSession).toHaveBeenCalledTimes(2), { timeout: 2500 })
    const composer = screen.getByRole('textbox', { name: 'Nhập câu hỏi' }) as HTMLTextAreaElement
    await waitFor(() => expect(composer.disabled).toBe(false))
  })

  it('loads an authenticated server-backed conversation from /chat/:conversationId', async () => {
    const messages: ChatMessage[] = [
      { id: 'user-message-1', role: 'user', content: 'Loaded question', createdAt: 3 },
      {
        id: 'assistant-message-1',
        backendMessageId: 'assistant-message-1',
        role: 'assistant',
        content: 'Loaded answer',
        createdAt: 4,
        stage: 'completed',
      },
    ]
    apiMocks.loadConversationMessages.mockResolvedValue(messages)

    window.history.replaceState(null, '', '/chat/conversation-1')
    const App = (await import('./App')).default
    render(<App />)

    expect(await screen.findByText('Loaded question')).toBeTruthy()
    expect(screen.getByText('Loaded answer')).toBeTruthy()
    expect(apiMocks.loadConversationMessages).toHaveBeenCalledWith('conversation-1')
    expect(window.location.pathname).toBe('/chat/conversation-1')
  })

  it('opens a routed source after authenticated history messages are loaded', async () => {
    const messages: ChatMessage[] = [
      {
        id: 'assistant-message-1',
        backendMessageId: 'assistant-message-1',
        role: 'assistant',
        content: 'Loaded answer with source',
        createdAt: 4,
        stage: 'completed',
        citations: [{ id: 'LAW-1::chunk-1', title: 'Loaded source', provision: 'Dieu 1', fullText: 'Loaded source text' }],
      },
    ]
    apiMocks.loadConversationMessages.mockResolvedValue(messages)

    window.history.replaceState(null, '', '/chat/conversation-1/sources/LAW-1%3A%3Achunk-1')
    const App = (await import('./App')).default
    const { container } = render(<App />)

    await waitFor(() => expect(apiMocks.loadConversationMessages).toHaveBeenCalledWith('conversation-1'))
    expect(await screen.findByRole('heading', { name: 'Loaded source' })).toBeTruthy()
    expect(screen.queryByText(/Chưa tải được chi tiết nguồn/)).toBeNull()
    expect(container.querySelector('.chat-grid')?.getAttribute('data-source-open')).toBe('true')
  })

  it('resolves source details after a history deep link loads citation IDs only', async () => {
    const messages: ChatMessage[] = [
      {
        id: 'assistant-message-1',
        backendMessageId: 'assistant-message-1',
        role: 'assistant',
        content: 'Loaded answer with unresolved source',
        createdAt: 4,
        stage: 'completed',
        citations: [{ id: 'chunk-1', provision: 'chunk-1' }],
      },
    ]
    apiMocks.loadConversationMessages.mockResolvedValue(messages)
    apiMocks.resolveCitations.mockResolvedValue([
      {
        id: 'chunk-1',
        title: 'Resolved legal source',
        provision: 'Dieu 9',
        fullText: 'Noi dung phap ly da resolve.',
      },
    ])

    window.history.replaceState(null, '', '/chat/conversation-1/sources/chunk-1')
    const App = (await import('./App')).default
    render(<App />)

    await waitFor(() => expect(apiMocks.loadConversationMessages).toHaveBeenCalledWith('conversation-1'))
    await waitFor(() => expect(apiMocks.resolveCitations).toHaveBeenCalledWith(['chunk-1']))
    expect(await screen.findByRole('heading', { name: 'Resolved legal source' })).toBeTruthy()
    expect(screen.getByText('Noi dung phap ly da resolve.')).toBeTruthy()
  })

  it('redirects unauthenticated home login entry without starting OAuth from the sidebar', async () => {
    apiMocks.hasAuthenticatedUser.mockReturnValue(false)
    authMocks.currentAuthSession.mockResolvedValue(null)
    const user = userEvent.setup()

    const App = (await import('./App')).default
    render(<App />)

    expect(await screen.findByText('Vượt đèn đỏ bằng xe máy bị phạt bao nhiêu?')).toBeTruthy()
    expect(apiMocks.loadConversations).not.toHaveBeenCalled()
    expect(screen.queryByPlaceholderText('Tìm hội thoại')).toBeNull()
    expect(screen.queryByRole('textbox', { name: /Nhập câu hỏi/ })).toBeNull()
    expect(screen.getByRole('button', { name: 'Đăng nhập với Google' })).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Đăng nhập với Google' }))
    expect(authMocks.signInWithGoogle).toHaveBeenCalledTimes(1)
    expect(window.location.pathname).toBe('/')
    expect(screen.getAllByRole('button', { name: 'Đăng nhập với Google' })).toHaveLength(1)
  })

  it('keeps unauthenticated direct conversation routes available from guest history', async () => {
    apiMocks.hasAuthenticatedUser.mockReturnValue(false)
    authMocks.currentAuthSession.mockResolvedValue(null)

    window.history.replaceState(null, '', '/chat/conversation-1')
    const App = (await import('./App')).default
    render(<App />)

    expect(await screen.findByText('Loaded history')).toBeTruthy()
    await waitFor(() => expect(apiMocks.loadConversations).toHaveBeenCalledTimes(1))
    await waitFor(() => expect(apiMocks.loadConversationMessages).toHaveBeenCalledWith('conversation-1'))
    expect(window.location.pathname).toBe('/chat/conversation-1')
  })

  it('redirects unauthenticated /history to chat and loads guest history', async () => {
    apiMocks.hasAuthenticatedUser.mockReturnValue(false)
    authMocks.currentAuthSession.mockResolvedValue(null)
    window.history.replaceState(null, '', '/history')
    const App = (await import('./App')).default

    render(<App />)

    await waitFor(() => expect(window.location.pathname).toBe('/chat'))
    expect(await screen.findByText('Loaded history')).toBeTruthy()
    expect(apiMocks.loadConversations).toHaveBeenCalledTimes(1)
  })

  it('loads account history on /history for an authenticated user', async () => {
    window.history.replaceState(null, '', '/history')
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByText('Loaded history')).toBeTruthy()
    expect(apiMocks.loadConversations).toHaveBeenCalledTimes(1)
    expect(window.location.pathname).toBe('/chat')
  })

  it('shows a single Google primary action on the login route', async () => {
    apiMocks.hasAuthenticatedUser.mockReturnValue(false)
    authMocks.currentAuthSession.mockResolvedValue(null)

    window.history.replaceState(null, '', '/login')
    const App = (await import('./App')).default
    render(<App />)

    expect(await screen.findByText('Vượt đèn đỏ bằng xe máy bị phạt bao nhiêu?')).toBeTruthy()
    expect(screen.getAllByRole('button', { name: 'Đăng nhập với Google' })).toHaveLength(1)
    expect(document.querySelector('input[type="email"]')).toBeNull()
    expect(document.querySelector('input[type="password"]')).toBeNull()
  })

  it('requires the security session before starting Google login', async () => {
    apiMocks.hasAuthenticatedUser.mockReturnValue(false)
    apiMocks.createSession.mockResolvedValue({
      status: 'missing',
      message: 'Phiên bảo mật chưa sẵn sàng.',
    })
    authMocks.currentAuthSession.mockResolvedValue(null)
    const user = userEvent.setup()

    const App = (await import('./App')).default
    render(<App />)

    const googleButton = await screen.findByRole('button', { name: 'Đăng nhập với Google' })
    expect((googleButton as HTMLButtonElement).disabled).toBe(true)
    expect(screen.queryByText('Phiên bảo mật chưa sẵn sàng.')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Xác minh lại phiên' })).toBeNull()

    await user.click(googleButton)

    expect(authMocks.signInWithGoogle).not.toHaveBeenCalled()
  })

  it('keeps account actions out of the chat workspace header', async () => {
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByText('Loaded history')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Đăng xuất' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Đăng nhập' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Chưa có nguồn' })).toBeTruthy()
  })

  it('does not repopulate history when a delayed load resolves after auth loss', async () => {
    const historyLoad = deferred<Conversation[]>()
    let emitAuthSession!: (session: { access_token: string } | null) => void
    apiMocks.loadConversations.mockReturnValue(historyLoad.promise)
    authMocks.onAuthSessionChange.mockImplementation((listener) => {
      emitAuthSession = listener
      return () => undefined
    })
    const App = (await import('./App')).default

    render(<App />)

    await waitFor(() => expect(apiMocks.loadConversations).toHaveBeenCalledTimes(1))
    await act(async () => emitAuthSession(null))
    await waitFor(() => expect(window.location.pathname).toBe('/'))

    await act(async () => historyLoad.resolve([serverConversation]))

    expect(screen.queryByText('Loaded history')).toBeNull()
    expect(screen.getByText('Vượt đèn đỏ bằng xe máy bị phạt bao nhiêu?')).toBeTruthy()
  })

  it('gives the conversation rename input an accessible name', async () => {
    const user = userEvent.setup()
    const App = (await import('./App')).default
    render(<App />)

    expect(await screen.findByText('Loaded history')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Đổi tên hội thoại' }))

    expect(screen.getByRole('textbox', { name: /^Đổi tên hội thoại/ })).toBeTruthy()
  })

  it('keeps the chat usable and reports an initial history load failure', async () => {
    apiMocks.loadConversations.mockRejectedValue(new Error('history unavailable'))
    const App = (await import('./App')).default

    render(<App />)

    expect((await screen.findByRole('alert')).textContent).toMatch(/history unavailable/)
    expect(screen.getByRole('textbox', { name: 'Nhập câu hỏi' })).toBeTruthy()
  })

  it('removes authenticated server history while the security session is unavailable', async () => {
    apiMocks.createSession.mockResolvedValue({
      status: 'missing',
      message: 'Can xac minh phien',
    })
    const user = userEvent.setup()
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByText('Loaded history')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Xóa hội thoại' }))

    await waitFor(() => expect(apiMocks.deleteConversation).toHaveBeenCalledWith('conversation-1', undefined))
    expect(screen.queryByText('Loaded history')).toBeNull()
  })

  it('leaves a deleted conversation route when the active server thread is removed', async () => {
    window.history.replaceState(null, '', '/chat/conversation-1')
    apiMocks.loadConversationMessages.mockResolvedValue([])
    const user = userEvent.setup()
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByText('Loaded history')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Xóa hội thoại' }))

    await waitFor(() => expect(window.location.pathname).toBe('/chat'))
    expect(apiMocks.deleteConversation).toHaveBeenCalledWith('conversation-1', 'csrf-test')
    expect(screen.queryByText(/Không tìm thấy hội thoại/)).toBeNull()
  })
})
