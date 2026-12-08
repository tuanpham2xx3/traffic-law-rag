import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SessionState } from './types'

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
    readonly kind: string
    constructor(status: number, kind: string, message: string) {
      super(message)
      this.status = status
      this.kind = kind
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
  userFacingErrorState: (error: unknown) => {
    const kind = error && typeof error === 'object' && 'kind' in error ? String((error as { kind?: unknown }).kind) : ''
    if (kind === 'history_unavailable') {
      return {
        message: 'Lịch sử hội thoại chưa được bật trong môi trường này. Bạn vẫn có thể bắt đầu đoạn chat mới.',
        preserveComposer: true,
        requiresSessionRecovery: false,
      }
    }
    return {
      message: error instanceof Error ? error.message : 'Yeu cau that bai',
      preserveComposer: true,
      requiresSessionRecovery: false,
    }
  },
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
  csrfToken: 'csrf-legal',
  expiresAt: Date.now() / 1000 + 1800,
  mock: false,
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
  apiMocks.loadConversations.mockResolvedValue([])
  apiMocks.hasAuthenticatedUser.mockReturnValue(false)
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('Enterprise legal policies and quiet history fallback', () => {
  it('renders standalone legal policy pages at /disclaimer, /privacy, and /terms and allows switching tabs', async () => {
    const user = userEvent.setup()
    window.history.replaceState(null, '', '/privacy')
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByTestId('legal-policy-page')).toBeTruthy()
    expect(screen.getByText(/Chính sách bảo mật & xử lý dữ liệu/i)).toBeTruthy()
    expect(screen.getByText(/Nghị định 13\/2023\/NĐ-CP/i)).toBeTruthy()

    await user.click(screen.getByTestId('policy-tab-terms'))
    await waitFor(() => expect(window.location.pathname).toBe('/terms'))
    expect(screen.getByText(/Điều khoản sử dụng dịch vụ/i)).toBeTruthy()

    await user.click(screen.getByTestId('policy-tab-disclaimer'))
    await waitFor(() => expect(window.location.pathname).toBe('/disclaimer'))
    expect(screen.getByText(/Tuyên bố miễn trừ trách nhiệm pháp lý/i)).toBeTruthy()
  })

  it('opens the legal policy modal from landing footer links without navigating away', async () => {
    const user = userEvent.setup()
    window.history.replaceState(null, '', '/')
    const App = (await import('./App')).default

    render(<App />)

    await user.click(await screen.findByTestId('policy-link-privacy'))
    expect(await screen.findByTestId('legal-policy-dialog')).toBeTruthy()
    expect(screen.getByText(/Không nhập thông tin định danh cá nhân/i)).toBeTruthy()
    expect(window.location.pathname).toBe('/')

    await user.click(screen.getByRole('button', { name: 'Đóng thông tin pháp lý' }))
    await waitFor(() => expect(screen.queryByTestId('legal-policy-dialog')).toBeNull())
  })

  it('shows a calm sidebar guest note instead of an error banner when server history is disabled', async () => {
    const { ApiRequestError } = await import('./lib/api')
    apiMocks.loadConversations.mockRejectedValue(
      new ApiRequestError(503, 'history_unavailable', 'History request failed (503)'),
    )
    window.history.replaceState(null, '', '/chat')
    const App = (await import('./App')).default

    render(<App />)

    expect(await screen.findByTestId('sidebar-history-note')).toBeTruthy()
    expect(screen.queryByText(/Chưa tải được lịch sử hội thoại/i)).toBeNull()
    expect(screen.getByTestId('policy-links')).toBeTruthy()
  })
})
