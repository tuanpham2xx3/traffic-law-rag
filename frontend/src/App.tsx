import { useEffect, useMemo, useRef, useState } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import * as Tooltip from '@radix-ui/react-tooltip'
import {
  Check,
  Copy,
  Edit3,
  FileText,
  Menu,
  MessageSquarePlus,
  PanelRightOpen,
  RotateCcw,
  Search,
  Send,
  ShieldCheck,
  Square,
  ThumbsDown,
  ThumbsUp,
  Trash2,
} from 'lucide-react'
import { apiModeLabel, ask, createSession, normalizeCitations, submitFeedback, subscribeToRequest, userFacingError } from './lib/api'
import { buildBoundedContext } from './lib/context'
import { deleteConversation, loadConversations, saveConversation } from './lib/history'
import { makeId, titleFromQuestion } from './lib/ids'
import { AssistantThreadRoot, assistantUiFoundation } from './lib/assistantUi'
import type { AnswerPayload, ChatMessage, Citation, Conversation, FeedbackRating, RequestStage, SessionState } from './types'

const STAGE_LABELS: Record<RequestStage, string> = {
  idle: 'San sang',
  accepted: 'Da nhan yeu cau',
  queued: 'Dang xep hang',
  retrieving: 'Dang truy xuat nguon',
  verifying_sources: 'Dang kiem tra nguon',
  generating: 'Dang tao cau tra loi',
  verifying_answer: 'Dang kiem tra cau tra loi',
  completed: 'Da xac minh',
  refused: 'Tu choi an toan',
  failed: 'Loi co kiem soat',
}

const TURNSTILE_SITE_KEY = import.meta.env.VITE_TURNSTILE_SITE_KEY ?? ''

type TurnstileApi = {
  render: (
    element: HTMLElement,
    options: { sitekey: string; action: string; callback: (token: string) => void },
  ) => string
}

function createConversation(): Conversation {
  const now = Date.now()
  return {
    id: makeId('thread'),
    title: 'Cuoc tro chuyen moi',
    createdAt: now,
    updatedAt: now,
    messages: [],
  }
}

