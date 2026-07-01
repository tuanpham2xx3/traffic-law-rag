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
  X,
} from 'lucide-react'
import {
  ApiRequestError,
  answerTextFromPayload,
  apiModeLabel,
  ask,
  createSession,
  deleteConversation,
  hasAuthenticatedUser,
  isSessionExpired,
  loadConversationMessages,
  loadConversations,
  mergeCitationDetails,
  normalizeCitations,
  pollRequestStatus,
  renameConversation,
  resolveCitations,
  setSupabaseAccessToken,
  submitFeedback,
  subscribeToRequest,
  userFacingError,
} from './lib/api'
import { authConfigured, currentAuthSession, onAuthSessionChange, signInWithGoogle, signOut } from './lib/auth'
import {
  analyticsAvailable,
  getAnalyticsConsent,
  setAnalyticsConsent,
  trackAnswerCompleted,
  trackAnswerFeedback,
  trackChatStarted,
  trackFeedbackDetailSent,
  trackQuestionSubmitted,
} from './lib/analytics'
import { makeId, titleFromQuestion } from './lib/ids'
import { AssistantThreadRoot } from './lib/assistantUi'
import type {
  AnswerPayload,
  ChatMessage,
  Citation,
  ClarificationAction,
  ClarificationPrompt as ClarificationPromptType,
  Conversation,
  FeedbackCategory,
  FeedbackRating,
  RequestStage,
  SessionState,
} from './types'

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

const TURNSTILE_SITE_KEY = import.meta.env.VITE_TURNSTILE_SITE_KEY ?? ''

