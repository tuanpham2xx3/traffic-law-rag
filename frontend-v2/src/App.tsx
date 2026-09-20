import { useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties, PointerEvent as ReactPointerEvent } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import * as Tooltip from '@radix-ui/react-tooltip'
import {
  Edit3,
  PanelLeftClose,
  PanelLeftOpen,
  SquarePen,
  PanelRightOpen,
  Search,
  Trash2,
  X,
} from 'lucide-react'
import {
  ApiRequestError,
  answerTextFromPayload,
  ask,
  createSession,
  deleteConversation,
  isSessionExpired,
  loadConversationMessages,
  loadConversations,
  mergeCitationDetails,
  normalizeCitations,
  pollRequestStatus,
  renameConversation,
  resolveCitations,
  submitFeedback,
  subscribeToRequest,
  userFacingError,
  userFacingErrorState,
} from './lib/api'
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
import { createGuestConversationId, getOrCreateTabId, loadGuestConversations, saveGuestConversations } from './lib/guestStorage'
import { AssistantThreadRoot } from './lib/assistantUi'
import { Composer } from './components/Composer'
import { EmptyState } from './components/EmptyState'
import { MessageBubble } from './components/MessageBubble'
import { SourcePanel } from './components/SourcePanel'
import { chatPath, parsePublicRoute, sourcePath, type PublicRoute } from './lib/routes'
import type {
  AnswerPayload,
  ChatMessage,
  Citation,
  ClarificationAction,
  Conversation,
  FeedbackRating,
  RequestStage,
  SessionState,
} from './types'

const TERMINAL_STAGES = new Set<RequestStage>(['completed', 'refused', 'failed', 'expired', 'cancelled', 'rejected'])
const SESSION_RETRY_INITIAL_MS = 1000
const SESSION_RETRY_MAX_MS = 10000
const QUICK_TAGS = [
  { value: 'driver_points', label: 'Điểm lái xe' },
  { value: 'motorbike', label: 'Xe máy' },
  { value: 'car', label: 'Ô tô' },
  { value: 'payment', label: 'Nộp phạt' },
  { value: 'fine', label: 'Mức phạt' },
  { value: 'vehicle_docs', label: 'Giấy tờ xe' },
  { value: 'inspection', label: 'Đăng kiểm' },
  { value: 'alcohol', label: 'Nồng độ cồn' },
  { value: 'speeding', label: 'Tốc độ' },
  { value: 'red_light', label: 'Đèn đỏ' },
] as const

function createConversation(): Conversation {
  const now = Date.now()
  return {
    id: createGuestConversationId(),
    title: 'Cuộc trò chuyện mới',
    createdAt: now,
    updatedAt: now,
    messages: [],
  }
}