function App() {
  const [session, setSession] = useState<SessionState>({ status: 'checking' })
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<string>('')
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState('')
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sourceOpen, setSourceOpen] = useState(true)
  const [isSending, setIsSending] = useState(false)
  const [composer, setComposer] = useState('')
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<Record<string, FeedbackRating>>({})
  const activeRequestCleanup = useRef<(() => void) | null>(null)
  const timelineRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    void createSession().then(setSession)
    void loadConversations().then((stored) => {
      if (stored.length > 0) {
        setConversations(stored)
        setActiveId(stored[0].id)
        return
      }
      const first = createConversation()
      setConversations([first])
      setActiveId(first.id)
      void saveConversation(first)
    })
  }, [])

  const active = conversations.find((item) => item.id === activeId) ?? conversations[0]
  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase()
    if (!needle) return conversations
    return conversations.filter((item) => item.title.toLowerCase().includes(needle))
  }, [conversations, search])

  const latestAssistant = [...(active?.messages ?? [])].reverse().find((message) => message.role === 'assistant')
  const activeCitations = latestAssistant?.citations ?? []

  useEffect(() => {
    timelineRef.current?.scrollTo({ top: timelineRef.current.scrollHeight, behavior: 'smooth' })
  }, [active?.messages.length, latestAssistant?.content, latestAssistant?.stage])

  function persist(next: Conversation[], changedId = activeId) {
    setConversations(next)
    const changed = next.find((item) => item.id === changedId)
    if (changed) void saveConversation(changed)
  }

  function updateConversation(id: string, updater: (conversation: Conversation) => Conversation) {
    setConversations((current) => {
      let changed: Conversation | undefined
      const next = current.map((item) => {
        if (item.id !== id) return item
        changed = updater(item)
        return changed
      })
      if (changed) void saveConversation(changed)
      return next
    })
  }

  function newChat() {
    const next = createConversation()
    setConversations((items) => [next, ...items])
    setActiveId(next.id)
    setSelectedCitation(null)
    setSidebarOpen(false)
    void saveConversation(next)
  }

  async function removeChat(id: string) {
    await deleteConversation(id)
    const remaining = conversations.filter((item) => item.id !== id)
    if (remaining.length === 0) {
      const next = createConversation()
      setConversations([next])
      setActiveId(next.id)
      await saveConversation(next)
      return
    }
    setConversations(remaining)
    if (activeId === id) setActiveId(remaining[0].id)
  }

  function renameChat(id: string, title: string) {
    const clean = title.replace(/\s+/g, ' ').trim()
    if (!clean) return
    updateConversation(id, (conversation) => ({
      ...conversation,
      title: clean.length > 64 ? `${clean.slice(0, 61).trim()}...` : clean,
      updatedAt: Date.now(),
    }))
    setRenamingId(null)
  }

  async function sendMessage(text = composer) {
    const message = text.trim()
    if (!message || !active || session.status !== 'ready' || isSending) return

    setIsSending(true)
    setComposer('')
    setSelectedCitation(null)

    const userMessage: ChatMessage = {
      id: makeId('msg'),
      role: 'user',
      content: message,
      createdAt: Date.now(),
    }
    const assistantMessage: ChatMessage = {
      id: makeId('msg'),
      role: 'assistant',
      content: '',
      createdAt: Date.now(),
      stage: 'accepted',
    }
    const nextTitle = active.messages.length === 0 ? titleFromQuestion(message) : active.title
    const baseMessages = [...active.messages, userMessage]
    const optimistic: Conversation = {
      ...active,
      title: nextTitle,
      updatedAt: Date.now(),
      messages: [...baseMessages, assistantMessage],
    }
    persist(conversations.map((item) => (item.id === active.id ? optimistic : item)))

    try {
      const accepted = await ask(session, {
        conversationId: active.id,
        idempotencyKey: userMessage.id,
        message,
        context: buildBoundedContext(active.messages),
      })
      activeRequestCleanup.current?.()
      activeRequestCleanup.current = subscribeToRequest(accepted.eventUrl, {
        onStage: (stage) => updateAssistant(active.id, assistantMessage.id, { stage }),
        onCompleted: (payload) => completeAssistant(active.id, assistantMessage.id, payload),
        onError: (error) => failAssistant(active.id, assistantMessage.id, error),
      })
    } catch (error) {
      failAssistant(active.id, assistantMessage.id, userFacingError(error))
    }
  }

  function updateAssistant(conversationId: string, id: string, patch: Partial<ChatMessage>) {
    updateConversation(conversationId, (conversation) => ({
      ...conversation,
      updatedAt: Date.now(),
      messages: conversation.messages.map((message) => (message.id === id ? { ...message, ...patch } : message)),
    }))
  }

  function completeAssistant(conversationId: string, id: string, payload: AnswerPayload) {
    const citations = normalizeCitations(payload)
    const failed = payload.ok === false || payload.status === 'failed'
    updateAssistant(conversationId, id, {
      content: payload.answer || (failed ? 'He thong khong the tra loi an toan cho yeu cau nay.' : ''),
      citations,
      traceId: payload.safe_trace_id,
      errorClass: payload.error?.class,
      stage: failed ? 'failed' : payload.status === 'refused' ? 'refused' : 'completed',
    })
    setSelectedCitation(citations[0] ?? null)
    setIsSending(false)
  }

  function failAssistant(conversationId: string, id: string, error: string) {
    updateAssistant(conversationId, id, {
      content: error,
      stage: 'failed',
      errorClass: error,
    })
    setIsSending(false)
  }

  function stopRequest() {
    activeRequestCleanup.current?.()
    activeRequestCleanup.current = null
    setIsSending(false)
    const pending = [...(active?.messages ?? [])].reverse().find((message) => message.role === 'assistant' && message.stage !== 'completed')
    if (pending && active) updateAssistant(active.id, pending.id, { stage: 'failed', errorClass: 'local subscription cancelled' })
  }

  async function recordFeedback(message: ChatMessage, rating: FeedbackRating) {
    setFeedback((current) => ({ ...current, [message.id]: rating }))
    try {
      await submitFeedback({
        requestId: message.traceId,
        rating,
        categories: rating === 'reported' ? ['user_reported_answer'] : ['accepted_answer'],
      })
    } catch (error) {
      if (active) updateAssistant(active.id, message.id, { errorClass: userFacingError(error) })
    }
  }

  const ready = session.status === 'ready'
  const canSend = ready && composer.trim().length > 0 && !isSending

  return (
    <Tooltip.Provider delayDuration={160}>
      <div className="app-shell">
        <aside className="sidebar desktop-sidebar" aria-label="Danh sach hoi thoai">
          <SidebarContent
            conversations={filtered}
            activeId={activeId}
            search={search}
            setSearch={setSearch}
            renamingId={renamingId}
            setRenamingId={setRenamingId}
            onNew={newChat}
            onSelect={(id) => setActiveId(id)}
            onDelete={removeChat}
            onRename={renameChat}
          />
        </aside>

        <Dialog.Root open={sidebarOpen} onOpenChange={setSidebarOpen}>
          <Dialog.Portal>
            <Dialog.Overlay className="drawer-overlay" />
            <Dialog.Content className="mobile-drawer" aria-label="Danh sach hoi thoai">
              <SidebarContent
                conversations={filtered}
                activeId={activeId}
                search={search}
                setSearch={setSearch}
                renamingId={renamingId}
                setRenamingId={setRenamingId}
                onNew={newChat}
                onSelect={(id) => {
                  setActiveId(id)
                  setSidebarOpen(false)
                }}
                onDelete={removeChat}
                onRename={renameChat}
              />
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>

        <main className="workspace">
          <header className="topbar">
            <div className="topbar-left">
              <IconButton label="Mo danh sach" onClick={() => setSidebarOpen(true)} className="mobile-only">
                <Menu size={18} />
              </IconButton>
              <div>
                <p className="eyebrow">Traffic RAG</p>
                <h1>Hoi dap phap luat giao thong</h1>
              </div>
            </div>
            <div className="topbar-actions">
              <span className="mode-chip">{apiModeLabel()}</span>
              <IconButton label="Mo nguon" onClick={() => setSourceOpen((value) => !value)}>
                <PanelRightOpen size={18} />
              </IconButton>
            </div>
          </header>

          <section className="session-band" aria-live="polite">
            <SessionStatus session={session} onRetry={() => void createSession().then(setSession)} />
            <TurnstileChallenge
              session={session}
              onToken={(token) => {
                setSession({ status: 'checking' })
                void createSession(token).then(setSession)
              }}
            />
          </section>

          <div className="chat-grid" data-source-open={sourceOpen}>
            <AssistantThreadRoot className="thread-panel">
              <div ref={timelineRef} className="timeline" aria-label="Noi dung hoi thoai">
                {(active?.messages.length ?? 0) === 0 ? (
                  <EmptyState onPick={sendMessage} />
                ) : (
                  active?.messages.map((message) => (
                    <MessageBubble
                      key={message.id}
                      message={message}
                      onCitation={setSelectedCitation}
                      onCopy={() => void navigator.clipboard?.writeText(message.content)}
                      onRetry={() => message.role === 'assistant' && query && void sendMessage(query)}
                      onFeedback={(rating) => void recordFeedback(message, rating)}
                      feedback={feedback[message.id]}
                    />
                  ))
                )}
              </div>

              <form
                className="composer"
                onSubmit={(event) => {
                  event.preventDefault()
                  setQuery(composer)
                  void sendMessage()
                }}
              >
                <label htmlFor="composer" className="sr-only">
                  Nhap cau hoi
                </label>
                <textarea
                  id="composer"
                  value={composer}
                  onChange={(event) => setComposer(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' && !event.shiftKey) {
                      event.preventDefault()
                      setQuery(composer)
                      void sendMessage()
                    }
                  }}
                  placeholder="Dat cau hoi ve luat giao thong, muc phat, hieu luc van ban..."
                  rows={1}
                  disabled={!ready}
                />
                {isSending ? (
                  <button type="button" className="send-button secondary" onClick={stopRequest}>
                    <Square size={16} />
                    Dung
                  </button>
                ) : (
                  <button type="submit" className="send-button" disabled={!canSend}>
                    <Send size={16} />
                    Gui
                  </button>
                )}
              </form>
              <p className="disclaimer">
                Thong tin chi de tham khao. Luon doi chieu van ban chinh thuc va ngay hieu luc truoc khi ap dung.
              </p>
            </AssistantThreadRoot>

            <aside className="source-panel" aria-label="Nguon va trich dan">
              <SourcePanel citations={activeCitations} selected={selectedCitation} onSelect={setSelectedCitation} />
            </aside>
          </div>
        </main>
      </div>
    </Tooltip.Provider>
  )
}

