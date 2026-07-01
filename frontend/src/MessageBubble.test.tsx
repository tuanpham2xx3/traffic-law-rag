import * as Tooltip from '@radix-ui/react-tooltip'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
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

    expect(screen.getByLabelText('Can lam ro cau hoi')).toBeTruthy()
    expect(screen.getByText('Can lam ro')).toBeTruthy()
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

    await user.click(screen.getByRole('button', { name: 'Toi khong biet' }))
    expect(onClarification).toHaveBeenLastCalledWith('Toi khong chac', 'answer')

    await user.click(screen.getByRole('button', { name: 'Huy' }))
    expect(onClarification).toHaveBeenLastCalledWith('Huy lam ro', 'cancel')

    await user.type(screen.getByLabelText('Tra loi bang noi dung khac'), 'Bien so xe')
    await user.click(screen.getByRole('button', { name: 'Hoi cau moi' }))
    expect(onClarification).toHaveBeenLastCalledWith('Bien so xe', 'new_question')

    await user.click(screen.getByRole('button', { name: 'Gui lam ro' }))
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

    expect(screen.queryByLabelText('Can lam ro cau hoi')).toBeNull()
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

    await user.click(screen.getByRole('button', { name: /\[1\] Dieu 1/ }))
    expect(onCitation).toHaveBeenCalledWith(expect.objectContaining({ id: 'LAW-1::chunk-1' }))
    expect(screen.getByText('Trace trace-1')).toBeTruthy()

    const actions = screen.getByLabelText('Hanh dong tin nhan')
    expect(within(actions).getByRole('button', { name: 'Danh dau huu ich' })).toHaveProperty('disabled', true)
    expect(within(actions).getByRole('button', { name: 'Bao cao cau tra loi' })).toHaveProperty('disabled', true)
    await user.click(within(actions).getByRole('button', { name: 'Danh dau huu ich' }))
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

    await user.click(screen.getByRole('checkbox', { name: 'Sai trich dan' }))
    expect(onFeedbackDetail).toHaveBeenCalledWith({ feedbackCategories: ['incorrect', 'wrong_citation'] })

    fireEvent.change(screen.getByPlaceholderText('Ghi chu tuy chon, khong nhap thong tin ca nhan.'), {
      target: { value: 'Can kiem tra lai' },
    })
    expect(onFeedbackDetail).toHaveBeenLastCalledWith({ feedbackComment: 'Can kiem tra lai' })

    await user.click(screen.getByRole('button', { name: 'Gui ly do' }))
    expect(onSubmitFeedbackDetail).toHaveBeenCalledTimes(1)
  })
})
