import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ChatMessage, Conversation, SessionState } from './types'

const apiMocks = vi.hoisted(() => ({
  createSession: vi.fn(),
  hasAuthenticatedUser: vi.fn(),
  loadConversationMessages: vi.fn(),
  loadConversations: vi.fn(),
  setSupabaseAccessToken: vi.fn(),
}))

const authMocks = vi.hoisted(() => ({
  currentAuthSession: vi.fn(),
  onAuthSessionChange: vi.fn(),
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
  ask: vi.fn(),
  createSession: apiMocks.createSession,
  deleteConversation: vi.fn(),
  hasAuthenticatedUser: apiMocks.hasAuthenticatedUser,
  isSessionExpired: () => false,
  loadConversationMessages: apiMocks.loadConversationMessages,
  loadConversations: apiMocks.loadConversations,
  mergeCitationDetails: vi.fn(),
  normalizeCitations: vi.fn(),
  pollRequestStatus: vi.fn(),
  renameConversation: vi.fn(),
  resolveCitations: vi.fn(),
  setSupabaseAccessToken: apiMocks.setSupabaseAccessToken,
  submitFeedback: vi.fn(),
  subscribeToRequest: vi.fn(),
  userFacingError: (error: unknown) => (error instanceof Error ? error.message : 'Yeu cau that bai'),
}))

vi.mock('./lib/auth', () => ({
  authConfigured: true,
  currentAuthSession: authMocks.currentAuthSession,
  onAuthSessionChange: authMocks.onAuthSessionChange,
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
  apiMocks.hasAuthenticatedUser.mockReturnValue(true)
  apiMocks.loadConversations.mockResolvedValue([serverConversation])
  authMocks.currentAuthSession.mockResolvedValue({ access_token: 'supabase-access-token' })
  authMocks.onAuthSessionChange.mockReturnValue(() => undefined)
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('App route integration', () => {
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
        citations: [{ id: 'LAW-1::chunk-1', title: 'Loaded source', provision: 'Dieu 1' }],
      },
    ]
    apiMocks.loadConversationMessages.mockResolvedValue(messages)

    window.history.replaceState(null, '', '/chat/conversation-1/sources/LAW-1%3A%3Achunk-1')
    const App = (await import('./App')).default
    render(<App />)

    await waitFor(() => expect(apiMocks.loadConversationMessages).toHaveBeenCalledWith('conversation-1'))
    expect(await screen.findByRole('heading', { name: 'Loaded source' })).toBeTruthy()
    expect(screen.queryByText(/Chua tai duoc chi tiet nguon/)).toBeNull()
  })
})
