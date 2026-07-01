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
  return (
    <form
      className="composer"
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit()
      }}
    >
      <label htmlFor="composer" className="sr-only">
        Nhập câu hỏi
      </label>
      <textarea
        id="composer"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault()
            onSubmit()
          }
        }}
        placeholder="Đặt câu hỏi về luật giao thông, mức phạt, hiệu lực văn bản..."
        rows={1}
        disabled={!ready}
      />
      {isSending ? (
        <button type="button" className="send-button secondary" onClick={onStop}>
          <Square size={16} />
          <span>Dừng</span>
        </button>
      ) : (
        <button type="submit" className="send-button" disabled={!canSend}>
          <Send size={16} />
          <span>Gửi</span>
        </button>
      )}
    </form>
  )
}
