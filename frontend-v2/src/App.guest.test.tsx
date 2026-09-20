import { render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({
  createSession: vi.fn(),
  loadConversations: vi.fn(),
  loadConversationMessages: vi.fn(),
}))

vi.mock('./lib/api', () => ({
  ApiRequestError: class ApiRequestError extends Error {},
  answerTextFromPayload: vi.fn(() => ''),
  ask: vi.fn(),
  createSession: api.createSession,
  deleteConversation: vi.fn(),
  isSessionExpired: vi.fn(() => false),
  loadConversationMessages: api.loadConversationMessages,
  loadConversations: api.loadConversations,
  mergeCitationDetails: vi.fn((items) => items),
  normalizeCitations: vi.fn(() => []),
  pollRequestStatus: vi.fn(),
  renameConversation: vi.fn(),
  resolveCitations: vi.fn(async () => []),
  submitFeedback: vi.fn(),
  subscribeToRequest: vi.fn(() => () => undefined),
  userFacingError: vi.fn(() => 'Lỗi'),
  userFacingErrorState: vi.fn(() => ({ message: 'Lỗi', preserveComposer: true, requiresSessionRecovery: false })),
}))

vi.mock('./lib/analytics', () => ({
  analyticsAvailable: vi.fn(() => false),
  getAnalyticsConsent: vi.fn(() => 'denied'),
  setAnalyticsConsent: vi.fn(),
  trackAnswerCompleted: vi.fn(),
  trackAnswerFeedback: vi.fn(),
  trackChatStarted: vi.fn(),
  trackFeedbackDetailSent: vi.fn(),
  trackQuestionSubmitted: vi.fn(),
}))

import App from './App'

describe('guest-only application shell', () => {
  beforeEach(() => {
    window.sessionStorage.clear()
    window.history.replaceState(null, '', '/')
    api.createSession.mockResolvedValue({
      status: 'ready',
      csrfToken: 'csrf',
      expiresAt: Math.floor(Date.now() / 1000) + 3600,
      mock: false,
    })
    api.loadConversations.mockResolvedValue([])
    api.loadConversationMessages.mockResolvedValue([])
  })

  it('opens chat without login and loads history with the tab identifier', async () => {
    render(<App />)

    expect(screen.queryByText(/đăng nhập/i)).toBeNull()
    expect(screen.getAllByText('Đoạn chat mới').length).toBeGreaterThan(0)
    expect(screen.getAllByText(/tự hết hạn sau 7 ngày/i).length).toBeGreaterThan(0)

    await waitFor(() => expect(api.createSession).toHaveBeenCalledTimes(1))
    await waitFor(() => expect(api.loadConversations).toHaveBeenCalledTimes(1))
    const tabId = api.loadConversations.mock.calls[0][0]
    expect(tabId).toMatch(/^[0-9a-f-]{36}$/i)
    expect(window.sessionStorage.getItem('traffic-rag:demo:tab-id')).toBe(tabId)
  })
})
