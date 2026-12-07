import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AnswerPayload, Conversation, RequestStage, SessionState } from './types'

type SubscribeHandlers = {
  onStage: (stage: RequestStage) => void
  onCompleted: (payload: AnswerPayload) => void
  onError: (message: string) => void
}

const apiMocks = vi.hoisted(() => ({
  ask: vi.fn(),
  createCheckout: vi.fn(),
  createSession: vi.fn(),
  deleteConversation: vi.fn(),
  hasAuthenticatedUser: vi.fn(),
  isSessionExpired: vi.fn(),
  loadAccountPlan: vi.fn(),
  loadConversationMessages: vi.fn(),
  loadConversations: vi.fn(),
  loadPlanCatalog: vi.fn(),
  normalizeCitations: vi.fn(),
  pollRequestStatus: vi.fn(),
  renameConversation: vi.fn(),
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
    answerTextFromPayload: (payload: AnswerPayload) =>
      payload.answer ?? payload.outcome?.user_message ?? payload.clarification?.question ?? payload.error?.message ?? 'Fallback',
    apiModeLabel: () => 'Local mock',
    ask: apiMocks.ask,
    createCheckout: apiMocks.createCheckout,
    createSession: apiMocks.createSession,
    deleteConversation: apiMocks.deleteConversation,
    hasAuthenticatedUser: apiMocks.hasAuthenticatedUser,
    isSessionExpired: apiMocks.isSessionExpired,
    loadAccountPlan: apiMocks.loadAccountPlan,
    loadConversationMessages: apiMocks.loadConversationMessages,
    loadConversations: apiMocks.loadConversations,
    loadPlanCatalog: apiMocks.loadPlanCatalog,
    mergeCitationDetails: vi.fn((citations) => citations),
    normalizeCitations: apiMocks.normalizeCitations,
    pollRequestStatus: apiMocks.pollRequestStatus,
    renameConversation: apiMocks.renameConversation,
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

import App from './App'

const readySession: SessionState = {
  status: 'ready',
  csrfToken: 'csrf-test',
  expiresAt: Date.now() / 1000 + 1800,
  mock: true,
}

function composerForm(): HTMLElement {
  const form = document.querySelector('form.composer')
  if (!(form instanceof HTMLElement)) throw new Error('Expected form.composer')
  return form
}

function expectControlsIdle() {
  const textarea = screen.getByLabelText('Nhập câu hỏi') as HTMLTextAreaElement
  expect(textarea.disabled).toBe(false)
  const form = composerForm()
  expect(within(form).queryByRole('button', { name: /^Dừng$/i })).toBeNull()
  expect(within(form).getByRole('button', { name: /^Gửi$/i })).toBeTruthy()
}

async function submitQuestion(user: ReturnType<typeof userEvent.setup>, composer: HTMLElement, text: string) {
  fireEvent.change(composer, { target: { value: text } })
  await user.click(within(composerForm()).getByRole('button', { name: /^Gửi$/i }))
}

beforeEach(() => {
  window.history.replaceState(null, '', '/chat')
  apiMocks.createSession.mockResolvedValue(readySession)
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
  apiMocks.deleteConversation.mockResolvedValue(undefined)
  apiMocks.resolveCitations.mockResolvedValue([])
  apiMocks.normalizeCitations.mockImplementation((payload: AnswerPayload) =>
    Array.isArray(payload.citations)
      ? payload.citations.map((citation, index) =>
          typeof citation === 'string'
            ? { id: citation, title: `Nguon ${index + 1}`, provision: citation, verifierStatus: payload.source_verdict }
            : citation,
        )
      : [],
  )
  Element.prototype.scrollTo = vi.fn()
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: query.includes('prefers-reduced-motion'),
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
  vi.resetAllMocks()
})

describe('App request controls never get stuck', () => {
  it('unlocks controls after completion even when the conversation title starts with "Dừng"', async () => {
    const user = userEvent.setup()
    let handlers: SubscribeHandlers | undefined
    apiMocks.ask.mockResolvedValue({
      requestId: 'req-stop-title',
      eventUrl: '/v1/requests/req-stop-title/events',
      conversationId: 'conv-stop-title',
    })
    apiMocks.subscribeToRequest.mockImplementation((_url: string, nextHandlers: SubscribeHandlers) => {
      handlers = nextHandlers
      return vi.fn()
    })

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    await submitQuestion(user, composer, 'Dừng xe là gì và khi dừng xe có được tắt máy không?')

    await waitFor(() => expect(within(composerForm()).getByRole('button', { name: /^Dừng$/i })).toBeTruthy())
    expect(handlers).toBeDefined()

    act(() => {
      handlers!.onCompleted({
        ok: true,
        request_id: 'req-stop-title',
        status: 'completed',
        stage: 'completed',
        answer: 'Dừng xe là trạng thái đứng yên tạm thời.',
        citations: ['LAW-TTATGTDB-2024-P1::dieu_18::khoan_1::0179'],
      })
    })

    await waitFor(() => expectControlsIdle())
    expect(screen.getByText('Dừng xe là trạng thái đứng yên tạm thời.')).toBeTruthy()
    // Sidebar thread title starts with "Dừng", which must never be confused with the composer Stop button.
    expect(screen.getByRole('button', { name: /Dừng xe là gì/i })).toBeTruthy()
  })

  it.each([
    ['refused', { ok: false, status: 'refused', stage: 'refused', answer: 'Ngoài phạm vi tài liệu.' }],
    ['failed', { ok: false, status: 'failed', stage: 'failed', answer: 'Lỗi xử lý an toàn.' }],
    ['expired', { ok: false, status: 'expired', stage: 'expired', answer: 'Yêu cầu đã hết hạn.' }],
    ['cancelled', { ok: false, status: 'cancelled', stage: 'cancelled', answer: 'Yêu cầu đã bị hủy.' }],
    ['rejected', { ok: false, status: 'rejected', stage: 'rejected', answer: 'Yêu cầu bị từ chối.' }],
  ] as const)('unlocks composer and submit controls on terminal %s status', async (label, terminalPayload) => {
    const user = userEvent.setup()
    let handlers: SubscribeHandlers | undefined
    apiMocks.ask.mockResolvedValue({
      requestId: `req-${label}`,
      eventUrl: `/v1/requests/req-${label}/events`,
      conversationId: `conv-${label}`,
    })
    apiMocks.subscribeToRequest.mockImplementation((_url: string, nextHandlers: SubscribeHandlers) => {
      handlers = nextHandlers
      return vi.fn()
    })

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    await submitQuestion(user, composer, `Câu hỏi ${label}`)
    await waitFor(() => expect(handlers).toBeDefined())

    act(() => {
      handlers!.onCompleted({
        request_id: `req-${label}`,
        ...terminalPayload,
      })
    })

    await waitFor(() => expectControlsIdle())
    fireEvent.change(composer, { target: { value: 'Câu hỏi tiếp theo' } })
    expect(within(composerForm()).getByRole('button', { name: /^Gửi$/i })).toHaveProperty('disabled', false)
  })

  it('unlocks composer and clarification buttons on clarification_pending, and recovers if clarification ask fails', async () => {
    const user = userEvent.setup()
    let handlers: SubscribeHandlers | undefined
    apiMocks.ask
      .mockResolvedValueOnce({
        requestId: 'req-clarify-1',
        eventUrl: '/v1/requests/req-clarify-1/events',
        conversationId: 'conv-clarify',
      })
      .mockRejectedValueOnce(new Error('Tạm thời quá tải'))
      .mockResolvedValueOnce({
        requestId: 'req-clarify-2',
        eventUrl: '/v1/requests/req-clarify-2/events',
        conversationId: 'conv-clarify',
      })
    apiMocks.subscribeToRequest.mockImplementation((_url: string, nextHandlers: SubscribeHandlers) => {
      handlers = nextHandlers
      return vi.fn()
    })

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    await submitQuestion(user, composer, 'Vượt đèn đỏ phạt bao nhiêu?')
    await waitFor(() => expect(handlers).toBeDefined())

    act(() => {
      handlers!.onCompleted({
        ok: true,
        request_id: 'req-clarify-1',
        status: 'clarification_pending',
        stage: 'needs_clarification',
        clarification: {
          clarification_id: 'clarify-1',
          question: 'Bạn hỏi cho xe máy hay ô tô?',
          choices: [
            { value: 'motorcycle', label: 'Xe máy' },
            { value: 'car', label: 'Ô tô' },
          ],
        },
      })
    })

    await waitFor(() => expectControlsIdle())
    const clarificationBox = await screen.findByLabelText('Cần làm rõ câu hỏi')
    const choiceButton = within(clarificationBox).getByRole('button', { name: 'Xe máy' })
    expect(choiceButton).toHaveProperty('disabled', false)

    // Clarification ask fails -> controls unlock and clarification choices remain usable.
    await user.click(choiceButton)
    await waitFor(() => expectControlsIdle())
    expect(within(await screen.findByLabelText('Cần làm rõ câu hỏi')).getByRole('button', { name: 'Xe máy' })).toHaveProperty('disabled', false)

    // Retry clarification choice -> completes cleanly and unlocks controls.
    await user.click(within(screen.getByLabelText('Cần làm rõ câu hỏi')).getByRole('button', { name: 'Xe máy' }))
    await waitFor(() => expect(apiMocks.subscribeToRequest).toHaveBeenCalledTimes(2))
    act(() => {
      handlers!.onCompleted({
        ok: true,
        request_id: 'req-clarify-2',
        status: 'completed',
        stage: 'completed',
        answer: 'Xe máy vượt đèn đỏ phạt 4-6 triệu đồng.',
      })
    })

    await waitFor(() => expectControlsIdle())
    expect(screen.getByText('Xe máy vượt đèn đỏ phạt 4-6 triệu đồng.')).toBeTruthy()
  })

  it('unlocks controls when clarification_pending arrives without a clarification payload', async () => {
    const user = userEvent.setup()
    let handlers: SubscribeHandlers | undefined
    apiMocks.ask.mockResolvedValue({
      requestId: 'req-bad-clarify',
      eventUrl: '/v1/requests/req-bad-clarify/events',
      conversationId: 'conv-bad-clarify',
    })
    apiMocks.subscribeToRequest.mockImplementation((_url: string, nextHandlers: SubscribeHandlers) => {
      handlers = nextHandlers
      return vi.fn()
    })

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    await submitQuestion(user, composer, 'Câu hỏi thiếu dữ liệu làm rõ')
    await waitFor(() => expect(handlers).toBeDefined())

    act(() => {
      handlers!.onCompleted({
        ok: true,
        request_id: 'req-bad-clarify',
        status: 'clarification_pending',
        stage: 'needs_clarification',
      })
    })

    await waitFor(() => expectControlsIdle())
    expect(screen.getByText(/thiếu nội dung câu hỏi/i)).toBeTruthy()
  })

  it('unlocks controls when SSE errors and polling fallback either succeeds or fails', async () => {
    const user = userEvent.setup()
    let handlers: SubscribeHandlers | undefined
    apiMocks.ask
      .mockResolvedValueOnce({
        requestId: 'req-poll-ok',
        eventUrl: '/v1/requests/req-poll-ok/events',
        conversationId: 'conv-poll',
      })
      .mockResolvedValueOnce({
        requestId: 'req-poll-fail',
        eventUrl: '/v1/requests/req-poll-fail/events',
        conversationId: 'conv-poll',
      })
    apiMocks.subscribeToRequest.mockImplementation((_url: string, nextHandlers: SubscribeHandlers) => {
      handlers = nextHandlers
      return vi.fn()
    })
    apiMocks.pollRequestStatus
      .mockResolvedValueOnce({
        request_id: 'req-poll-ok',
        status: 'completed',
        stage: 'completed',
        answer: 'Kết quả từ polling fallback.',
      })
      .mockRejectedValueOnce(new Error('Poll timeout'))

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    await submitQuestion(user, composer, 'Câu hỏi 1')
    await waitFor(() => expect(handlers).toBeDefined())
    act(() => {
      handlers!.onError('Mat ket noi SSE')
    })

    await waitFor(() => expectControlsIdle())
    expect(screen.getByText('Kết quả từ polling fallback.')).toBeTruthy()

    await submitQuestion(user, composer, 'Câu hỏi 2')
    await waitFor(() => expect(apiMocks.subscribeToRequest).toHaveBeenCalledTimes(2))
    act(() => {
      handlers!.onError('Mat ket noi SSE')
    })

    await waitFor(() => expectControlsIdle())
    expect(await screen.findByText(/Poll timeout/)).toBeTruthy()
  })

  it('ignores stale ask() resolution after user clicks Stop and submits a second request', async () => {
    const user = userEvent.setup()
    let resolveFirstAsk: ((value: unknown) => void) | undefined
    let secondHandlers: SubscribeHandlers | undefined

    apiMocks.ask
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolveFirstAsk = resolve
          }),
      )
      .mockResolvedValueOnce({
        requestId: 'req-second',
        eventUrl: '/v1/requests/req-second/events',
        conversationId: 'conv-second',
      })

    apiMocks.subscribeToRequest.mockImplementation((_url: string, nextHandlers: SubscribeHandlers) => {
      secondHandlers = nextHandlers
      return vi.fn()
    })

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    // Submit Request 1 and immediately click Stop while ask() is still pending.
    await submitQuestion(user, composer, 'Câu hỏi bị dừng sớm')
    const stopBtn = await within(composerForm()).findByRole('button', { name: /^Dừng$/i })
    await user.click(stopBtn)
    await waitFor(() => expectControlsIdle())

    // Submit Request 2 before Request 1's ask() settles.
    await submitQuestion(user, composer, 'Câu hỏi mới')
    await waitFor(() => expect(secondHandlers).toBeDefined())

    // Now Request 1's stale ask() resolves; it must NOT hijack activeRequestTarget or open a stale stream.
    await act(async () => {
      resolveFirstAsk?.({
        requestId: 'req-first-stale',
        eventUrl: '/v1/requests/req-first-stale/events',
        conversationId: 'conv-first-stale',
      })
      await Promise.resolve()
    })

    expect(apiMocks.subscribeToRequest).toHaveBeenCalledTimes(1)
    expect(apiMocks.subscribeToRequest).toHaveBeenCalledWith('/v1/requests/req-second/events', expect.any(Object))

    act(() => {
      secondHandlers!.onCompleted({
        ok: true,
        request_id: 'req-second',
        status: 'completed',
        stage: 'completed',
        answer: 'Câu trả lời của yêu cầu thứ hai.',
      })
    })

    await waitFor(() => expectControlsIdle())
    expect(screen.getByText('Câu trả lời của yêu cầu thứ hai.')).toBeTruthy()
  })

  it('unlocks controls when deleting the active conversation mid-request', async () => {
    const user = userEvent.setup()
    const cleanupSpy = vi.fn()
    const serverConversation: Conversation = {
      id: 'conv-delete-active',
      title: 'Hội thoại đang chạy',
      createdAt: 1,
      updatedAt: 2,
      messages: [],
    }
    apiMocks.loadConversations.mockResolvedValue([serverConversation])
    apiMocks.ask.mockResolvedValue({
      requestId: 'req-del',
      eventUrl: '/v1/requests/req-del/events',
      conversationId: 'conv-delete-active',
    })
    apiMocks.subscribeToRequest.mockReturnValue(cleanupSpy)

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    await submitQuestion(user, composer, 'Câu hỏi trước khi xóa')
    await within(composerForm()).findByRole('button', { name: /^Dừng$/i })

    await user.click(screen.getByRole('button', { name: 'Xóa hội thoại' }))
    await waitFor(() => expectControlsIdle())
    expect(cleanupSpy).toHaveBeenCalled()
  })

  it('creates a fallback conversation when initial history load fails so submit is never silently dropped', async () => {
    const user = userEvent.setup()
    let handlers: SubscribeHandlers | undefined
    apiMocks.loadConversations.mockRejectedValue(new Error('history unavailable'))
    apiMocks.ask.mockResolvedValue({
      requestId: 'req-after-history-err',
      eventUrl: '/v1/requests/req-after-history-err/events',
      conversationId: 'conv-recovered',
    })
    apiMocks.subscribeToRequest.mockImplementation((_url: string, nextHandlers: SubscribeHandlers) => {
      handlers = nextHandlers
      return vi.fn()
    })

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    await submitQuestion(user, composer, 'Câu hỏi khi lịch sử lỗi')

    await waitFor(() => expect(apiMocks.ask).toHaveBeenCalledTimes(1))
    act(() => {
      handlers!.onCompleted({
        ok: true,
        request_id: 'req-after-history-err',
        status: 'completed',
        stage: 'completed',
        answer: 'Đã trả lời bình thường.',
      })
    })
    await waitFor(() => expectControlsIdle())
  })

  it('still unlocks controls even if citation normalization throws during completion', async () => {
    const user = userEvent.setup()
    let handlers: SubscribeHandlers | undefined
    apiMocks.ask.mockResolvedValue({
      requestId: 'req-throw-cite',
      eventUrl: '/v1/requests/req-throw-cite/events',
      conversationId: 'conv-throw-cite',
    })
    apiMocks.subscribeToRequest.mockImplementation((_url: string, nextHandlers: SubscribeHandlers) => {
      handlers = nextHandlers
      return vi.fn()
    })
    apiMocks.normalizeCitations.mockImplementationOnce(() => {
      throw new Error('Malformed citations')
    })

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    await submitQuestion(user, composer, 'Câu hỏi lỗi citation')
    await waitFor(() => expect(handlers).toBeDefined())

    expect(() =>
      handlers!.onCompleted({
        ok: true,
        request_id: 'req-throw-cite',
        status: 'completed',
        stage: 'completed',
        answer: 'Nội dung',
      }),
    ).toThrow('Malformed citations')

    await waitFor(() => expectControlsIdle())
  })

  it('keeps vehicle context tags mutually exclusive and resets selected tags after sending', async () => {
    const user = userEvent.setup()
    let handlers: SubscribeHandlers | undefined
    apiMocks.ask.mockResolvedValue({
      requestId: 'req-tags',
      eventUrl: '/v1/requests/req-tags/events',
      conversationId: 'conv-tags',
    })
    apiMocks.subscribeToRequest.mockImplementation((_url: string, nextHandlers: SubscribeHandlers) => {
      handlers = nextHandlers
      return vi.fn()
    })

    render(<App />)

    const composer = await screen.findByLabelText('Nhập câu hỏi')
    await waitFor(() => expect((composer as HTMLTextAreaElement).disabled).toBe(false))

    const motorbikeBtn = screen.getByRole('button', { name: 'Xe máy' })
    const carBtn = screen.getByRole('button', { name: 'Ô tô' })
    const fineBtn = screen.getByRole('button', { name: 'Mức phạt' })

    await user.click(motorbikeBtn)
    await user.click(fineBtn)
    expect(motorbikeBtn.getAttribute('aria-pressed')).toBe('true')
    expect(fineBtn.getAttribute('aria-pressed')).toBe('true')

    await user.click(carBtn)
    expect(carBtn.getAttribute('aria-pressed')).toBe('true')
    expect(motorbikeBtn.getAttribute('aria-pressed')).toBe('false')

    await submitQuestion(user, composer, 'Vượt đèn đỏ bị phạt sao?')

    await waitFor(() => expect(apiMocks.ask).toHaveBeenCalledTimes(1))
    expect(apiMocks.ask.mock.calls[0][1].clientTags).toEqual(['fine', 'car'])
    expect(carBtn.getAttribute('aria-pressed')).toBe('false')
    expect(fineBtn.getAttribute('aria-pressed')).toBe('false')

    act(() => {
      handlers!.onCompleted({
        ok: true,
        request_id: 'req-tags',
        status: 'completed',
        stage: 'completed',
        answer: 'Đã trả lời.',
      })
    })
    await waitFor(() => expectControlsIdle())
  })
})
