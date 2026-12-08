import { useEffect, useMemo, useRef, useState } from 'react'
import * as Tooltip from '@radix-ui/react-tooltip'
import { Copy, RotateCcw, ThumbsDown, ThumbsUp } from 'lucide-react'
import type {
  ChatMessage,
  Citation,
  ClarificationAction,
  ClarificationPrompt as ClarificationPromptType,
  FeedbackCategory,
  FeedbackRating,
  RequestStage,
} from '../types'
import { citationDisplay } from '../lib/citationDisplay'

const STAGE_LABELS: Record<RequestStage, string> = {
  idle: 'Sẵn sàng',
  accepted: 'Đã nhận yêu cầu',
  queued: 'Đang xếp hàng',
  retrieving: 'Đang truy xuất nguồn',
  verifying_sources: 'Đang kiểm tra nguồn',
  generating: 'Đang tạo câu trả lời',
  verifying_answer: 'Đang kiểm tra câu trả lời',
  needs_clarification: 'Cần làm rõ',
  completed: 'Đã xác minh',
  refused: 'Từ chối an toàn',
  failed: 'Lỗi có kiểm soát',
  expired: 'Yêu cầu hết hạn',
  cancelled: 'Yêu cầu đã hủy',
  rejected: 'Yêu cầu bị từ chối',
}

const FEEDBACK_CATEGORIES: Array<{ value: FeedbackCategory; label: string }> = [
  { value: 'incorrect', label: 'Sai nội dung' },
  { value: 'outdated_law', label: 'Văn bản cũ/hết hiệu lực' },
  { value: 'wrong_citation', label: 'Sai trích dẫn' },
  { value: 'unclear', label: 'Khó hiểu' },
  { value: 'irrelevant', label: 'Không đúng câu hỏi' },
]

const OUTCOME_LABELS: Record<string, string> = {
  source_abstention: 'Chưa xác minh đủ căn cứ',
  corpus_gap: 'Chưa có đủ tài liệu',
  jurisdiction_gap: 'Ngoài phạm vi hiện tại',
  live_data_gap: 'Cần dữ liệu thực tế',
  security_refusal: 'Không thể hỗ trợ yêu cầu này',
  invalid_request: 'Cần gửi lại câu hỏi',
}

