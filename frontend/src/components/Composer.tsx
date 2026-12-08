import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { Send, Square } from 'lucide-react'

export function Composer({
  value,
  ready,
  isSending,
  canSend,
  onChange,
  onSubmit,
  onStop,
}: {
  value: string
  ready: boolean
  isSending: boolean
  canSend: boolean
  onChange: (value: string) => void
  onSubmit: () => void
  onStop: () => void
}) {
  const composerRef = useRef<HTMLFormElement>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const [multiline, setMultiline] = useState(false)

  const resizeTextarea = useCallback(() => {
    const textarea = textareaRef.current
    if (!textarea) return

    textarea.style.height = 'auto'
    const contentHeight = textarea.scrollHeight
    const styles = window.getComputedStyle(textarea)
    const singleLineHeight =
      Number.parseFloat(styles.lineHeight) +
      Number.parseFloat(styles.paddingTop) +
      Number.parseFloat(styles.paddingBottom)

    textarea.style.height = `${Math.min(contentHeight, 132)}px`
    textarea.style.overflowY = contentHeight > 132 ? 'auto' : 'hidden'
    setMultiline(contentHeight > singleLineHeight + 1)
  }, [])

  useLayoutEffect(() => {
    resizeTextarea()
  }, [resizeTextarea, value])

  useLayoutEffect(() => {
    const composer = composerRef.current
    if (!composer || typeof ResizeObserver === 'undefined') return

    const observer = new ResizeObserver(resizeTextarea)
    observer.observe(composer)
    return () => observer.disconnect()
  }, [resizeTextarea])

  return (
    <form
      ref={composerRef}
      className="composer"
      data-multiline={multiline}
      onSubmit={(event) => {
        event.preventDefault()
        if (canSend) onSubmit()
      }}
    >
      <label htmlFor="composer" className="sr-only">
        Nhập câu hỏi
      </label>
      <textarea
        ref={textareaRef}
        id="composer"
        data-testid="composer-input"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault()
            if (canSend) onSubmit()
          }
        }}
        placeholder="Đặt câu hỏi về luật giao thông, mức phạt, hiệu lực văn bản..."
        rows={1}
        disabled={!ready}
      />
      {isSending ? (
        <button type="button" className="send-button secondary" data-testid="composer-submit" onClick={onStop}>
          <Square size={16} />
          <span>Dừng</span>
        </button>
      ) : (
        <button type="submit" className="send-button" data-testid="composer-submit" disabled={!canSend}>
          <Send size={16} />
          <span>Gửi</span>
        </button>
      )}
    </form>
  )
}
