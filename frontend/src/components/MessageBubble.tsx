import { useEffect, useRef, useState } from 'react'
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

const STAGE_LABELS: Record<RequestStage, string> = {
  idle: 'San sang',
  accepted: 'Da nhan yeu cau',
  queued: 'Dang xep hang',
  retrieving: 'Dang truy xuat nguon',
  verifying_sources: 'Dang kiem tra nguon',
  generating: 'Dang tao cau tra loi',
  verifying_answer: 'Dang kiem tra cau tra loi',
  needs_clarification: 'Can lam ro',
  completed: 'Da xac minh',
  refused: 'Tu choi an toan',
  failed: 'Loi co kiem soat',
}

const FEEDBACK_CATEGORIES: Array<{ value: FeedbackCategory; label: string }> = [
  { value: 'incorrect', label: 'Sai noi dung' },
  { value: 'outdated_law', label: 'Van ban/cu hieu luc' },
  { value: 'wrong_citation', label: 'Sai trich dan' },
  { value: 'unclear', label: 'Kho hieu' },
  { value: 'irrelevant', label: 'Khong dung cau hoi' },
]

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
  const clarification =
    assistant && message.stage === 'needs_clarification' && !message.clarificationHandled ? message.clarification : null
  const selectedCategories = message.feedbackCategories ?? []

  return (
    <article className="message" data-role={message.role}>
      <div className="message-body">
        {assistant && message.stage && message.stage !== 'completed' ? <ProgressStrip stage={message.stage} /> : null}
        {message.content ? <p>{message.content}</p> : assistant ? <SkeletonAnswer /> : null}
        {clarification ? (
          <ClarificationPrompt prompt={clarification} onSubmit={onClarification} disabled={clarificationDisabled} />
        ) : null}
        {finalAnswer && message.citations && message.citations.length > 0 ? (
          <div className="citation-row">
            {message.citations.map((citation, index) => (
              <button type="button" key={citation.id} onClick={() => onCitation(citation)}>
                [{index + 1}] {citation.provision ?? citation.id}
              </button>
            ))}
          </div>
        ) : null}
        {finalAnswer && message.traceId ? <small className="trace">Trace {message.traceId}</small> : null}
        {message.errorClass ? <small className="trace">State {message.errorClass}</small> : null}
      </div>
      <div className="message-actions" aria-label="Hanh dong tin nhan">
        <IconButton label="Sao chep" onClick={onCopy}>
          <Copy size={15} />
        </IconButton>
        {finalAnswer ? (
          <>
            <IconButton label="Thu lai" onClick={onRetry}>
              <RotateCcw size={15} />
            </IconButton>
            <IconButton
              label={message.feedbackState === 'liked' ? 'Da ghi nhan huu ich' : 'Danh dau huu ich'}
              onClick={() => onFeedback('like')}
              disabled={message.stage !== 'completed' || !message.backendMessageId}
            >
              <ThumbsUp size={15} />
            </IconButton>
            <IconButton
              label={message.feedbackState === 'disliked' ? 'Da gui bao cao' : 'Bao cao cau tra loi'}
              onClick={() => onFeedback('dislike')}
              disabled={message.stage !== 'completed' || !message.backendMessageId}
            >
              <ThumbsDown size={15} />
            </IconButton>
          </>
        ) : null}
      </div>
      {message.feedbackState === 'sending' ? <small className="feedback-note">Dang gui phan hoi...</small> : null}
      {message.feedbackState === 'detail_sending' ? <small className="feedback-note">Dang gui ly do...</small> : null}
      {message.feedbackState === 'failed' ? <small className="feedback-note">Chua gui duoc phan hoi.</small> : null}
      {finalAnswer && message.feedbackDetailOpen ? (
        <form
          className="feedback-detail"
          onSubmit={(event) => {
            event.preventDefault()
            onSubmitFeedbackDetail()
          }}
        >
          <p>Neu muon, gui them ly do de doi san pham kiem tra nhanh hon.</p>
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
          <textarea
            value={message.feedbackComment ?? ''}
            maxLength={500}
            placeholder="Ghi chu tuy chon, khong nhap thong tin ca nhan."
            onChange={(event) => onFeedbackDetail({ feedbackComment: event.currentTarget.value })}
          />
          <div className="feedback-detail-actions">
            <button type="button" className="inline-action" onClick={() => onFeedbackDetail({ feedbackDetailOpen: false })}>
              Dong
            </button>
            <button type="submit" className="inline-action">
              Gui ly do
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
    <section className="clarification-box" aria-live="polite" aria-label="Can lam ro cau hoi">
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
        <label htmlFor={`clarification-${prompt.clarification_id}`}>Tra loi bang noi dung khac</label>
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
          placeholder="Nhap thong tin bo sung neu cac lua chon chua phu hop"
          disabled={disabled}
        />
        <div className="clarification-actions">
          {unknownChoice ? (
            <button type="button" className="inline-action" disabled={disabled} onClick={() => onSubmit(unknownChoice.label, 'answer')}>
              Toi khong biet
            </button>
          ) : null}
          <button type="button" className="inline-action" disabled={disabled} onClick={() => onSubmit('Huy lam ro', 'cancel')}>
            Huy
          </button>
          <button type="button" className="inline-action" disabled={disabled || !value.trim()} onClick={() => onSubmit(value.trim(), 'new_question')}>
            Hoi cau moi
          </button>
          <button type="submit" className="inline-action" disabled={disabled || !value.trim()}>
            Gui lam ro
          </button>
        </div>
      </form>
    </section>
  )
}

function ProgressStrip({ stage }: { stage: RequestStage }) {
  const order: RequestStage[] = ['accepted', 'queued', 'retrieving', 'verifying_sources', 'generating', 'verifying_answer']
  const index = Math.max(0, order.indexOf(stage))

  return (
    <div className="progress-strip" aria-live="polite">
      <span>{STAGE_LABELS[stage]}</span>
      <div>
        {order.map((item, itemIndex) => (
          <i key={item} data-active={itemIndex <= index} />
        ))}
      </div>
    </div>
  )
}

function SkeletonAnswer() {
  return (
    <div className="skeleton-answer" aria-label="Dang cho cau tra loi da xac minh">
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