export function MessageBubble({
  message,
  onCitation,
  onCopy,
  onRetry,
  onFeedback,
  onFeedbackDetail,
  onSubmitFeedbackDetail,
  onClarification,
  clarificationDisabled,
}: {
  message: ChatMessage
  onCitation: (citation: Citation) => void
  onCopy: () => void
  onRetry: () => void
  onFeedback: (rating: FeedbackRating) => void
  onFeedbackDetail: (patch: Pick<Partial<ChatMessage>, 'feedbackCategories' | 'feedbackComment' | 'feedbackDetailOpen'>) => void
  onSubmitFeedbackDetail: () => void
  onClarification: (text: string, action: ClarificationAction) => void
  clarificationDisabled: boolean
}) {
  const assistant = message.role === 'assistant'
  const finalAnswer = assistant && message.stage === 'completed'
  const revealEnabled = assistant && message.animateResponse === true && message.stage === 'completed'
  const { text: visibleContent, complete: revealComplete } = useAdaptiveReveal(message.content, revealEnabled)
  const clarification =
    assistant && message.stage === 'needs_clarification' && !message.clarificationHandled ? message.clarification : null
  const selectedCategories = message.feedbackCategories ?? []
  const feedbackComment = message.feedbackComment ?? ''
  const hasFeedbackReason = selectedCategories.length > 0 || feedbackComment.trim().length > 0
  const feedbackSubmitted = message.feedbackState === 'liked' || message.feedbackState === 'disliked'
  const feedbackBusy = message.feedbackState === 'sending' || message.feedbackState === 'detail_sending'
  const feedbackDisabled =
    message.stage !== 'completed' || (!message.backendMessageId && !message.requestId) || feedbackSubmitted || feedbackBusy || Boolean(message.feedbackDetailOpen)
  const messageState = !assistant
    ? 'sent'
    : clarification
      ? 'clarification_pending'
      : message.stage === 'failed' || message.stage === 'expired' || message.stage === 'cancelled' || message.stage === 'rejected'
        ? 'error'
        : message.stage === 'refused'
          ? 'refused'
          : finalAnswer
            ? revealComplete
              ? 'completed'
              : 'revealing'
            : 'loading'

  return (
    <article className="message" data-role={message.role} data-testid="message-bubble" data-state={messageState}>
      <div className="message-body">
        {assistant && message.stage && message.stage !== 'completed' ? <ProgressStrip stage={message.stage} outcomeType={message.outcome?.type} /> : null}
        {message.content ? <p aria-live={revealEnabled ? undefined : 'polite'}>{visibleContent}</p> : assistant ? <SkeletonAnswer /> : null}
        {clarification ? (
          <ClarificationPrompt prompt={clarification} onSubmit={onClarification} disabled={clarificationDisabled} />
        ) : null}
        {finalAnswer && revealComplete && message.citations && message.citations.length > 0 ? (
          <div className="citation-row">
            {message.citations.map((citation, index) => {
              const display = citationDisplay(citation)
              return (
                <button
                  type="button"
                  key={citation.id}
                  data-testid="citation-chip"
                  title={display.raw}
                  aria-label={`Mở nguồn ${index + 1}: ${display.compact}`}
                  onClick={() => onCitation(citation)}
                >
                  <span>[{index + 1}]</span>
                  <span>{display.compact}</span>
                </button>
              )
            })}
          </div>
        ) : null}
      </div>
      {!assistant || Boolean(message.content) ? (
        <div className="message-actions" aria-label="Hành động tin nhắn">
          <IconButton label="Sao chép" onClick={onCopy}>
            <Copy size={15} />
          </IconButton>
          {finalAnswer ? (
            <>
              <IconButton label="Thử lại" onClick={onRetry}>
                <RotateCcw size={15} />
              </IconButton>
              <IconButton
                label={message.feedbackState === 'liked' ? 'Đã ghi nhận hữu ích' : 'Đánh dấu hữu ích'}
                onClick={() => onFeedback('like')}
                disabled={feedbackDisabled}
              >
                <ThumbsUp size={15} />
              </IconButton>
              <IconButton
                label={message.feedbackState === 'disliked' ? 'Đã gửi báo cáo' : 'Báo cáo câu trả lời'}
                onClick={() => onFeedback('dislike')}
                disabled={feedbackDisabled}
              >
                <ThumbsDown size={15} />
              </IconButton>
            </>
          ) : null}
        </div>
      ) : null}
      {message.feedbackState === 'sending' ? <small className="feedback-note">Đang gửi phản hồi...</small> : null}
      {message.feedbackState === 'detail_sending' ? <small className="feedback-note">Đang gửi lý do...</small> : null}
      {message.feedbackState === 'failed' ? <small className="feedback-note">Chưa gửi được phản hồi.</small> : null}
      {finalAnswer && message.feedbackDetailOpen ? (
        <form
          className="feedback-detail"
          onSubmit={(event) => {
            event.preventDefault()
            onSubmitFeedbackDetail()
          }}
        >
          <p>Chọn ít nhất một lý do hoặc nhập ghi chú để gửi báo cáo.</p>
          <div className="feedback-category-grid">
            {FEEDBACK_CATEGORIES.map((category) => (
              <label key={category.value}>
                <input
                  type="checkbox"
                  checked={selectedCategories.includes(category.value)}
                  onChange={(event) => {
                    const next = event.currentTarget.checked
                      ? [...selectedCategories, category.value]
                      : selectedCategories.filter((value) => value !== category.value)
                    onFeedbackDetail({ feedbackCategories: next })
                  }}
                />
                <span>{category.label}</span>
              </label>
            ))}
          </div>
          <label className="sr-only" htmlFor={`feedback-comment-${message.id}`}>Ghi chú phản hồi</label>
          <textarea
            id={`feedback-comment-${message.id}`}
            value={feedbackComment}
            maxLength={500}
            placeholder="Ghi chú tùy chọn, không nhập thông tin cá nhân."
            onChange={(event) => onFeedbackDetail({ feedbackComment: event.currentTarget.value })}
          />
          <div className="feedback-detail-actions">
            <button
              type="button"
              className="inline-action"
              onClick={() => onFeedbackDetail({ feedbackDetailOpen: false, feedbackCategories: [], feedbackComment: '' })}
            >
              Đóng
            </button>
            <button type="submit" className="inline-action" disabled={!hasFeedbackReason || feedbackBusy}>
              Gửi lý do
            </button>
          </div>
        </form>
      ) : null}
    </article>
  )
}

