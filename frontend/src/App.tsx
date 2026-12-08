import { useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties, PointerEvent as ReactPointerEvent } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import * as Tooltip from '@radix-ui/react-tooltip'
import {
  Check,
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
  resolveCitations,
  renameConversation,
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
import { conversationIdForAsk, isLocalConversationId, makeId, titleFromQuestion } from './lib/ids'
import { AssistantThreadRoot } from './lib/assistantUi'
import { AuthSurface } from './components/AuthSurface'
import { Composer } from './components/Composer'
import { EmptyState } from './components/EmptyState'
import { LegalFooterBar, LegalPolicyDialog, LegalPolicyPage } from './components/LegalPolicyView'
import { MessageBubble } from './components/MessageBubble'
import { SourcePanel } from './components/SourcePanel'
import { chatPath, homePath, parsePublicRoute, policyPath, sourcePath, type PolicySection, type PublicRoute } from './lib/routes'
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
const VEHICLE_TAGS = [
  { value: 'motorbike', label: 'Xe máy' },
  { value: 'car', label: 'Ô tô' },
  { value: 'truck', label: 'Xe tải' },
] as const

const TOPIC_TAGS = [
  { value: 'fine', label: 'Mức phạt' },
  { value: 'driver_points', label: 'Điểm GPLX' },
  { value: 'alcohol', label: 'Nồng độ cồn' },
  { value: 'vehicle_docs', label: 'Giấy tờ xe' },
  { value: 'inspection', label: 'Đăng kiểm' },
] as const

const VEHICLE_TAG_VALUES = new Set<string>(VEHICLE_TAGS.map((tag) => tag.value))

function createConversation(): Conversation {
  const now = Date.now()
  return {
    id: makeId('thread'),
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
  const [historyReady, setHistoryReady] = useState(false)
  const [historyDisabled, setHistoryDisabled] = useState(false)
  const [composer, setComposer] = useState('')
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [operationError, setOperationError] = useState('')
  const [policyModalSection, setPolicyModalSection] = useState<PolicySection | null>(null)
  const [selectedTags, setSelectedTags] = useState<string[]>([])
  const [analyticsConsent, setAnalyticsConsentState] = useState(() => getAnalyticsConsent())
  const activeRequestCleanup = useRef<(() => void) | null>(null)
  const activeRequestTarget = useRef<{ conversationId: string; messageId: string } | null>(null)
  const activeRequestToken = useRef<symbol | null>(null)
  const requestInFlight = useRef(false)
  const timelineRef = useRef<HTMLDivElement | null>(null)
  const sidebarResizeRef = useRef<{ pointerId: number; startX: number; startWidth: number } | null>(null)
  const sourceResizeRef = useRef<{ pointerId: number; startX: number; startWidth: number } | null>(null)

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
    let cancelled = false
    void createSession().then((next) => {
      if (!cancelled) setSession(next)
    })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (route.surface !== 'chat') return
    let cancelled = false
    if (session.status !== 'ready') return
    setHistoryReady(false)
    void loadConversations()
      .then((stored) => {
        if (cancelled) return
        setHistoryDisabled(false)
        if (stored.length > 0) {
          setConversations(stored)
          setActiveId(stored[0].id)
          return
        }
        const first = createConversation()
        setConversations([first])
        setActiveId(first.id)
      })
      .catch((error) => {
        if (cancelled) return
        const recovery = userFacingErrorState(error)
        const historyUnavailable =
          (error instanceof ApiRequestError &&
            (error as ApiRequestError & { kind?: string }).kind === 'history_unavailable') ||
          recovery.message.startsWith('Lịch sử hội thoại chưa được bật')
        if (historyUnavailable) {
          setHistoryDisabled(true)
        } else {
          setOperationError(`Chưa tải được lịch sử hội thoại: ${recovery.message}`)
        }
        setConversations((current) => {
          if (current.length > 0) return current
          const fallback = createConversation()
          setActiveId(fallback.id)
          return [fallback]
        })
        if (recovery.requiresSessionRecovery) setSession({ status: 'missing', message: recovery.message })
      })
      .finally(() => {
        if (!cancelled) setHistoryReady(true)
      })
    return () => {
      cancelled = true
    }
  }, [route.surface, session.status])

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

  useEffect(() => {
    if (session.status === 'checking' || session.status === 'ready') return
    let cancelled = false
    let inFlight = false
    let attempt = 0
    let retryTimer: number | undefined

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
    const scheduleReconnect = () => {
      window.clearTimeout(retryTimer)
      const delay = Math.min(SESSION_RETRY_MAX_MS, SESSION_RETRY_INITIAL_MS * 2 ** attempt)
      retryTimer = window.setTimeout(() => void reconnect(), delay)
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
    return () => {
      activeRequestToken.current = null
      activeRequestCleanup.current?.()
      activeRequestCleanup.current = null
      activeRequestTarget.current = null
      requestInFlight.current = false
    }
  }, [])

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
    timelineRef.current?.scrollTo({ top: timelineRef.current.scrollHeight, behavior: 'smooth' })
  }, [active?.messages.length, latestAssistant?.content, latestAssistant?.stage])

  useEffect(() => {
    if (route.surface !== 'chat' || !route.conversationId || conversations.length === 0) return
    const routed = conversations.find((conversation) => conversation.id === route.conversationId)
    if (!routed) {
      setOperationError('Không tìm thấy hội thoại này trong lịch sử của trình duyệt hiện tại.')
      return
    }
    setOperationError('')
    if (activeId !== routed.id) setActiveId(routed.id)
    if (routed.messages.length > 0 || isLocalConversationId(routed.id)) return
    void loadConversationMessages(routed.id)
      .then((messages) => {
        setConversations((current) =>
          current.map((conversation) => (conversation.id === routed.id ? { ...conversation, messages } : conversation)),
        )
      })
      .catch((error) => {
        setOperationError(`Chưa tải được lịch sử hội thoại: ${userFacingError(error)}`)
      })
  }, [route, conversations, activeId])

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
    navigate(chatPath())
    trackChatStarted()
  }

  async function removeChat(id: string) {
    setOperationError('')
    try {
      if (!isLocalConversationId(id)) {
        await deleteConversation(id, session.status === 'ready' ? session.csrfToken : undefined)
      }
    } catch (error) {
      setOperationError(`Chưa xóa được hội thoại: ${userFacingError(error)}`)
      return
    }
    if (activeRequestTarget.current?.conversationId === id) {
      cancelActiveRequest()
    }
    const remaining = conversations.filter((item) => item.id !== id)
    if (remaining.length === 0) {
      const next = createConversation()
      setConversations([next])
      setActiveId(next.id)
      navigate(chatPath(), { replace: true })
      return
    }
    setConversations(remaining)
    if (activeId === id) {
      setActiveId(remaining[0].id)
      navigate(isLocalConversationId(remaining[0].id) ? chatPath() : chatPath(remaining[0].id), { replace: true })
    }
  }

  async function renameChat(id: string, title: string) {
    const clean = title.replace(/\s+/g, ' ').trim()
    if (!clean) return
    setOperationError('')
    try {
      if (!isLocalConversationId(id)) {
        await renameConversation(id, clean, session.status === 'ready' ? session.csrfToken : undefined)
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
    navigate(isLocalConversationId(id) ? chatPath() : chatPath(id))
  }

  function selectCitation(citation: Citation) {
    setSelectedCitation(citation)
    setSourceOpen(true)
    if (window.matchMedia('(max-width: 1050px)').matches) setSourceDrawerOpen(true)
    const serverConversationId = active ? conversationIdForAsk(active.id) : undefined
    if (serverConversationId) navigate(sourcePath(serverConversationId, citation.id))
  }

  async function sendMessage(
    text = composer,
    clarification?: { id: string; action: ClarificationAction; sourceMessageId?: string },
    options?: { ignoreTags?: boolean },
  ) {
    const message = text.trim()
    const readySession = session.status === 'ready' ? session : undefined
    if (!message || !active || !readySession || requestInFlight.current) return
    if (isSessionExpired(readySession)) {
      setComposer(message)
      setSession({
        status: 'missing',
        message: 'Phiên đã hết hạn. Xác minh lại phiên bảo mật rồi gửi lại câu hỏi.',
      })
      return
    }

    const effectiveTags = options?.ignoreTags ? [] : selectedTags
    const requestToken = Symbol('request')
    activeRequestToken.current = requestToken
    requestInFlight.current = true
    setIsSending(true)
    setComposer('')
    setSelectedTags([])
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
      animateResponse: true,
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
        conversationId: conversationIdForAsk(active.id),
        idempotencyKey: userMessage.id,
        message,
        clientTags: effectiveTags,
        clarificationId: clarification?.id,
        clarificationAction: clarification?.action,
      })
      if (activeRequestToken.current !== requestToken) return
      trackQuestionSubmitted()
      const resolvedConversationId = accepted.conversationId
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
        if (pollingStarted || cancelled || activeRequestToken.current !== requestToken) return
        pollingStarted = true
        updateAssistant(resolvedConversationId, assistantMessage.id, {
          errorClass: 'Kết nối trực tiếp bị gián đoạn. Đang tiếp tục chờ kết quả.',
        })
        void pollRequestStatus(accepted.requestId, {
          onStage: (stage) => {
            if (cancelled || activeRequestToken.current !== requestToken) return
            updateAssistant(resolvedConversationId, assistantMessage.id, { stage })
          },
          shouldStop: () => cancelled || activeRequestToken.current !== requestToken,
        })
          .then((payload) => {
            if (cancelled || activeRequestToken.current !== requestToken) return
            completeAssistant(resolvedConversationId, assistantMessage.id, payload, requestToken)
          })
          .catch((pollError) => {
            if (cancelled || activeRequestToken.current !== requestToken) return
            const recovery = userFacingErrorState(pollError)
            if (recovery.requiresSessionRecovery) {
              setSession({ status: 'missing', message: recovery.message })
            }
            failAssistant(resolvedConversationId, assistantMessage.id, `${connectionError} ${recovery.message}`, requestToken)
          })
      }
      let cleanup: () => void
      try {
        cleanup = subscribeToRequest(accepted.eventUrl, {
          onStage: (stage) => {
            if (cancelled || activeRequestToken.current !== requestToken) return
            updateAssistant(resolvedConversationId, assistantMessage.id, { stage })
          },
          onCompleted: (payload) => {
            if (cancelled || activeRequestToken.current !== requestToken) return
            completeAssistant(resolvedConversationId, assistantMessage.id, payload, requestToken)
          },
          onError: startPolling,
        })
      } catch (error) {
        cleanup = () => undefined
        startPolling(error instanceof Error ? error.message : 'Không mở được kết nối trực tiếp.')
      }
      const target = activeRequestTarget.current
      if (
        activeRequestToken.current === requestToken &&
        target?.conversationId === resolvedConversationId &&
        target.messageId === assistantMessage.id
      ) {
        activeRequestCleanup.current = () => {
          cancelled = true
          cleanup()
        }
      } else {
        cancelled = true
        cleanup()
      }
    } catch (error) {
      if (activeRequestToken.current !== requestToken) return
      const recovery = userFacingErrorState(error)
      if (admittedConversationId) {
        failAssistant(admittedConversationId, assistantMessage.id, recovery.message, requestToken)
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
        setSession({
          status: 'missing',
          message: recovery.message,
        })
      }
      cancelActiveRequest()
    }
  }

  function updateAssistant(conversationId: string, id: string, patch: Partial<ChatMessage>) {
    updateConversation(conversationId, (conversation) => ({
      ...conversation,
      updatedAt: Date.now(),
      messages: conversation.messages.map((message) => (message.id === id ? { ...message, ...patch } : message)),
    }))
  }

  function cancelActiveRequest() {
    activeRequestToken.current = null
    activeRequestCleanup.current?.()
    activeRequestCleanup.current = null
    activeRequestTarget.current = null
    requestInFlight.current = false
    setIsSending(false)
  }

  function finishRequest(conversationId: string, messageId: string, requestToken?: symbol) {
    if (requestToken && activeRequestToken.current !== requestToken) return
    const target = activeRequestTarget.current
    if (!target || target.conversationId !== conversationId || target.messageId !== messageId) return
    cancelActiveRequest()
  }

  function completeAssistant(conversationId: string, id: string, payload: AnswerPayload, requestToken?: symbol) {
    if (requestToken && activeRequestToken.current !== requestToken) return
    try {
      const terminalStage = terminalStageFromPayload(payload)
      const needsClarification =
        payload.stage === 'needs_clarification' ||
        payload.status === 'clarification_pending' ||
        payload.status === 'needs_clarification'
      if (needsClarification && !payload.clarification) {
        failAssistant(conversationId, id, 'Hệ thống yêu cầu làm rõ nhưng thiếu nội dung câu hỏi. Vui lòng thử lại.', requestToken)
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
        return
      }
      const citations = normalizeCitations(payload)
      const finalStage = terminalStage === 'refused' ? 'refused' : payload.ok === false ? 'failed' : terminalStage
      updateAssistant(conversationId, id, {
        content: answerTextFromPayload(payload),
        citations,
        requestId: payload.request_id,
        backendMessageId: payload.assistant_message_id ?? payload.message_id,
        traceId: payload.safe_trace_id ?? payload.request_id,
        errorClass: payload.error?.class,
        outcome: payload.outcome,
        animateResponse: true,
        stage: finalStage,
      })
      trackAnswerCompleted({
        status: finalStage,
        modelId: typeof payload.meta?.gemini === 'object' && payload.meta.gemini ? String((payload.meta.gemini as Record<string, unknown>).model_id ?? '') : undefined,
        cacheHit: Boolean(payload.meta?.cache_hit),
      })
      setSelectedCitation(payload.status === 'completed' ? citations[0] ?? null : null)
    } finally {
      finishRequest(conversationId, id, requestToken)
    }
  }

  function failAssistant(conversationId: string, id: string, error: string, requestToken?: symbol) {
    if (requestToken && activeRequestToken.current !== requestToken) return
    try {
      updateAssistant(conversationId, id, {
        content: error,
        stage: 'failed',
        errorClass: error,
        citations: [],
      })
    } finally {
      finishRequest(conversationId, id, requestToken)
    }
  }

  function terminalStageFromPayload(payload: AnswerPayload): RequestStage {
    if (payload.stage && TERMINAL_STAGES.has(payload.stage)) return payload.stage
    if (payload.status && TERMINAL_STAGES.has(payload.status as RequestStage)) return payload.status as RequestStage
    return 'completed'
  }

  function stopRequest() {
    const target = activeRequestTarget.current
    cancelActiveRequest()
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
    setSelectedTags((current) => {
      if (current.includes(tag)) {
        return current.filter((item) => item !== tag)
      }
      if (VEHICLE_TAG_VALUES.has(tag)) {
        return [...current.filter((item) => !VEHICLE_TAG_VALUES.has(item)), tag]
      }
      return [...current, tag]
    })
  }

  const ready = session.status === 'ready'
  const canSend = ready && historyReady && composer.trim().length > 0 && !isSending
  const showChatRoute = route.surface === 'chat'
  const sourceAvailable = sourceCitations.length > 0
  const showSourcePanel = showChatRoute && sourceOpen && sourceAvailable

  if (route.surface === 'policy') {
    return (
      <LegalPolicyPage
        section={route.section}
        onSelectSection={(nextSection) => navigate(policyPath(nextSection))}
        onBackToChat={() => navigate(chatPath())}
        onBackHome={() => navigate(homePath())}
      />
    )
  }

  if (route.surface === 'home') {
    return (
      <>
        <AuthSurface
          securityReady={session.status === 'ready' && !isSessionExpired(session)}
          securityControl={
            <div className="home-security" data-status={session.status} aria-live="polite">
              <SessionStatus session={session} />
            </div>
          }
          onStartChat={newChat}
          onOpenPolicy={setPolicyModalSection}
        />
        <LegalPolicyDialog
          section={policyModalSection}
          onSelectSection={setPolicyModalSection}
          onClose={() => setPolicyModalSection(null)}
        />
      </>
    )
  }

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
            historyDisabled={historyDisabled}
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
                historyDisabled={historyDisabled}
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

          {session.status === 'checking' ? (
            <section
              className="session-band"
              data-visible="true"
              data-status={session.status}
              aria-live="polite"
            >
              <SessionStatus session={session} />
            </section>
          ) : null}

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
                  <EmptyState onPick={(text) => sendMessage(text, undefined, { ignoreTags: true })} />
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
                  <div className="quick-tags" data-testid="quick-tags" aria-label="Ngữ cảnh câu hỏi">
                    <div className="tag-group" role="group" aria-label="Loại phương tiện">
                      <span className="tag-group-label">Phương tiện:</span>
                      {VEHICLE_TAGS.map((tag) => {
                        const activeTag = selectedTags.includes(tag.value)
                        return (
                          <button
                            key={tag.value}
                            type="button"
                            data-active={activeTag}
                            aria-pressed={activeTag}
                            onClick={() => toggleTag(tag.value)}
                          >
                            {tag.label}
                          </button>
                        )
                      })}
                    </div>
                    <span className="tag-divider" aria-hidden="true" />
                    <div className="tag-group" role="group" aria-label="Chủ đề tra cứu">
                      <span className="tag-group-label">Chủ đề:</span>
                      {TOPIC_TAGS.map((tag) => {
                        const activeTag = selectedTags.includes(tag.value)
                        return (
                          <button
                            key={tag.value}
                            type="button"
                            data-active={activeTag}
                            aria-pressed={activeTag}
                            onClick={() => toggleTag(tag.value)}
                          >
                            {tag.label}
                          </button>
                        )
                      })}
                    </div>
                    {selectedTags.length ? (
                      <button type="button" className="clear-tags" onClick={() => setSelectedTags([])}>
                        Xóa chọn ({selectedTags.length})
                      </button>
                    ) : null}
                  </div>
                  <Composer
                    value={composer}
                    ready={ready && historyReady}
                    isSending={isSending}
                    canSend={canSend}
                    onChange={setComposer}
                    onSubmit={() => void sendMessage()}
                    onStop={stopRequest}
                  />
                  <LegalFooterBar onOpenPolicy={setPolicyModalSection} />
                </>
              ) : null}
            </AssistantThreadRoot>

            <aside className="source-panel" data-testid="source-panel" data-open={sourceOpen} aria-label="Nguồn và trích dẫn">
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
      <LegalPolicyDialog
        section={policyModalSection}
        onSelectSection={setPolicyModalSection}
        onClose={() => setPolicyModalSection(null)}
      />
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
  historyDisabled = false,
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
  historyDisabled?: boolean
  search: string
  setSearch: (value: string) => void
  renamingId: string | null
  setRenamingId: (id: string | null) => void
  onNew: () => void
  onSelect: (id: string) => void
  onDelete: (id: string) => void
  onRename: (id: string, title: string) => void
}) {
  const showHistory = true

  return (
    <div className="sidebar-inner">
      <div className="brand-block">
        <span className="brand-mark" aria-hidden="true" />
        <div>
          <strong>Hỏi Đáp GTĐB</strong>
        </div>
      </div>
      <div className="sidebar-menu">
        <button type="button" className="new-chat" onClick={onNew}>
          <SquarePen size={18} />
          Đoạn chat mới
        </button>
        {historyDisabled ? (
          <p className="sidebar-history-note" data-testid="sidebar-history-note">
            Phiên khách: hội thoại hiện tại chỉ lưu tạm trên trình duyệt này.
          </p>
        ) : null}
        {showHistory ? (
          <label className="search-box">
            <Search size={16} />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Tìm hội thoại" />
          </label>
        ) : null}
        <div className="thread-list" data-history-visible={showHistory}>
          {showHistory ? conversations.map((conversation) => (
            <div
              key={conversation.id}
              className="thread-row"
              data-active={conversation.id === activeId}
            >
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
          )) : null}
        </div>
      </div>
    </div>
  )
}

function SessionStatus({ session }: { session: SessionState }) {
  if (session.status === 'checking') {
    return (
      <div className="security-status" data-state="checking">
        <span>Đang chuẩn bị phiên bảo mật...</span>
      </div>
    )
  }
  if (session.status === 'ready') {
    return (
      <div className="security-status" data-state="ready">
        <Check size={16} />
        <span>{session.mock ? 'Chế độ thử nghiệm đã sẵn sàng' : 'Phiên bảo mật đã sẵn sàng'}</span>
      </div>
    )
  }
  return null
}

export default App