const FEEDBACK_CATEGORIES: Array<{ value: FeedbackCategory; label: string }> = [
  { value: 'incorrect', label: 'Sai noi dung' },
  { value: 'outdated_law', label: 'Van ban/cu hieu luc' },
  { value: 'wrong_citation', label: 'Sai trich dan' },
  { value: 'unclear', label: 'Kho hieu' },
  { value: 'irrelevant', label: 'Khong dung cau hoi' },
]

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
  const [authReady, setAuthReady] = useState(false)
  const [authenticated, setAuthenticated] = useState(false)
  const [session, setSession] = useState<SessionState>({ status: 'checking' })
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<string>('')
  const [search, setSearch] = useState('')
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sourceOpen, setSourceOpen] = useState(true)
  const [sourceDrawerOpen, setSourceDrawerOpen] = useState(false)
  const [isSending, setIsSending] = useState(false)
  const [composer, setComposer] = useState('')
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [operationError, setOperationError] = useState('')
  const [analyticsConsent, setAnalyticsConsentState] = useState(() => getAnalyticsConsent())
  const activeRequestCleanup = useRef<(() => void) | null>(null)
  const requestInFlight = useRef(false)
  const timelineRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    void createSession().then(setSession)
    const applyAuth = (authSession: Awaited<ReturnType<typeof currentAuthSession>>) => {
      setSupabaseAccessToken(authSession?.access_token ?? null)
      setAuthenticated(Boolean(authSession))
      setAuthReady(true)
    }
    void currentAuthSession().then(applyAuth).catch(() => applyAuth(null))
    return onAuthSessionChange(applyAuth)
  }, [])

  useEffect(() => {
    if (!authReady) return
    if (!authenticated) {
      const first = createConversation()
      setConversations([first])
      setActiveId(first.id)
      return
    }
    void loadConversations().then((stored) => {
      if (stored.length > 0) {
        setConversations(stored)
        setActiveId(stored[0].id)
        return
      }
      const first = createConversation()
      setConversations([first])
      setActiveId(first.id)
    })
  }, [authReady, authenticated])

  useEffect(() => {
    try {
      window.indexedDB?.deleteDatabase('traffic-rag-chat')
    } catch {
      // Legacy history cleanup is best-effort and must never block startup.
    }
  }, [])

  const active = conversations.find((item) => item.id === activeId) ?? conversations[0]
  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase()
    if (!needle) return conversations
    return conversations.filter((item) => item.title.toLowerCase().includes(needle))
  }, [conversations, search])

  const latestAssistant = [...(active?.messages ?? [])].reverse().find((message) => message.role === 'assistant')
  const activeCitations = latestAssistant?.stage === 'completed' ? latestAssistant.citations ?? [] : []

  useEffect(() => {
    timelineRef.current?.scrollTo({ top: timelineRef.current.scrollHeight, behavior: 'smooth' })
  }, [active?.messages.length, latestAssistant?.content, latestAssistant?.stage])

  function persist(next: Conversation[]) {
    setConversations(next)
  }

  function updateConversation(id: string, updater: (conversation: Conversation) => Conversation) {
    setConversations((current) => {
      let changed: Conversation | undefined
      const next = current.map((item) => {
        if (item.id !== id) return item
        changed = updater(item)
        return changed
      })
      return next
    })
  }

  function newChat() {
    const next = createConversation()
    setConversations((items) => [next, ...items])
    setActiveId(next.id)
    setSelectedCitation(null)
    setSidebarOpen(false)
    trackChatStarted()
  }

  async function removeChat(id: string) {
    setOperationError('')
    try {
      if (hasAuthenticatedUser() && !id.startsWith('thread-') && session.status === 'ready') {
        await deleteConversation(id, session.csrfToken)
      }
    } catch (error) {
      setOperationError(`Chua xoa duoc hoi thoai: ${userFacingError(error)}`)
      return
    }
    const remaining = conversations.filter((item) => item.id !== id)
    if (remaining.length === 0) {
      const next = createConversation()
      setConversations([next])
      setActiveId(next.id)
      return
    }
    setConversations(remaining)
    if (activeId === id) setActiveId(remaining[0].id)
  }

  async function renameChat(id: string, title: string) {
    const clean = title.replace(/\s+/g, ' ').trim()
    if (!clean) return
    setOperationError('')
    try {
      if (hasAuthenticatedUser() && !id.startsWith('thread-') && session.status === 'ready') {
        await renameConversation(id, clean, session.csrfToken)
      }
      updateConversation(id, (conversation) => ({
        ...conversation,
        title: clean.length > 64 ? `${clean.slice(0, 61).trim()}...` : clean,
        updatedAt: Date.now(),
      }))
      setRenamingId(null)
    } catch (error) {
      setOperationError(`Chua doi ten duoc hoi thoai: ${userFacingError(error)}`)
    }
  }

  async function selectConversation(id: string) {
    setActiveId(id)
    const selected = conversations.find((item) => item.id === id)
    if (!hasAuthenticatedUser() || !selected || selected.messages.length > 0 || id.startsWith('thread-')) return
    try {
      const messages = await loadConversationMessages(id)
      updateConversation(id, (conversation) => ({ ...conversation, messages }))
    } catch (error) {
      setOperationError(`Chua tai duoc lich su hoi thoai: ${userFacingError(error)}`)
    }
  }

  function refreshSession() {
    setSession({ status: 'checking' })
    void createSession().then(setSession)
  }

  function selectCitation(citation: Citation) {
    setSelectedCitation(citation)
    setSourceOpen(true)
    if (window.matchMedia('(max-width: 1050px)').matches) setSourceDrawerOpen(true)
  }

  async function sendMessage(
    text = composer,
    clarification?: { id: string; action: ClarificationAction; sourceMessageId?: string },
  ) {
    const message = text.trim()
    if (!message || !active || session.status !== 'ready' || requestInFlight.current) return
    if (isSessionExpired(session)) {
      setComposer(message)
      setSession({
        status: 'missing',
        message: 'Phien da het han. Xac minh lai phien bao mat roi gui lai cau hoi.',
      })
      return
    }

    requestInFlight.current = true
    setIsSending(true)
    setComposer('')
    setSelectedCitation(null)
    if (clarification?.sourceMessageId) {
      updateAssistant(active.id, clarification.sourceMessageId, { feedbackDetailOpen: false })
    }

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
        conversationId: active.id.startsWith('thread-') ? undefined : active.id,
        idempotencyKey: userMessage.id,
        message,
        clarificationId: clarification?.id,
        clarificationAction: clarification?.action,
      })
      trackQuestionSubmitted()
      const resolvedConversationId = accepted.conversationId
      if (resolvedConversationId !== active.id) {
        setConversations((current) =>
          current.map((item) => (item.id === active.id ? { ...item, id: resolvedConversationId } : item)),
        )
        setActiveId(resolvedConversationId)
      }
      updateAssistant(resolvedConversationId, assistantMessage.id, { requestId: accepted.requestId })
      activeRequestCleanup.current?.()
      let cancelled = false
      const cleanup = subscribeToRequest(accepted.eventUrl, {
        onStage: (stage) => updateAssistant(resolvedConversationId, assistantMessage.id, { stage }),
        onCompleted: (payload) => completeAssistant(resolvedConversationId, assistantMessage.id, payload),
        onError: (error) => {
          updateAssistant(active.id, assistantMessage.id, { errorClass: `${error} Dang thu polling fallback.` })
          void pollRequestStatus(accepted.requestId, {
            onStage: (stage) => updateAssistant(resolvedConversationId, assistantMessage.id, { stage }),
            shouldStop: () => cancelled,
          })
            .then((payload) => completeAssistant(resolvedConversationId, assistantMessage.id, payload))
            .catch((pollError) => failAssistant(resolvedConversationId, assistantMessage.id, `${error} ${userFacingError(pollError)}`))
        },
      })
      activeRequestCleanup.current = () => {
        cancelled = true
        cleanup()
      }
    } catch (error) {
      if (error instanceof ApiRequestError && (error.status === 400 || error.status === 422 || error.status === 401)) {
        setComposer(message)
      }
      if (error instanceof ApiRequestError && error.status === 401) {
        setSession({
          status: 'missing',
          message: 'Phien da het han hoac chua duoc xac thuc. Xac minh lai de gui tiep.',
        })
      }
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
    if (payload.status === 'needs_clarification' && !payload.clarification) {
      failAssistant(conversationId, id, 'Backend yeu cau lam ro nhung thieu noi dung cau hoi. Vui long thu lai.')
      return
    }
    if (payload.status === 'needs_clarification' && payload.clarification) {
      updateAssistant(conversationId, id, {
        content: payload.clarification.question,
        requestId: payload.request_id,
        clarification: payload.clarification,
        citations: [],
        backendMessageId: undefined,
        traceId: undefined,
        errorClass: undefined,
        stage: 'needs_clarification',
      })
      setSelectedCitation(null)
      requestInFlight.current = false
      setIsSending(false)
      return
    }
    const citations = normalizeCitations(payload)
    const failed = payload.ok === false || payload.status === 'failed'
    const refused = payload.status === 'refused'
    updateAssistant(conversationId, id, {
      content: answerTextFromPayload(payload),
      citations,
      requestId: payload.request_id,
      backendMessageId: payload.assistant_message_id ?? payload.message_id,
      traceId: payload.safe_trace_id ?? payload.request_id,
      errorClass: payload.error?.class,
      stage: failed ? 'failed' : refused ? 'refused' : 'completed',
    })
    trackAnswerCompleted({
      status: failed ? 'failed' : refused ? 'refused' : 'completed',
      modelId: typeof payload.meta?.gemini === 'object' && payload.meta.gemini ? String((payload.meta.gemini as Record<string, unknown>).model_id ?? '') : undefined,
      cacheHit: Boolean(payload.meta?.cache_hit),
    })
    setSelectedCitation(payload.status === 'completed' ? citations[0] ?? null : null)
    if (!failed && !refused && citations.length > 0) {
      void resolveCitations(citations.map((citation) => citation.id))
        .then((details) => {
          const enriched = mergeCitationDetails(citations, details)
          updateAssistant(conversationId, id, { citations: enriched })
          setSelectedCitation((current) => {
            if (!current) return enriched[0] ?? null
            return enriched.find((citation) => citation.id === current.id) ?? current
          })
        })
        .catch(() => {
          const unavailable = citations.map((citation) => ({ ...citation, sourceUnavailable: true }))
          updateAssistant(conversationId, id, { citations: unavailable })
          setSelectedCitation((current) => {
            if (!current) return unavailable[0] ?? null
            return unavailable.find((citation) => citation.id === current.id) ?? current
          })
        })
    }
    requestInFlight.current = false
    setIsSending(false)
  }

  function failAssistant(conversationId: string, id: string, error: string) {
    updateAssistant(conversationId, id, {
      content: error,
      stage: 'failed',
      errorClass: error,
      citations: [],
    })
    requestInFlight.current = false
    setIsSending(false)
  }

  function stopRequest() {
    activeRequestCleanup.current?.()
    activeRequestCleanup.current = null
    requestInFlight.current = false
    setIsSending(false)
    const pending = [...(active?.messages ?? [])].reverse().find((message) => message.role === 'assistant' && message.stage !== 'completed')
    if (pending && active) updateAssistant(active.id, pending.id, { stage: 'failed', errorClass: 'local subscription cancelled' })
  }

  async function recordFeedback(message: ChatMessage, rating: FeedbackRating) {
    if (!active) return
    if (message.stage !== 'completed' || !message.backendMessageId) {
      updateAssistant(active.id, message.id, { feedbackState: 'failed', errorClass: 'feedback unavailable' })
      return
    }
    updateAssistant(active.id, message.id, { feedbackState: 'sending' })
    try {
      await submitFeedback({
        messageId: message.backendMessageId,
        csrfToken: session.status === 'ready' ? session.csrfToken : undefined,
        rating,
        categories: rating === 'like' ? ['helpful'] : undefined,
      })
      updateAssistant(active.id, message.id, {
        feedbackState: rating === 'like' ? 'liked' : 'disliked',
        feedbackDetailOpen: rating === 'dislike',
      })
      trackAnswerFeedback({
        rating,
        hasReason: false,
        responseStatus: message.stage,
      })
    } catch (error) {
      updateAssistant(active.id, message.id, { feedbackState: 'failed', errorClass: userFacingError(error) })
    }
  }

  async function submitFeedbackDetail(message: ChatMessage) {
    if (!active || !message.backendMessageId) return
    const categories = message.feedbackCategories ?? []
    const comment = message.feedbackComment?.trim()
    updateAssistant(active.id, message.id, { feedbackState: 'detail_sending' })
    try {
      await submitFeedback({
        messageId: message.backendMessageId,
        csrfToken: session.status === 'ready' ? session.csrfToken : undefined,
        rating: 'dislike',
        categories,
        comment: comment || undefined,
      })
      updateAssistant(active.id, message.id, {
        feedbackState: 'disliked',
        feedbackDetailOpen: false,
        feedbackComment: '',
      })
      trackFeedbackDetailSent({ rating: 'dislike', categoryCount: categories.length })
    } catch (error) {
      updateAssistant(active.id, message.id, { feedbackState: 'failed', errorClass: userFacingError(error) })
    }
  }

  function updateFeedbackDetail(messageId: string, patch: Pick<Partial<ChatMessage>, 'feedbackCategories' | 'feedbackComment' | 'feedbackDetailOpen'>) {
    if (!active) return
    updateAssistant(active.id, messageId, patch)
  }

  function retryAssistant(messageId: string) {
    if (!active) return
    const index = active.messages.findIndex((message) => message.id === messageId)
    const previousUser = active.messages
      .slice(0, index)
      .reverse()
      .find((message) => message.role === 'user')
    if (previousUser) void sendMessage(previousUser.content)
  }

  function answerClarification(message: ChatMessage, text: string, action: ClarificationAction) {
    if (!message.clarification) return
    void sendMessage(text, {
      id: message.clarification.clarification_id,
      action,
      sourceMessageId: message.id,
    })
  }

  const ready = session.status === 'ready'
  const canSend = ready && composer.trim().length > 0 && !isSending

  if (!authReady) return <div className="session-band">Dang kiem tra dang nhap...</div>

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
            onSelect={(id) => void selectConversation(id)}
            onDelete={removeChat}
            onRename={renameChat}
            historyMode={historyMode(session, authenticated)}
            authenticated={authenticated}
            authAvailable={authConfigured}
          />
        </aside>

        <Dialog.Root open={sidebarOpen} onOpenChange={setSidebarOpen}>
          <Dialog.Portal>
            <Dialog.Overlay className="drawer-overlay" />
            <Dialog.Content className="mobile-drawer" aria-label="Danh sach hoi thoai">
              <Dialog.Title className="sr-only">Danh sach hoi thoai</Dialog.Title>
              <Dialog.Description className="sr-only">Tim, doi ten, xoa hoac chon hoi thoai hien co.</Dialog.Description>
              <SidebarContent
                conversations={filtered}
                activeId={activeId}
                search={search}
                setSearch={setSearch}
                renamingId={renamingId}
                setRenamingId={setRenamingId}
                onNew={newChat}
                onSelect={(id) => {
                  void selectConversation(id)
                  setSidebarOpen(false)
                }}
                onDelete={removeChat}
                onRename={renameChat}
                historyMode={historyMode(session, authenticated)}
                authenticated={authenticated}
                authAvailable={authConfigured}
              />
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>

        <main className="workspace">
          <AnalyticsConsentBanner
            consent={analyticsConsent}
            onChoose={(choice) => {
              setAnalyticsConsent(choice)
              setAnalyticsConsentState(choice)
              if (choice === 'granted') trackChatStarted()
            }}
          />
          <div className="top-bar">
            <div className="top-identity">
              <div className="brand-mark compact">GT</div>
              <div>
                <strong>Giao thong RAG</strong>
                <span>Hoi dap phap ly co nguon</span>
              </div>
            </div>
            <div className="top-status" aria-label="Trang thai ung dung">
              <span className="mode-chip">{apiModeLabel()}</span>
              <span className="mode-chip">{authStatusLabel(authenticated)}</span>
              <span className="mode-chip">{sessionStatusLabel(session)}</span>
            </div>
            <div className="top-actions">
              {authenticated ? (
                <button type="button" className="sign-out-button" onClick={() => void signOut()}>
                  Dang xuat
                </button>
              ) : null}
              <IconButton label="Mo danh sach" onClick={() => setSidebarOpen(true)} className="mobile-only">
                <Menu size={18} />
              </IconButton>
              <IconButton
                label={sourceOpen ? 'An nguon' : 'Mo nguon'}
                onClick={() => {
                  setSourceOpen((value) => !value)
                  if (window.matchMedia('(max-width: 1050px)').matches) setSourceDrawerOpen(true)
                }}
              >
                <PanelRightOpen size={18} />
              </IconButton>
            </div>
          </div>

          {operationError ? <div className="operation-error" role="alert">{operationError}</div> : null}

          <section className="session-band" data-visible={session.status !== 'ready'} aria-live="polite">
            <SessionStatus session={session} onRetry={refreshSession} />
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
                      onCitation={selectCitation}
                      onCopy={() => void navigator.clipboard?.writeText(message.content)}
                      onRetry={() => message.role === 'assistant' && retryAssistant(message.id)}
                      onFeedback={(rating) => void recordFeedback(message, rating)}
                      onFeedbackDetail={(next) => updateFeedbackDetail(message.id, next)}
                      onSubmitFeedbackDetail={() => void submitFeedbackDetail(message)}
                      onClarification={(text, action) => answerClarification(message, text, action)}
                      clarificationDisabled={isSending}
                    />
                  ))
                )}
              </div>

              <form
                className="composer"
                onSubmit={(event) => {
                  event.preventDefault()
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
                    <span>Dung</span>
                  </button>
                ) : (
                  <button type="submit" className="send-button" disabled={!canSend}>
                    <Send size={16} />
                    <span>Gui</span>
                  </button>
                )}
              </form>
              <p className="disclaimer">
                Thong tin chi de tham khao. Luon doi chieu van ban chinh thuc va ngay hieu luc truoc khi ap dung.
              </p>
            </AssistantThreadRoot>

            <aside className="source-panel" data-open={sourceOpen} aria-label="Nguon va trich dan">
              <SourcePanel citations={activeCitations} selected={selectedCitation} onSelect={setSelectedCitation} />
            </aside>
          </div>

          <Dialog.Root open={sourceDrawerOpen} onOpenChange={setSourceDrawerOpen}>
            <Dialog.Portal>
              <Dialog.Overlay className="drawer-overlay source-drawer-overlay" />
              <Dialog.Content className="source-drawer" aria-label="Nguon va trich dan">
                <Dialog.Title className="sr-only">Nguon va trich dan</Dialog.Title>
                <Dialog.Description className="sr-only">
                  Xem van ban, dieu khoan, ngay hieu luc va trang thai xac minh cua cau tra loi.
                </Dialog.Description>
                <button type="button" className="drawer-close" onClick={() => setSourceDrawerOpen(false)} aria-label="Dong nguon">
                  <X size={18} />
                </button>
                <SourcePanel citations={activeCitations} selected={selectedCitation} onSelect={setSelectedCitation} />
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
        </main>
      </div>
    </Tooltip.Provider>
  )
}