function TurnstileChallenge({ session, onToken }: { session: SessionState; onToken: (token: string) => void }) {
  const ref = useRef<HTMLDivElement | null>(null)
  const rendered = useRef(false)

  useEffect(() => {
    if (session.status !== 'missing' || !TURNSTILE_SITE_KEY || rendered.current || !ref.current) return
    const ensureScript = () =>
      new Promise<void>((resolve, reject) => {
        const existing = document.querySelector<HTMLScriptElement>('script[data-turnstile="true"]')
        if (existing) {
          existing.addEventListener('load', () => resolve(), { once: true })
          if (turnstileApi()) resolve()
          return
        }
        const script = document.createElement('script')
        script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js'
        script.async = true
        script.defer = true
        script.dataset.turnstile = 'true'
        script.onload = () => resolve()
        script.onerror = () => reject(new Error('Turnstile script failed'))
        document.head.appendChild(script)
      })

    void ensureScript().then(() => {
      const api = turnstileApi()
      if (!api || !ref.current || rendered.current) return
      api.render(ref.current, {
        sitekey: TURNSTILE_SITE_KEY,
        action: 'chat_session',
        callback: onToken,
      })
      rendered.current = true
    })
  }, [session, onToken])

  if (session.status !== 'missing' || !TURNSTILE_SITE_KEY) return null
  return <div ref={ref} className="turnstile-slot" aria-label="Turnstile verification" />
}