function ClarificationPrompt({
  prompt,
  onSubmit,
  disabled,
}: {
  prompt: ClarificationPromptType
  onSubmit: (text: string, action: ClarificationAction) => void
  disabled: boolean
}) {
  const [value, setValue] = useState('')
  const firstActionRef = useRef<HTMLElement | null>(null)

  useEffect(() => {
    firstActionRef.current?.focus()
  }, [prompt.clarification_id])

  const choices = prompt.choices ?? []
  const unknownChoice = choices.find((choice) => choice.value === 'unknown')

  return (
    <section className="clarification-box" data-testid="clarification-box" aria-live="polite" aria-label="Cần làm rõ câu hỏi">
      {choices.length > 0 ? (
        <div className="clarification-choice-grid">
          {choices.map((choice, index) => (
            <button
              type="button"
              key={choice.value}
              ref={
                index === 0
                  ? (node) => {
                      firstActionRef.current = node
                    }
                  : undefined
              }
              onClick={() => onSubmit(choice.label, 'answer')}
              disabled={disabled}
            >
              {choice.label}
            </button>
          ))}
        </div>
      ) : null}
      <form
        className="clarification-freeform"
        onSubmit={(event) => {
          event.preventDefault()
          const clean = value.trim()
          if (clean) onSubmit(clean, 'answer')
        }}
      >
        <label htmlFor={`clarification-${prompt.clarification_id}`}>Trả lời bằng nội dung khác</label>
        <textarea
          id={`clarification-${prompt.clarification_id}`}
          ref={
            choices.length === 0
              ? (node) => {
                  firstActionRef.current = node
                }
              : undefined
          }
          value={value}
          onChange={(event) => setValue(event.currentTarget.value)}
          rows={2}
          placeholder="Nhập thông tin bổ sung nếu các lựa chọn chưa phù hợp"
          disabled={disabled}
        />
        <div className="clarification-actions">
          {unknownChoice ? (
            <button type="button" className="inline-action" disabled={disabled} onClick={() => onSubmit(unknownChoice.label, 'answer')}>
              Tôi không biết
            </button>
          ) : null}
          <button type="button" className="inline-action" disabled={disabled} onClick={() => onSubmit('Hủy làm rõ', 'cancel')}>
            Hủy
          </button>
          <button type="button" className="inline-action" disabled={disabled || !value.trim()} onClick={() => onSubmit(value.trim(), 'new_question')}>
            Hỏi câu mới
          </button>
          <button type="submit" className="inline-action" disabled={disabled || !value.trim()}>
            Gửi làm rõ
          </button>
        </div>
      </form>
    </section>
  )
}

function ProgressStrip({ stage, outcomeType }: { stage: RequestStage; outcomeType?: string }) {
  const order: RequestStage[] = ['accepted', 'queued', 'retrieving', 'verifying_sources', 'generating', 'verifying_answer']
  const index = Math.max(0, order.indexOf(stage))

  return (
    <div className="progress-strip" aria-live="polite">
      <span>{outcomeType ? OUTCOME_LABELS[outcomeType] ?? STAGE_LABELS[stage] : STAGE_LABELS[stage]}</span>
      <div>
        {order.map((item, itemIndex) => (
          <i key={item} data-active={itemIndex <= index} />
        ))}
      </div>
    </div>
  )
}

function splitGraphemes(value: string): string[] {
  if (typeof Intl !== 'undefined' && 'Segmenter' in Intl) {
    const segmenter = new Intl.Segmenter('vi', { granularity: 'grapheme' })
    return Array.from(segmenter.segment(value), (item) => item.segment)
  }
  return Array.from(value)
}

function revealDuration(length: number): number {
  if (length <= 0) return 0
  const targetRate = length < 120 ? 30 : length <= 500 ? 48 : length <= 1200 ? 85 : 150
  return Math.min(7000, Math.max(1200, (length / targetRate) * 1000))
}

function useAdaptiveReveal(content: string, enabled: boolean): { text: string; complete: boolean } {
  const reducedMotion =
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const animate = enabled && !reducedMotion
  const graphemes = useMemo(() => (animate ? splitGraphemes(content) : []), [animate, content])
  const [visibleCount, setVisibleCount] = useState(0)

  useEffect(() => {
    if (!animate) return
    setVisibleCount(0)
    if (graphemes.length === 0) return
    const tickMs = 32
    const duration = revealDuration(graphemes.length)
    const perTick = Math.max(1, Math.ceil(graphemes.length / Math.max(1, duration / tickMs)))
    const timer = window.setInterval(() => {
      setVisibleCount((current) => {
        const next = Math.min(graphemes.length, current + perTick)
        if (next >= graphemes.length) window.clearInterval(timer)
        return next
      })
    }, tickMs)
    return () => window.clearInterval(timer)
  }, [animate, graphemes])

  if (!animate) {
    return { text: content, complete: true }
  }

  return {
    text: graphemes.slice(0, visibleCount).join(''),
    complete: visibleCount >= graphemes.length,
  }
}

function SkeletonAnswer() {
  return (
    <div className="skeleton-answer" aria-label="Đang chờ câu trả lời đã xác minh">
      <span />
      <span />
      <span />
    </div>
  )
}

function IconButton({
  label,
  onClick,
  className = '',
  disabled = false,
  children,
}: {
  label: string
  onClick?: () => void
  className?: string
  disabled?: boolean
  children: React.ReactNode
}) {
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>
        <button type="button" className={`icon-button ${className}`} onClick={onClick} aria-label={label} disabled={disabled}>
          {children}
        </button>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content sideOffset={8} className="tooltip">
          {label}
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  )
}
