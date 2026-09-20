import * as Tooltip from '@radix-ui/react-tooltip'
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MessageBubble } from './components/MessageBubble'
import type { ChatMessage } from './types'

function renderBubble(message: ChatMessage, overrides: Partial<Parameters<typeof MessageBubble>[0]> = {}) {
  const props = {
    message,
    onCitation: vi.fn(),
    onCopy: vi.fn(),
    onRetry: vi.fn(),
    onFeedback: vi.fn(),
    onFeedbackDetail: vi.fn(),
    onSubmitFeedbackDetail: vi.fn(),
    onClarification: vi.fn(),
    clarificationDisabled: false,
    ...overrides,
  }

  render(
    <Tooltip.Provider>
      <MessageBubble {...props} />
    </Tooltip.Provider>,
  )

  return props
}

afterEach(() => {
  cleanup()
})

describe('MessageBubble', () => {
  it('reveals a newly verified answer gradually, then exposes citations', async () => {
    vi.useFakeTimers()
    window.matchMedia = vi.fn().mockReturnValue({ matches: false }) as typeof window.matchMedia
    const base: ChatMessage = {
      id: 'stream-message',
      role: 'assistant',
      content: '',
      createdAt: Date.now(),
      stage: 'verifying_answer',
      citations: [{ id: 'LAW-1::chunk-1', provision: 'Điều 1' }],
    }
    const props = {
      message: base,
      onCitation: vi.fn(),
      onCopy: vi.fn(),
      onRetry: vi.fn(),
      onFeedback: vi.fn(),
      onFeedbackDetail: vi.fn(),
      onSubmitFeedbackDetail: vi.fn(),
      onClarification: vi.fn(),
      clarificationDisabled: false,
    }
    const view = render(<Tooltip.Provider><MessageBubble {...props} /></Tooltip.Provider>)
    const answer = 'Đây là câu trả lời đã được kiểm tra từ nguồn pháp luật hiện hành.'

    view.rerender(<Tooltip.Provider><MessageBubble {...props} message={{ ...base, content: answer, stage: 'completed' }} /></Tooltip.Provider>)
    await act(async () => { await vi.advanceTimersByTimeAsync(1) })

    expect(document.querySelector('.answer-revealing')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Mở nguồn 1/ })).toBeNull()

    await act(async () => { await vi.runAllTimersAsync() })
    expect(screen.getByText(answer)).toBeTruthy()
    expect(screen.getByRole('button', { name: /Mở nguồn 1/ })).toBeTruthy()
    vi.useRealTimers()
  })

  it('shows historical completed answers immediately without replaying the reveal', () => {
    renderBubble({
      id: 'history-message',
      role: 'assistant',
      content: 'Nội dung lịch sử.',
      createdAt: Date.now(),
      stage: 'completed',
    })

    expect(screen.getByText('Nội dung lịch sử.')).toBeTruthy()
    expect(document.querySelector('.answer-revealing')).toBeNull()
  })

  it('does not replay a server-streamed verified answer on completion', () => {
    const base: ChatMessage = {
      id: 'server-stream-message',
      role: 'assistant',
      content: 'Phần đầu ',
      createdAt: Date.now(),
      stage: 'verifying_answer',
      serverStreamed: true,
    }
    const props = {
      message: base,
      onCitation: vi.fn(),
      onCopy: vi.fn(),
      onRetry: vi.fn(),
      onFeedback: vi.fn(),
      onFeedbackDetail: vi.fn(),
      onSubmitFeedbackDetail: vi.fn(),
      onClarification: vi.fn(),
      clarificationDisabled: false,
    }
    const view = render(<Tooltip.Provider><MessageBubble {...props} /></Tooltip.Provider>)

    view.rerender(
      <Tooltip.Provider>
        <MessageBubble {...props} message={{ ...base, content: 'Phần đầu phần cuối.', stage: 'completed' }} />
      </Tooltip.Provider>,
    )

    expect(screen.getByText('Phần đầu phần cuối.')).toBeTruthy()
    expect(document.querySelector('.answer-revealing')).toBeNull()
  })

  it('renders hostile answer markup as plain text without scripts or links', () => {
    const hostile = '<script>alert(1)</script><a href="javascript:alert(2)">Luật</a>'
    renderBubble({
      id: 'hostile-message',
      role: 'assistant',
      content: hostile,
      createdAt: Date.now(),
      stage: 'completed',
    })

    expect(screen.getByText(hostile)).toBeTruthy()
    expect(document.querySelector('script')).toBeNull()
    expect(document.querySelector('a')).toBeNull()
  })

  it('keeps needs_clarification as an intermediate state without final answer affordances', () => {
    renderBubble({
      id: 'message-1',
      role: 'assistant',
      content: 'Can bo sung thong tin nao?',
      createdAt: Date.now(),
      stage: 'needs_clarification',
      traceId: 'trace-should-not-render',
      citations: [{ id: 'LAW-1::chunk-1', provision: 'Dieu 1' }],
      clarification: {
        clarification_id: 'clarification-1',
        question: 'Can bo sung thong tin nao?',
        choices: [{ value: 'motorbike', label: 'Xe may' }],
      },
    })

    expect(screen.getByLabelText('Cần làm rõ câu hỏi')).toBeTruthy()
    expect(screen.getByText('Cần làm rõ')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /\[1\]/ })).toBeNull()
    expect(screen.queryByText(/Trace trace-should-not-render/)).toBeNull()
    expect(screen.queryByRole('button', { name: 'Danh dau huu ich' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Bao cao cau tra loi' })).toBeNull()
  })

  it('submits clarification choices, free text, unknown, cancel, and new question actions', async () => {
    const user = userEvent.setup()
    const onClarification = vi.fn()
    renderBubble(
      {
        id: 'message-1',
        role: 'assistant',
        content: 'Can bo sung thong tin nao?',
        createdAt: Date.now(),
        stage: 'needs_clarification',
        clarification: {
          clarification_id: 'clarification-1',
          question: 'Can bo sung thong tin nao?',
          choices: [
            { value: 'motorbike', label: 'Xe may' },
            { value: 'unknown', label: 'Toi khong chac' },
          ],
        },
      },
      { onClarification },
    )

    await user.click(screen.getByRole('button', { name: 'Xe may' }))
    expect(onClarification).toHaveBeenLastCalledWith('Xe may', 'answer')

    await user.click(screen.getByRole('button', { name: 'Tôi không biết' }))
    expect(onClarification).toHaveBeenLastCalledWith('Toi khong chac', 'answer')

    await user.click(screen.getByRole('button', { name: 'Hủy' }))
    expect(onClarification).toHaveBeenLastCalledWith('Hủy làm rõ', 'cancel')

    await user.type(screen.getByLabelText('Trả lời bằng nội dung khác'), 'Bien so xe')
    await user.click(screen.getByRole('button', { name: 'Hỏi câu mới' }))
    expect(onClarification).toHaveBeenLastCalledWith('Bien so xe', 'new_question')

    await user.click(screen.getByRole('button', { name: 'Gửi làm rõ' }))
    expect(onClarification).toHaveBeenLastCalledWith('Bien so xe', 'answer')
  })

  it('hides clarification actions while the submitted response is being handled', () => {
    renderBubble({
      id: 'message-1',
      role: 'assistant',
      content: 'Can bo sung thong tin nao?',
      createdAt: Date.now(),
      stage: 'needs_clarification',
      clarificationHandled: true,
      clarification: {
        clarification_id: 'clarification-1',
        question: 'Can bo sung thong tin nao?',
        choices: [{ value: 'motorbike', label: 'Xe may' }],
      },
    })

    expect(screen.queryByLabelText('Cần làm rõ câu hỏi')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Xe may' })).toBeNull()
  })

  it('renders completed citations and keeps feedback disabled without a backend message ID', async () => {
    const user = userEvent.setup()
    const onCitation = vi.fn()
    const onFeedback = vi.fn()

    renderBubble(
      {
        id: 'message-1',
        role: 'assistant',
        content: 'Cau tra loi da xac minh.',
        createdAt: Date.now(),
        stage: 'completed',
        traceId: 'trace-1',
        citations: [{ id: 'LAW-1::chunk-1', provision: 'Dieu 1' }],
      },
      { onCitation, onFeedback },
    )

    await user.click(screen.getByRole('button', { name: /Mở nguồn 1: LAW-1, Dieu 1/ }))
    expect(onCitation).toHaveBeenCalledWith(expect.objectContaining({ id: 'LAW-1::chunk-1' }))
    expect(screen.queryByText('Trace trace-1')).toBeNull()

    const actions = screen.getByLabelText('Hành động tin nhắn')
    expect(within(actions).getByRole('button', { name: 'Đánh dấu hữu ích' })).toHaveProperty('disabled', true)
    expect(within(actions).getByRole('button', { name: 'Báo cáo câu trả lời' })).toHaveProperty('disabled', true)
    await user.click(within(actions).getByRole('button', { name: 'Đánh dấu hữu ích' }))
    expect(onFeedback).not.toHaveBeenCalled()
  })

  it('locks like and dislike controls after one successful feedback action', async () => {
    const user = userEvent.setup()
    const onFeedback = vi.fn()

    renderBubble(
      {
        id: 'message-1',
        role: 'assistant',
        content: 'Cau tra loi da xac minh.',
        createdAt: Date.now(),
        stage: 'completed',
        backendMessageId: 'backend-message-1',
        feedbackState: 'liked',
      },
      { onFeedback },
    )

    const actions = document.querySelector('.message-actions') as HTMLElement
    const buttons = within(actions).getAllByRole('button')
    expect(buttons[2]).toHaveProperty('disabled', true)
    expect(buttons[3]).toHaveProperty('disabled', true)

    await user.click(buttons[3])
    expect(onFeedback).not.toHaveBeenCalled()
  })

  it('updates feedback detail and submits the second explicit dislike action', async () => {
    const user = userEvent.setup()
    const onFeedbackDetail = vi.fn()
    const onSubmitFeedbackDetail = vi.fn()

    renderBubble(
      {
        id: 'message-1',
        role: 'assistant',
        content: 'Cau tra loi da xac minh.',
        createdAt: Date.now(),
        stage: 'completed',
        backendMessageId: 'backend-message-1',
        feedbackDetailOpen: true,
        feedbackCategories: ['incorrect'],
        feedbackComment: '',
      },
      { onFeedbackDetail, onSubmitFeedbackDetail },
    )

    await user.click(screen.getByRole('checkbox', { name: 'Sai trích dẫn' }))
    expect(onFeedbackDetail).toHaveBeenCalledWith({ feedbackCategories: ['incorrect', 'wrong_citation'] })

    fireEvent.change(screen.getByPlaceholderText('Ghi chú tùy chọn, không nhập thông tin cá nhân.'), {
      target: { value: 'Can kiem tra lai' },
    })
    expect(onFeedbackDetail).toHaveBeenLastCalledWith({ feedbackComment: 'Can kiem tra lai' })

    await user.click(screen.getByRole('button', { name: 'Gửi lý do' }))
    expect(onSubmitFeedbackDetail).toHaveBeenCalledTimes(1)
  })

  it('requires a reason before submitting dislike detail and resets when closed', async () => {
    const user = userEvent.setup()
    const onFeedbackDetail = vi.fn()
    const onSubmitFeedbackDetail = vi.fn()

    renderBubble(
      {
        id: 'message-1',
        role: 'assistant',
        content: 'Cau tra loi da xac minh.',
        createdAt: Date.now(),
        stage: 'completed',
        backendMessageId: 'backend-message-1',
        feedbackDetailOpen: true,
        feedbackCategories: [],
        feedbackComment: '',
      },
      { onFeedbackDetail, onSubmitFeedbackDetail },
    )

    const detailForm = document.querySelector('.feedback-detail') as HTMLElement
    const buttons = within(detailForm).getAllByRole('button')
    expect(buttons[1]).toHaveProperty('disabled', true)

    await user.click(buttons[1])
    expect(onSubmitFeedbackDetail).not.toHaveBeenCalled()

    await user.click(buttons[0])
    expect(onFeedbackDetail).toHaveBeenCalledWith({
      feedbackDetailOpen: false,
      feedbackCategories: [],
      feedbackComment: '',
    })
  })
})