function turnstileApi(): TurnstileApi | undefined {
  return (window as unknown as { turnstile?: TurnstileApi }).turnstile
}

function SidebarContent({
  conversations,
  activeId,
  search,
  setSearch,
  renamingId,
  setRenamingId,
  onNew,
  onSelect,
  onDelete,
  onRename,
}: {
  conversations: Conversation[]
  activeId: string
  search: string
  setSearch: (value: string) => void
  renamingId: string | null
  setRenamingId: (id: string | null) => void
  onNew: () => void
  onSelect: (id: string) => void
  onDelete: (id: string) => void
  onRename: (id: string, title: string) => void
}) {
  return (
    <div className="sidebar-inner">
      <div className="brand-block">
        <div className="brand-mark">GT</div>
        <div>
          <strong>Giao thong RAG</strong>
          <span>Light theme P10.14</span>
        </div>
      </div>
      <button type="button" className="new-chat" onClick={onNew}>
        <MessageSquarePlus size={17} />
        Cuoc tro chuyen moi
      </button>
      <label className="search-box">
        <Search size={16} />
        <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Tim lich su cuc bo" />
      </label>
      <div className="thread-list">
        {conversations.map((conversation) => (
          <div
            key={conversation.id}
            className="thread-row"
            data-active={conversation.id === activeId}
          >
            {renamingId === conversation.id ? (
              <input
                className="rename-input"
                defaultValue={conversation.title}
                autoFocus
                onBlur={(event) => onRename(conversation.id, event.currentTarget.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') onRename(conversation.id, event.currentTarget.value)
                  if (event.key === 'Escape') setRenamingId(null)
                }}
              />
            ) : (
              <button type="button" className="thread-select" onClick={() => onSelect(conversation.id)}>
                <strong>{conversation.title}</strong>
                <small>{conversation.messages.length} tin nhan</small>
              </button>
            )}
            <button type="button" className="delete-thread" onClick={() => setRenamingId(conversation.id)} aria-label="Doi ten hoi thoai">
              <Edit3 size={15} />
            </button>
            <button type="button" className="delete-thread" onClick={() => void onDelete(conversation.id)} aria-label="Xoa hoi thoai">
              <Trash2 size={15} />
            </button>
          </div>
        ))}
      </div>
      <div className="foundation-note">
        <ShieldCheck size={16} />
        <span>{assistantUiFoundation.package} installed, Cloud off</span>
      </div>
    </div>
  )
}

function SessionStatus({ session, onRetry }: { session: SessionState; onRetry: () => void }) {
  if (session.status === 'checking') return <span>Dang khoi tao phien an danh...</span>
  if (session.status === 'ready') {
    return (
      <>
        <Check size={16} />
        <span>{session.mock ? 'Phien mock local da san sang' : 'Phien bao mat da san sang'}</span>
        <small>CSRF active, history luu trong trinh duyet</small>
      </>
    )
  }
  if (session.status === 'error') {
    return (
      <>
        <span>{session.message}</span>
        <button type="button" onClick={onRetry}>
          Thu lai
        </button>
      </>
    )
  }
  return (
    <>
      <span>{session.message}</span>
      <button type="button" onClick={onRetry}>
        Kiem tra lai
      </button>
    </>
  )
}