function AnalyticsConsentBanner({
  consent,
  onChoose,
}: {
  consent: 'granted' | 'denied' | null
  onChoose: (choice: 'granted' | 'denied') => void
}) {
  if (!analyticsAvailable() || consent !== null) return null
  return (
    <section className="analytics-consent" aria-label="Lua chon phan tich san pham">
      <span>Cho phep do luong an danh de cai thien san pham? Khong gui noi dung chat, ma yeu cau hay dinh danh.</span>
      <div>
        <button type="button" className="inline-action" onClick={() => onChoose('denied')}>
          Khong
        </button>
        <button type="button" className="inline-action" onClick={() => onChoose('granted')}>
          Dong y
        </button>
      </div>
    </section>
  )
}

function AuthHistoryPrompt() {
  const [status, setStatus] = useState('')

  return (
    <section className="history-auth-prompt" aria-labelledby="history-auth-title">
      <div>
        <p className="eyebrow">Lich su tai khoan</p>
        <h2 id="history-auth-title">Dang nhap de tai lich su server</h2>
        <p>Chat hien tai van tam thoi trong tab nay. Lich su theo tai khoan can Supabase Google OAuth.</p>
      </div>
      <button
        type="button"
        className="send-button auth-google-button"
        onClick={() => {
          setStatus('Dang chuyen den Google...')
          void signInWithGoogle().catch(() => setStatus('Khong the bat dau dang nhap Google.'))
        }}
      >
        Dang nhap bang Google
      </button>
      <p className="auth-note" aria-live="polite">
        {status || 'Chi Supabase access token duoc dung cho backend history.'}
      </p>
    </section>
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

function historyMode(session: SessionState, authenticated: boolean): string {
  if (session.status === 'ready' && session.mock) return 'Mock local, hoi thoai chi giu trong bo nho tab nay'
  if (authenticated) return 'Lich su server-backed theo tai khoan'
  return 'Hoi thoai hien tai giu tam trong phien nay'
}

function authStatusLabel(authenticated: boolean): string {
  if (!authConfigured) return 'Auth chua cau hinh'
  return authenticated ? 'Da dang nhap' : 'Chua dang nhap'
}

function sessionStatusLabel(session: SessionState): string {
  if (session.status === 'checking') return 'Dang tao phien'
  if (session.status === 'ready') return session.mock ? 'Phien mock san sang' : 'Phien bao mat san sang'
  if (session.status === 'missing') return 'Can xac minh phien'
  return 'Phien loi'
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
  historyMode,
  authenticated,
  authAvailable,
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
  historyMode: string
  authenticated: boolean
  authAvailable: boolean
}) {
  return (
    <div className="sidebar-inner">
      <div className="brand-block">
        <div className="brand-mark">GT</div>
        <div>
          <strong>Giao thong RAG</strong>
          <span>{historyMode}</span>
        </div>
      </div>
      <button type="button" className="new-chat" onClick={onNew}>
        <MessageSquarePlus size={17} />
        Cuoc tro chuyen moi
      </button>
      {authAvailable && !authenticated ? <AuthHistoryPrompt /> : null}
      <label className="search-box">
        <Search size={16} />
        <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Tim hoi thoai" />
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
        <span>{historyMode}</span>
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
        <small>{session.mock ? 'Hoi thoai mock chi giu trong bo nho tab nay' : 'CSRF chi giu trong bo nho phien hien tai'}</small>
      </>
    )
  }
  if (session.status === 'error') {
    return (
      <>
        <span>{session.message}</span>
        <button type="button" className="inline-action" onClick={onRetry}>
          Thu lai
        </button>
      </>
    )
  }
  return (
    <>
      <span>{session.message}</span>
      <button type="button" className="inline-action" onClick={onRetry}>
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
      <p className="eyebrow">Tra loi co nguon</p>
      <h2>Hoi mot cau, xem nguon truoc khi tin.</h2>
      <p>
        Cau tra loi chi hien thi sau khi he thong truy xuat va doi chieu nguon phap ly lien quan.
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
  const clarification = assistant && message.stage === 'needs_clarification' ? message.clarification : null
  const selectedCategories = message.feedbackCategories ?? []
  return (
    <article className="message" data-role={message.role}>
      <div className="message-body">
        {assistant && message.stage && message.stage !== 'completed' ? (
          <ProgressStrip stage={message.stage} />
        ) : null}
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
              ref={index === 0 ? (node) => { firstActionRef.current = node } : undefined}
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
          ref={choices.length === 0 ? (node) => { firstActionRef.current = node } : undefined}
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

export function SourcePanel({
  citations,
  selected,
  onSelect,
}: {
  citations: Citation[]
  selected: Citation | null
  onSelect: (citation: Citation) => void
}) {
  const active = selected ?? citations[0]
  const detailRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (active) detailRef.current?.focus()
  }, [active])

  return (
    <div className="source-inner">
      <div className="source-header">
        <div>
          <p className="eyebrow">Nguon chinh thuc</p>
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
            <div ref={detailRef} className="source-detail" tabIndex={-1}>
              <span className="state-chip">{active.verifierStatus ?? 'verified'}</span>
              <h3>{active.title ?? active.id}</h3>
              <dl>
                <div>
                  <dt>So hieu</dt>
                  <dd>{active.officialSymbol ?? active.docId ?? 'Chua co metadata'}</dd>
                </div>
                <div>
                  <dt>Dieu khoan</dt>
                  <dd>{active.provision ?? active.id}</dd>
                </div>
                <div>
                  <dt>Ngay hieu luc</dt>
                  <dd>{active.effectiveDate ?? 'Chua co metadata'}</dd>
                </div>
              </dl>
              {active.headingChain && active.headingChain.length > 0 ? (
                <p className="source-heading-chain">{active.headingChain.join(' / ')}</p>
              ) : null}
              {active.sourceUnavailable ? (
                <p>Chua tai duoc chi tiet nguon. Citation ID van duoc giu de kiem tra lai.</p>
              ) : null}
              {active.fullText ?? active.text ?? active.excerpt ? (
                <pre className="source-full-text">{active.fullText ?? active.text ?? active.excerpt}</pre>
              ) : null}
              {active.contentHash || active.corpusVersion ? (
                <small className="trace">
                  {active.corpusVersion ? `Corpus ${active.corpusVersion}` : ''}
                  {active.contentHash ? ` - ${active.contentHash.slice(0, 18)}...` : ''}
                </small>
              ) : null}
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

export default App