function App() {
  const [route, setRoute] = useState<PublicRoute>(() => parsePublicRoute(window.location.pathname))
  const [session, setSession] = useState<SessionState>({ status: 'checking' })
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<string>('')
  const [search, setSearch] = useState('')
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [desktopSidebarCollapsed, setDesktopSidebarCollapsed] = useState(false)
  const [desktopSidebarWidth, setDesktopSidebarWidth] = useState(304)
  const [desktopSidebarResizing, setDesktopSidebarResizing] = useState(false)
  const [sourceOpen, setSourceOpen] = useState(false)
  const [sourcePanelWidth, setSourcePanelWidth] = useState(358)
  const [sourcePanelResizing, setSourcePanelResizing] = useState(false)
  const [sourceDrawerOpen, setSourceDrawerOpen] = useState(false)
  const [isSending, setIsSending] = useState(false)
  const [composer, setComposer] = useState('')
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [operationError, setOperationError] = useState('')
  const [selectedTags, setSelectedTags] = useState<string[]>([])
  const [analyticsConsent, setAnalyticsConsentState] = useState(() => getAnalyticsConsent())
  const activeRequestCleanup = useRef<(() => void) | null>(null)
  const activeRequestTarget = useRef<{ conversationId: string; messageId: string } | null>(null)
  const requestInFlight = useRef(false)
  const timelineRef = useRef<HTMLDivElement | null>(null)
  const sidebarResizeRef = useRef<{ pointerId: number; startX: number; startWidth: number } | null>(null)
  const sourceResizeRef = useRef<{ pointerId: number; startX: number; startWidth: number } | null>(null)
  const demoStorageReady = useRef(false)
  const demoServerLoaded = useRef(false)
  const tabIdRef = useRef(getOrCreateTabId())
  const initialRouteRef = useRef(route)

  function startSidebarResize(event: ReactPointerEvent<HTMLDivElement>) {
    event.currentTarget.setPointerCapture(event.pointerId)
    setDesktopSidebarResizing(true)
    sidebarResizeRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startWidth: desktopSidebarWidth,
    }
  }

  function resizeSidebar(event: ReactPointerEvent<HTMLDivElement>) {
    const resize = sidebarResizeRef.current
    if (!resize || resize.pointerId !== event.pointerId) return
    setDesktopSidebarWidth(Math.min(440, Math.max(248, resize.startWidth + event.clientX - resize.startX)))
  }

  function stopSidebarResize(event: ReactPointerEvent<HTMLDivElement>) {
    if (sidebarResizeRef.current?.pointerId !== event.pointerId) return
    sidebarResizeRef.current = null
    setDesktopSidebarResizing(false)
    event.currentTarget.releasePointerCapture(event.pointerId)
  }

  function startSourceResize(event: ReactPointerEvent<HTMLDivElement>) {
    event.currentTarget.setPointerCapture(event.pointerId)
    setSourcePanelResizing(true)
    sourceResizeRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startWidth: sourcePanelWidth,
    }
  }

  function resizeSource(event: ReactPointerEvent<HTMLDivElement>) {
    const resize = sourceResizeRef.current
    if (!resize || resize.pointerId !== event.pointerId) return
    setSourcePanelWidth(Math.min(520, Math.max(280, resize.startWidth + resize.startX - event.clientX)))
  }

  function stopSourceResize(event: ReactPointerEvent<HTMLDivElement>) {
    if (sourceResizeRef.current?.pointerId !== event.pointerId) return
    sourceResizeRef.current = null
    setSourcePanelResizing(false)
    event.currentTarget.releasePointerCapture(event.pointerId)
  }

  useEffect(() => {
    void createSession().then(setSession)
  }, [])

  useEffect(() => {
    const stored = loadGuestConversations()
    const initialRoute = initialRouteRef.current
    const routedId = initialRoute.surface === 'chat' ? initialRoute.conversationId : undefined
    const routed = routedId ? stored.find((item) => item.id === routedId) : undefined
    const first = routed ?? stored[0] ?? createConversation()
    const next = routed || !routedId ? (stored.length > 0 ? stored : [first]) : [first, ...stored]
    setConversations(next)
    setActiveId(first.id)
    demoStorageReady.current = true
    if (initialRoute.surface === 'chat' && initialRoute.conversationId !== first.id) {
      navigate(chatPath(first.id), { replace: true })
    }
  }, [])

  useEffect(() => {
    if (!demoStorageReady.current) return
    saveGuestConversations(conversations)
  }, [conversations])

  useEffect(() => {
    if (session.status !== 'ready' || demoServerLoaded.current) return
    demoServerLoaded.current = true
    void loadConversations(tabIdRef.current)
      .then((stored) => {
        if (stored.length === 0) return
        setConversations((local) => {
          const localById = new Map(local.map((item) => [item.id, item]))
          const merged = stored.map((item) => {
            const cached = localById.get(item.id)
            localById.delete(item.id)
            return cached?.messages.length ? cached : item
          })
          return [...merged, ...localById.values()].sort((left, right) => right.updatedAt - left.updatedAt)
        })
      })
      .catch(() => {
        // Browser-local history remains available while server history reconnects on the next page load.
      })
  }, [session.status])

  useEffect(() => {
    if (session.status !== 'ready' || session.mock) return
    let cancelled = false
    const delay = Math.max(0, session.expiresAt * 1000 - Date.now() - 30000)
    const timer = window.setTimeout(() => {
      void createSession().then((renewed) => {
        if (!cancelled) setSession(renewed)
      })
    }, delay)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [session])

  // Guest sessions are intentionally self-healing: transient backend/network
  // failures stay hidden and retry in the background on an exponential timer.
  useEffect(() => {
    if (session.status === 'checking' || session.status === 'ready') return
    let cancelled = false
    let inFlight = false
    let attempt = 0
    let retryTimer: number | undefined
    const scheduleReconnect = () => {
      window.clearTimeout(retryTimer)
      const delay = Math.min(SESSION_RETRY_MAX_MS, SESSION_RETRY_INITIAL_MS * 2 ** attempt)
      retryTimer = window.setTimeout(() => void reconnect(), delay)
    }
    const reconnect = async () => {
      if (cancelled || inFlight) return
      inFlight = true
      const renewed = await createSession()
      inFlight = false
      if (cancelled) return
      setSession(renewed)
      if (renewed.status !== 'ready') {
        attempt += 1
        scheduleReconnect()
      }
    }
    const reconnectNow = () => {
      window.clearTimeout(retryTimer)
      void reconnect()
    }
    scheduleReconnect()
    window.addEventListener('online', reconnectNow)
    window.addEventListener('focus', reconnectNow)
    return () => {
      cancelled = true
      window.clearTimeout(retryTimer)
      window.removeEventListener('online', reconnectNow)
      window.removeEventListener('focus', reconnectNow)
    }
  }, [session.status])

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

  const latestAssistant = useMemo(
    () => [...(active?.messages ?? [])].reverse().find((message) => message.role === 'assistant'),
    [active?.messages],
  )
  const activeCitations = useMemo(
    () => (latestAssistant?.stage === 'completed' ? latestAssistant.citations ?? [] : []),
    [latestAssistant],
  )
  const routedCitationId = route.surface === 'chat' ? route.citationId : undefined
  const routedCitationFallback =
    routedCitationId && !activeCitations.some((citation) => citation.id === routedCitationId)
      ? [{ id: routedCitationId, provision: routedCitationId, sourceUnavailable: true }]
      : []
  const sourceCitations = activeCitations.length > 0 ? activeCitations : routedCitationFallback
  const sourceSelection = selectedCitation ?? routedCitationFallback[0] ?? null

  useEffect(() => {
    const onPopState = () => setRoute(parsePublicRoute(window.location.pathname))
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  useEffect(() => {
    const timeline = timelineRef.current
    if (typeof timeline?.scrollTo === 'function') {
      timeline.scrollTo({ top: timeline.scrollHeight, behavior: 'smooth' })
    }
  }, [active?.messages.length, latestAssistant?.content, latestAssistant?.stage])

  useEffect(() => {
    if (session.status !== 'ready' || route.surface !== 'chat' || !route.conversationId || conversations.length === 0) return
    const routed = conversations.find((conversation) => conversation.id === route.conversationId)
    if (!routed) {
      setOperationError('Không tìm thấy hội thoại này trong lịch sử của tab hiện tại.')
      return
    }
    setOperationError('')
    if (activeId !== routed.id) setActiveId(routed.id)
    if (routed.messages.length > 0) return
    void loadConversationMessages(routed.id, tabIdRef.current)
      .then((messages) => {
        // The mock API and a genuinely empty server conversation both return
        // an empty list. Replacing `messages` with another empty array here
        // retriggers this effect forever because `conversations` is a
        // dependency, eventually hitting React's maximum update depth.
        if (messages.length === 0) return
        setConversations((current) =>
          current.map((conversation) => (conversation.id === routed.id ? { ...conversation, messages } : conversation)),
        )
      })
      .catch((error) => {
        if (error instanceof ApiRequestError && error.status === 404) {
          setOperationError('')
          return
        }
        setOperationError(`Chưa tải được lịch sử hội thoại: ${userFacingError(error)}`)
      })
  }, [route, conversations, activeId, session.status])

  useEffect(() => {
    if (route.surface !== 'chat' || !route.citationId) return
    const citation = activeCitations.find((item) => item.id === route.citationId)
    setSourceOpen(true)
    if (citation) setSelectedCitation(citation)
    else setSelectedCitation(null)
    if (window.matchMedia('(max-width: 1050px)').matches) setSourceDrawerOpen(true)
  }, [route, activeCitations])

  useEffect(() => {
    if (!active || !latestAssistant || latestAssistant.stage !== 'completed') return
    const citations = latestAssistant.citations ?? []
    const shouldResolve = citations.some((citation) => !citation.sourceUnavailable && !hasSourceDetail(citation))
    if (!shouldResolve) return

    void resolveCitations(citations.map((citation) => citation.id))
      .then((details) => {
        const enriched = mergeCitationDetails(citations, details)
        updateAssistant(active.id, latestAssistant.id, { citations: enriched })
        setSelectedCitation((current) => {
          if (!current) return current
          return enriched.find((citation) => citation.id === current.id) ?? current
        })
      })
      .catch(() => {
        const unavailable = citations.map((citation) => ({ ...citation, sourceUnavailable: true }))
        updateAssistant(active.id, latestAssistant.id, { citations: unavailable })
        setSelectedCitation((current) => {
          if (!current) return current
          return unavailable.find((citation) => citation.id === current.id) ?? current
        })
      })
  }, [active, latestAssistant, activeCitations])

  function navigate(path: string, options: { replace?: boolean } = {}) {
    if (window.location.pathname === path) {
      setRoute(parsePublicRoute(path))
      return
    }
    const method = options.replace ? 'replaceState' : 'pushState'
    window.history[method](null, '', path)
    setRoute(parsePublicRoute(path))
  }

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
    navigate(chatPath(next.id))
    trackChatStarted()
  }

  async function removeChat(id: string) {
    setOperationError('')
    const remoteBacked = Boolean(conversations.find((item) => item.id === id)?.messages.length)
    try {
      if (remoteBacked) {
        const csrfToken = session.status === 'ready' ? session.csrfToken : undefined
        await deleteConversation(id, csrfToken, tabIdRef.current)
      }
    } catch (error) {
      setOperationError(`Chưa xóa được hội thoại: ${userFacingError(error)}`)
      return
    }
    const remaining = conversations.filter((item) => item.id !== id)
    if (remaining.length === 0) {
      const next = createConversation()
      setConversations([next])
      setActiveId(next.id)
      navigate(chatPath(next.id), { replace: true })
      return
    }
    setConversations(remaining)
    if (activeId === id) {
      setActiveId(remaining[0].id)
      navigate(chatPath(remaining[0].id), { replace: true })
    }
  }

  async function renameChat(id: string, title: string) {
    const clean = title.replace(/\s+/g, ' ').trim()
    if (!clean) return
    setOperationError('')
    const remoteBacked = Boolean(conversations.find((item) => item.id === id)?.messages.length)
    try {
      if (remoteBacked) {
        const csrfToken = session.status === 'ready' ? session.csrfToken : undefined
        await renameConversation(id, clean, csrfToken, tabIdRef.current)
      }
      updateConversation(id, (conversation) => ({
        ...conversation,
        title: clean.length > 64 ? `${clean.slice(0, 61).trim()}...` : clean,
        updatedAt: Date.now(),
      }))
      setRenamingId(null)
    } catch (error) {
      setOperationError(`Chưa đổi tên được hội thoại: ${userFacingError(error)}`)
    }
  }

  async function selectConversation(id: string) {
    setActiveId(id)
    navigate(chatPath(id))
    const selected = conversations.find((item) => item.id === id)
    if (!selected || selected.messages.length > 0) return
    try {
      const messages = await loadConversationMessages(id, tabIdRef.current)
      updateConversation(id, (conversation) => ({ ...conversation, messages }))
    } catch (error) {
      setOperationError(`Chưa tải được lịch sử hội thoại: ${userFacingError(error)}`)
    }
  }

  function selectCitation(citation: Citation) {
    setSelectedCitation(citation)
    setSourceOpen(true)
    if (window.matchMedia('(max-width: 1050px)').matches) setSourceDrawerOpen(true)
    if (active) navigate(sourcePath(active.id, citation.id))
  }

  async function sendMessage(
    text = composer,
    clarification?: { id: string; action: ClarificationAction; sourceMessageId?: string },
  ) {
    const message = text.trim()
    if (!message || !active || requestInFlight.current) return
    let readySession = session.status === 'ready' ? session : undefined
    if (!readySession || isSessionExpired(readySession)) {
      const renewed = await createSession()
      setSession(renewed)
      if (renewed.status !== 'ready') {
        setComposer(message)
        return
      }
      readySession = renewed
    }

    requestInFlight.current = true
    setIsSending(true)
    setComposer('')
    setSelectedCitation(null)
    setSourceOpen(false)
    setSourceDrawerOpen(false)
    if (clarification?.sourceMessageId) {
      updateAssistant(active.id, clarification.sourceMessageId, {
        feedbackDetailOpen: false,
        clarificationHandled: true,
      })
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
    activeRequestTarget.current = { conversationId: active.id, messageId: assistantMessage.id }
    persist(conversations.map((item) => (item.id === active.id ? optimistic : item)))

    let admittedConversationId: string | null = null
    try {
      const accepted = await ask(readySession, {
        conversationId: active.id,
        tabId: tabIdRef.current,
        idempotencyKey: userMessage.id,
        message,
        clientTags: selectedTags,
        clarificationId: clarification?.id,
        clarificationAction: clarification?.action,
      })
      trackQuestionSubmitted()
      const resolvedConversationId = accepted.conversationId || active.id
      admittedConversationId = resolvedConversationId
      activeRequestTarget.current = { conversationId: resolvedConversationId, messageId: assistantMessage.id }
      if (resolvedConversationId !== active.id) {
        setConversations((current) =>
          current.map((item) => (item.id === active.id ? { ...item, id: resolvedConversationId } : item)),
        )
        setActiveId(resolvedConversationId)
        navigate(chatPath(resolvedConversationId), { replace: true })
      }
      updateAssistant(resolvedConversationId, assistantMessage.id, { requestId: accepted.requestId })
      activeRequestCleanup.current?.()
      let cancelled = false
      let pollingStarted = false
      const startPolling = (connectionError: string) => {
        if (pollingStarted) return
        pollingStarted = true
        updateAssistant(resolvedConversationId, assistantMessage.id, {
          errorClass: 'Kết nối trực tiếp bị gián đoạn. Đang tiếp tục chờ kết quả.',
        })
        void pollRequestStatus(accepted.requestId, {
          onStage: (stage) => updateAssistant(resolvedConversationId, assistantMessage.id, { stage }),
          shouldStop: () => cancelled,
        })
          .then((payload) => completeAssistant(resolvedConversationId, assistantMessage.id, payload))
          .catch((pollError) => {
            const recovery = userFacingErrorState(pollError)
            if (recovery.requiresSessionRecovery) {
              setSession({ status: 'missing', message: recovery.message })
            }
            failAssistant(resolvedConversationId, assistantMessage.id, `${connectionError} ${recovery.message}`)
          })
      }
      let cleanup: () => void
      try {
        cleanup = subscribeToRequest(accepted.eventUrl, {
          onStage: (stage) => updateAssistant(resolvedConversationId, assistantMessage.id, { stage }),
          onDelta: (text) => appendVerifiedDelta(resolvedConversationId, assistantMessage.id, text),
          onCompleted: (payload) => completeAssistant(resolvedConversationId, assistantMessage.id, payload),
          onError: startPolling,
        })
      } catch (error) {
        cleanup = () => undefined
        startPolling(error instanceof Error ? error.message : 'Không mở được kết nối trực tiếp.')
      }
      const target = activeRequestTarget.current
      if (target?.conversationId === resolvedConversationId && target.messageId === assistantMessage.id) {
        activeRequestCleanup.current = () => {
          cancelled = true
          cleanup()
        }
      } else {
        cleanup()
      }
    } catch (error) {
      const recovery = userFacingErrorState(error)
      if (admittedConversationId) {
        failAssistant(admittedConversationId, assistantMessage.id, recovery.message)
        return
      }
      setComposer(message)
      updateConversation(active.id, (conversation) => ({
        ...conversation,
        title: active.title,
        updatedAt: active.updatedAt,
        messages: conversation.messages.filter(
          (item) => item.id !== userMessage.id && item.id !== assistantMessage.id,
        ),
      }))
      setOperationError(recovery.message)
      if (clarification?.sourceMessageId) {
        updateAssistant(active.id, clarification.sourceMessageId, { clarificationHandled: false })
      }
      if (recovery.requiresSessionRecovery) {
        setSession({ status: 'missing', message: recovery.message })
      }
      requestInFlight.current = false
      activeRequestTarget.current = null
      setIsSending(false)
    }
  }

  function updateAssistant(conversationId: string, id: string, patch: Partial<ChatMessage>) {
    updateConversation(conversationId, (conversation) => ({
      ...conversation,
      updatedAt: Date.now(),
      messages: conversation.messages.map((message) => (message.id === id ? { ...message, ...patch } : message)),
    }))
  }

  function appendVerifiedDelta(conversationId: string, id: string, delta: string) {
    updateConversation(conversationId, (conversation) => ({
      ...conversation,
      updatedAt: Date.now(),
      messages: conversation.messages.map((message) =>
        message.id === id
          ? { ...message, content: `${message.content}${delta}`, serverStreamed: true, stage: 'verifying_answer' }
          : message,
      ),
    }))
  }

  function finishRequest(conversationId: string, messageId: string) {
    const target = activeRequestTarget.current
    if (!target || target.conversationId !== conversationId || target.messageId !== messageId) return
    activeRequestCleanup.current?.()
    activeRequestCleanup.current = null
    activeRequestTarget.current = null
    requestInFlight.current = false
    setIsSending(false)
  }

  function completeAssistant(conversationId: string, id: string, payload: AnswerPayload) {
    const terminalStage = terminalStageFromPayload(payload)
    const needsClarification =
      payload.stage === 'needs_clarification' ||
      payload.status === 'clarification_pending' ||
      payload.status === 'needs_clarification'
    if (needsClarification && !payload.clarification) {
      failAssistant(conversationId, id, 'Hệ thống yêu cầu làm rõ nhưng thiếu nội dung câu hỏi. Vui lòng thử lại.')
      return
    }
    if (needsClarification && payload.clarification) {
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
      finishRequest(conversationId, id)
      return
    }
    const citations = normalizeCitations(payload)
    const finalStage = payload.ok === false ? 'failed' : terminalStage
    updateAssistant(conversationId, id, {
      content: answerTextFromPayload(payload),
      citations,
      requestId: payload.request_id,
      backendMessageId: payload.assistant_message_id ?? payload.message_id,
      traceId: payload.safe_trace_id ?? payload.request_id,
      errorClass: payload.error?.class,
      sourceVerdict: payload.source_verdict,
      stage: finalStage,
    })
    trackAnswerCompleted({
      status: finalStage,
      modelId: typeof payload.meta?.gemini === 'object' && payload.meta.gemini ? String((payload.meta.gemini as Record<string, unknown>).model_id ?? '') : undefined,
      cacheHit: Boolean(payload.meta?.cache_hit),
    })
    setSelectedCitation(payload.status === 'completed' ? citations[0] ?? null : null)
    finishRequest(conversationId, id)
  }

  function failAssistant(conversationId: string, id: string, error: string) {
    updateAssistant(conversationId, id, {
      content: error,
      stage: 'failed',
      errorClass: error,
      citations: [],
    })
    finishRequest(conversationId, id)
  }

  function terminalStageFromPayload(payload: AnswerPayload): RequestStage {
    if (payload.stage && TERMINAL_STAGES.has(payload.stage)) return payload.stage
    if (payload.status && TERMINAL_STAGES.has(payload.status as RequestStage)) return payload.status as RequestStage
    return 'completed'
  }

  function stopRequest() {
    const target = activeRequestTarget.current
    activeRequestCleanup.current?.()
    activeRequestCleanup.current = null
    activeRequestTarget.current = null
    requestInFlight.current = false
    setIsSending(false)
    if (target) {
      updateAssistant(target.conversationId, target.messageId, {
        content: 'Đã dừng chờ kết quả trên thiết bị này.',
        stage: 'failed',
        errorClass: 'local subscription cancelled',
      })
    }
  }

  async function recordFeedback(message: ChatMessage, rating: FeedbackRating) {
    if (!active) return
    if (
      message.feedbackState === 'sending' ||
      message.feedbackState === 'detail_sending' ||
      message.feedbackState === 'liked' ||
      message.feedbackState === 'disliked'
    ) {
      return
    }
    if (message.stage !== 'completed' || (!message.backendMessageId && !message.requestId)) {
      updateAssistant(active.id, message.id, { feedbackState: 'failed', errorClass: 'feedback unavailable' })
      return
    }
    if (rating === 'dislike') {
      updateAssistant(active.id, message.id, {
        feedbackDetailOpen: true,
        feedbackCategories: [],
        feedbackComment: '',
        errorClass: undefined,
      })
      return
    }
    updateAssistant(active.id, message.id, { feedbackState: 'sending' })
    try {
      await submitFeedback({
        messageId: message.backendMessageId,
        requestId: message.requestId,
        csrfToken: session.status === 'ready' ? session.csrfToken : undefined,
        rating: 'like',
        categories: ['helpful'],
      })
      updateAssistant(active.id, message.id, {
        feedbackState: 'liked',
        feedbackDetailOpen: false,
      })
      trackAnswerFeedback({
        rating: 'like',
        hasReason: false,
        responseStatus: message.stage,
      })
    } catch (error) {
      updateAssistant(active.id, message.id, { feedbackState: 'failed', errorClass: userFacingError(error) })
    }
  }

  async function submitFeedbackDetail(message: ChatMessage) {
    if (!active || (!message.backendMessageId && !message.requestId)) return
    const categories = message.feedbackCategories ?? []
    const comment = message.feedbackComment?.trim()
    if (categories.length === 0 && !comment) return
    updateAssistant(active.id, message.id, { feedbackState: 'detail_sending' })
    try {
      await submitFeedback({
        messageId: message.backendMessageId,
        requestId: message.requestId,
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
    if (!message.clarification || message.clarificationHandled || requestInFlight.current) return
    void sendMessage(text, {
      id: message.clarification.clarification_id,
      action,
      sourceMessageId: message.id,
    })
  }

  function toggleTag(tag: string) {
    setSelectedTags((current) =>
      current.includes(tag)
        ? current.filter((item) => item !== tag)
        : [...current, tag],
    )
  }

  const ready = session.status === 'ready'
  const canSend = ready && composer.trim().length > 0 && !isSending
  const showChatRoute = route.surface === 'chat'
  const sourceAvailable = sourceCitations.length > 0
  const showSourcePanel = showChatRoute && sourceOpen && sourceAvailable

  return (
    <Tooltip.Provider delayDuration={160}>
      <div
        className="app-shell"
        data-sidebar-collapsed={desktopSidebarCollapsed}
        data-sidebar-resizing={desktopSidebarResizing}
        style={{ '--sidebar-width': `${desktopSidebarWidth}px` } as CSSProperties}
      >
        <aside className="sidebar desktop-sidebar" aria-label="Danh sách hội thoại">
          <button
            type="button"
            className="sidebar-collapse-button"
            aria-label="Thu gọn thanh bên"
            onClick={() => setDesktopSidebarCollapsed(true)}
          >
            <PanelLeftClose size={18} />
          </button>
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
          />
          <div
            className="sidebar-resizer"
            role="separator"
            aria-label="Thay đổi chiều rộng thanh bên"
            aria-orientation="vertical"
            aria-valuemin={248}
            aria-valuemax={440}
            aria-valuenow={desktopSidebarWidth}
            tabIndex={0}
            onPointerDown={startSidebarResize}
            onPointerMove={resizeSidebar}
            onPointerUp={stopSidebarResize}
            onPointerCancel={stopSidebarResize}
            onDoubleClick={() => setDesktopSidebarWidth(304)}
            onKeyDown={(event) => {
              if (event.key === 'ArrowLeft') setDesktopSidebarWidth((width) => Math.max(248, width - 16))
              if (event.key === 'ArrowRight') setDesktopSidebarWidth((width) => Math.min(440, width + 16))
            }}
          />
        </aside>

        <Dialog.Root open={sidebarOpen} onOpenChange={setSidebarOpen}>
          <Dialog.Portal>
            <Dialog.Overlay className="drawer-overlay" />
            <Dialog.Content className="mobile-drawer" aria-label="Danh sách hội thoại">
              <Dialog.Title className="sr-only">Danh sách hội thoại</Dialog.Title>
              <Dialog.Description className="sr-only">Tìm, đổi tên, xóa hoặc chọn hội thoại hiện có.</Dialog.Description>
              <button
                type="button"
                className="sidebar-collapse-button mobile-drawer-collapse-button"
                aria-label="Đóng thanh bên"
                onClick={() => setSidebarOpen(false)}
              >
                <PanelLeftClose size={18} />
              </button>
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
              />
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>

        <main className="workspace">
          <button
            type="button"
            className="mobile-sidebar-open mobile-only"
            aria-label="Mở thanh bên"
            onClick={() => setSidebarOpen(true)}
          >
            <PanelLeftOpen size={18} />
          </button>
          {desktopSidebarCollapsed ? (
            <button
              type="button"
              className="desktop-sidebar-reopen"
              aria-label="Mở thanh bên"
              onClick={() => setDesktopSidebarCollapsed(false)}
            >
              <PanelLeftOpen size={18} />
            </button>
          ) : null}
          <AnalyticsConsentBanner
            consent={analyticsConsent}
            onChoose={(choice) => {
              setAnalyticsConsent(choice)
              setAnalyticsConsentState(choice)
              if (choice === 'granted') trackChatStarted()
            }}
          />
          <div className="source-toolbar">
            <button
              type="button"
              className={`icon-button ${sourceAvailable ? 'source-action' : ''}`}
              aria-label={sourceAvailable ? (sourceOpen ? 'Ẩn nguồn' : 'Mở nguồn') : 'Chưa có nguồn'}
              disabled={!sourceAvailable}
              onClick={() => {
                const mobile = window.matchMedia('(max-width: 1050px)').matches
                setSourceOpen((value) => {
                  const next = !value
                  if (mobile) setSourceDrawerOpen(next)
                  return next
                })
              }}
            >
              <PanelRightOpen size={18} />
            </button>
          </div>

          {operationError ? <div className="operation-error" role="alert">{operationError}</div> : null}

          <div
            className="chat-grid"
            data-source-open={showSourcePanel}
            data-source-resizing={sourcePanelResizing}
            style={{ '--source-width': `${sourcePanelWidth}px` } as CSSProperties}
          >
            <AssistantThreadRoot className="thread-panel">
              <div ref={timelineRef} className="timeline" aria-label="Nội dung hội thoại">
                {route.surface === 'not_found' ? (
                  <RouteFallback path={route.path} onBackToChat={() => navigate(chatPath(), { replace: true })} />
                ) : (active?.messages.length ?? 0) === 0 ? (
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

              {showChatRoute ? (
                <>
                  <div className="quick-tags" aria-label="Ngữ cảnh câu hỏi">
                    <span>Ngữ cảnh:</span>
                    {QUICK_TAGS.map((tag) => (
                      <button
                        key={tag.value}
                        type="button"
                        data-active={selectedTags.includes(tag.value)}
                        onClick={() => toggleTag(tag.value)}
                      >
                        {tag.label}
                      </button>
                    ))}
                    {selectedTags.length ? (
                      <button type="button" className="clear-tags" onClick={() => setSelectedTags([])}>
                        Xóa tag
                      </button>
                    ) : null}
                  </div>
                  <Composer
                    value={composer}
                    ready={ready}
                    isSending={isSending}
                    canSend={canSend}
                    onChange={setComposer}
                    onSubmit={() => void sendMessage()}
                    onStop={stopRequest}
                  />
                  <p className="disclaimer">
                    Thông tin chỉ để tham khảo. Luôn đối chiếu văn bản chính thức và ngày hiệu lực trước khi áp dụng.
                  </p>
                </>
              ) : null}
            </AssistantThreadRoot>

            <aside className="source-panel" data-open={sourceOpen} aria-label="Nguồn và trích dẫn">
              <div
                className="source-resizer"
                role="separator"
                aria-label="Thay đổi chiều rộng tab Luật"
                aria-orientation="vertical"
                aria-valuemin={280}
                aria-valuemax={520}
                aria-valuenow={sourcePanelWidth}
                tabIndex={0}
                onPointerDown={startSourceResize}
                onPointerMove={resizeSource}
                onPointerUp={stopSourceResize}
                onPointerCancel={stopSourceResize}
                onDoubleClick={() => setSourcePanelWidth(358)}
                onKeyDown={(event) => {
                  if (event.key === 'ArrowLeft') setSourcePanelWidth((width) => Math.min(520, width + 16))
                  if (event.key === 'ArrowRight') setSourcePanelWidth((width) => Math.max(280, width - 16))
                }}
              />
              <SourcePanel citations={sourceCitations} selected={sourceSelection} onSelect={selectCitation} />
            </aside>
          </div>

          <Dialog.Root open={sourceDrawerOpen} onOpenChange={setSourceDrawerOpen}>
            <Dialog.Portal>
              <Dialog.Overlay className="drawer-overlay source-drawer-overlay" />
              <Dialog.Content className="source-drawer" aria-label="Nguồn và trích dẫn">
                <Dialog.Title className="sr-only">Nguồn và trích dẫn</Dialog.Title>
                <Dialog.Description className="sr-only">
                  Xem văn bản, điều khoản, ngày hiệu lực và trạng thái xác minh của câu trả lời.
                </Dialog.Description>
                <button type="button" className="drawer-close" onClick={() => setSourceDrawerOpen(false)} aria-label="Đóng nguồn">
                  <X size={18} />
                </button>
                <SourcePanel citations={sourceCitations} selected={sourceSelection} onSelect={selectCitation} />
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
    <section className="analytics-consent" aria-label="Lựa chọn phân tích sản phẩm">
      <span>Cho phép đo lường ẩn danh để cải thiện sản phẩm? Không gửi nội dung chat, mã yêu cầu hay định danh.</span>
      <div>
        <button type="button" className="inline-action" onClick={() => onChoose('denied')}>
          Không
        </button>
        <button type="button" className="inline-action" onClick={() => onChoose('granted')}>
          Đồng ý
        </button>
      </div>
    </section>
  )
}

function RouteFallback({ path, onBackToChat }: { path: string; onBackToChat: () => void }) {
  return (
    <section className="empty-state" aria-labelledby="route-fallback-title">
      <p className="eyebrow">Đường dẫn không hỗ trợ</p>
      <h2 id="route-fallback-title">Không tìm thấy màn hình này.</h2>
      <p>Đường dẫn {path} không thuộc khu vực chat công khai. Quay lại chat để tiếp tục hỏi đáp.</p>
      <div className="sample-grid">
        <button type="button" onClick={onBackToChat}>
          Quay lại chat
        </button>
      </div>
    </section>
  )
}

function hasSourceDetail(citation: Citation): boolean {
  return Boolean(
    citation.fullText ||
      citation.text ||
      citation.excerpt ||
      citation.officialSymbol ||
      citation.effectiveDate ||
      (citation.headingChain && citation.headingChain.length > 0),
  )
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
        <span className="brand-mark" aria-hidden="true" />
        <div><strong>Hỏi Đáp GTĐB</strong></div>
      </div>
      <div className="sidebar-menu">
        <button type="button" className="new-chat" onClick={onNew}>
          <SquarePen size={18} />
          Đoạn chat mới
        </button>
        <label className="search-box">
          <Search size={16} />
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Tìm hội thoại" />
        </label>
        <div className="thread-list" data-history-visible="true">
          {conversations.map((conversation) => (
            <div key={conversation.id} className="thread-row" data-active={conversation.id === activeId}>
              {renamingId === conversation.id ? (
                <input
                  className="rename-input"
                  aria-label={`Đổi tên hội thoại ${conversation.title}`}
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
                </button>
              )}
              <button type="button" className="delete-thread edit-thread" onClick={() => setRenamingId(conversation.id)} aria-label="Đổi tên hội thoại">
                <Edit3 size={15} />
              </button>
              <button type="button" className="delete-thread remove-thread" onClick={() => void onDelete(conversation.id)} aria-label="Xóa hội thoại">
                <Trash2 size={15} />
              </button>
            </div>
          ))}
        </div>
      </div>
      <p className="ephemeral-history-note">
        Lịch sử của tab này tự hết hạn sau 7 ngày.
      </p>
    </div>
  )
}

export default App