function EmptyState({ onPick }: { onPick: (text: string) => Promise<void> }) {
  const samples = [
    'Xe may khong doi mu bao hiem bi xu phat the nao?',
    'Quy dinh ve diem giay phep lai xe co hieu luc tu ngay nao?',
    'Nguon nao dang duoc dung de tra loi cau hoi nay?',
  ]
  return (
    <div className="empty-state">
      <p className="eyebrow">Verified-answer reveal</p>
      <h2>Hoi mot cau, xem nguon truoc khi tin.</h2>
      <p>
        Frontend chi hien thi cau tra loi sau khi request di qua cac trang thai truy xuat, kiem tra nguon va kiem tra
        trich dan.
      </p>
      <div className="sample-grid">
        {samples.map((sample) => (
          <button type="button" key={sample} onClick={() => void onPick(sample)}>
            {sample}
          </button>
        ))}
      </div>
    </div>
  )
}

function MessageBubble({
  message,
  onCitation,
  onCopy,
  onRetry,
  onFeedback,
  feedback,
}: {
  message: ChatMessage
  onCitation: (citation: Citation) => void
  onCopy: () => void
  onRetry: () => void
  onFeedback: (rating: FeedbackRating) => void
  feedback?: FeedbackRating
}) {
  const assistant = message.role === 'assistant'
  return (
    <article className="message" data-role={message.role}>
      <div className="message-body">
        {assistant && message.stage && message.stage !== 'completed' ? (
          <ProgressStrip stage={message.stage} />
        ) : null}
        {message.content ? <p>{message.content}</p> : assistant ? <SkeletonAnswer /> : null}
        {message.citations && message.citations.length > 0 ? (
          <div className="citation-row">
            {message.citations.map((citation, index) => (
              <button type="button" key={citation.id} onClick={() => onCitation(citation)}>
                [{index + 1}] {citation.provision ?? citation.id}
              </button>
            ))}
          </div>
        ) : null}
        {message.traceId ? <small className="trace">Trace {message.traceId}</small> : null}
        {message.errorClass ? <small className="trace">State {message.errorClass}</small> : null}
      </div>
      <div className="message-actions" aria-label="Hanh dong tin nhan">
        <IconButton label="Sao chep" onClick={onCopy}>
          <Copy size={15} />
        </IconButton>
        {assistant ? (
          <>
            <IconButton label="Thu lai" onClick={onRetry}>
              <RotateCcw size={15} />
            </IconButton>
            <IconButton label={feedback === 'accepted' ? 'Da chap nhan' : 'Chap nhan cau tra loi'} onClick={() => onFeedback('accepted')}>
              <ThumbsUp size={15} />
            </IconButton>
            <IconButton label={feedback === 'reported' ? 'Da bao cao' : 'Bao cao cau tra loi'} onClick={() => onFeedback('reported')}>
              <ThumbsDown size={15} />
            </IconButton>
          </>
        ) : null}
      </div>
    </article>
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

function SourcePanel({
  citations,
  selected,
  onSelect,
}: {
  citations: Citation[]
  selected: Citation | null
  onSelect: (citation: Citation) => void
}) {
  const active = selected ?? citations[0]
  return (
    <div className="source-inner">
      <div className="source-header">
        <div>
          <p className="eyebrow">Nguon</p>
          <h2>Trich dan va hieu luc</h2>
        </div>
        <FileText size={19} />
      </div>
      {citations.length === 0 ? (
        <div className="source-empty">
          <p>Chua co trich dan. Khi cau tra loi duoc xac minh, nguon se hien tai day.</p>
        </div>
      ) : (
        <>
          <div className="source-list">
            {citations.map((citation, index) => (
              <button
                type="button"
                key={citation.id}
                data-active={active?.id === citation.id}
                onClick={() => onSelect(citation)}
              >
                <span>[{index + 1}]</span>
                <strong>{citation.title ?? citation.id}</strong>
              </button>
            ))}
          </div>
          {active ? (
            <div className="source-detail">
              <span className="state-chip">{active.verifierStatus ?? 'verified'}</span>
              <h3>{active.title ?? active.id}</h3>
              <dl>
                <div>
                  <dt>Dieu khoan</dt>
                  <dd>{active.provision ?? active.id}</dd>
                </div>
                <div>
                  <dt>Ngay hieu luc</dt>
                  <dd>{active.effectiveDate ?? 'Chua co metadata'}</dd>
                </div>
              </dl>
              {active.excerpt ? <p>{active.excerpt}</p> : null}
            </div>
          ) : null}
        </>
      )}
    </div>
  )
}

function IconButton({
  label,
  onClick,
  className = '',
  children,
}: {
  label: string
  onClick?: () => void
  className?: string
  children: React.ReactNode
}) {
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>
        <button type="button" className={`icon-button ${className}`} onClick={onClick} aria-label={label}>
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

export default App
