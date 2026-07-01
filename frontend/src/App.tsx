import { useEffect, useMemo, useRef, useState } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import * as Tooltip from '@radix-ui/react-tooltip'
import {
  Check,
  Edit3,
  Menu,
  MessageSquarePlus,
  PanelRightOpen,
  Search,
  ShieldCheck,
  Trash2,
  X,
} from 'lucide-react'
import {
  answerTextFromPayload,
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
  userFacingErrorState,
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
import { conversationIdForAsk, isLocalConversationId, makeId, titleFromQuestion } from './lib/ids'
import { AssistantThreadRoot } from './lib/assistantUi'
import { AuthSurface } from './components/AuthSurface'
import { Composer } from './components/Composer'
import { EmptyState } from './components/EmptyState'
import { MessageBubble } from './components/MessageBubble'
import { SourcePanel } from './components/SourcePanel'
import { chatPath, homePath, parsePublicRoute, sourcePath, type PublicRoute } from './lib/routes'
import type {
  AnswerPayload,
  ChatMessage,
  Citation,
  ClarificationAction,
  Conversation,
  FeedbackRating,
  SessionState,
} from './types'

const TURNSTILE_SITE_KEY = import.meta.env.VITE_TURNSTILE_SITE_KEY ?? ''
const DEV_AUTH_BYPASS =
  import.meta.env.MODE === 'development' && import.meta.env.VITE_DEV_AUTH_BYPASS === 'true'

type TurnstileApi = {
  render: (
    element: HTMLElement,
    options: { sitekey: string; action: string; callback: (token: string) => void },
  ) => string
  remove: (widgetId: string) => void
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
  const [route, setRoute] = useState<PublicRoute>(() => parsePublicRoute(window.location.pathname))
  const [authReady, setAuthReady] = useState(false)
  const [authenticated, setAuthenticated] = useState(false)
  const [authRevision, setAuthRevision] = useState(0)
  const [session, setSession] = useState<SessionState>({ status: 'checking' })
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<string>('')
  const [search, setSearch] = useState('')
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sourceOpen, setSourceOpen] = useState(false)
  const [sourceDrawerOpen, setSourceDrawerOpen] = useState(false)
  const [isSending, setIsSending] = useState(false)
  const [composer, setComposer] = useState('')
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [operationError, setOperationError] = useState('')
  const [analyticsConsent, setAnalyticsConsentState] = useState(() => getAnalyticsConsent())
  const activeRequestCleanup = useRef<(() => void) | null>(null)
  const activeRequestTarget = useRef<{ conversationId: string; messageId: string } | null>(null)
  const authRevisionRef = useRef(0)
  const requestInFlight = useRef(false)
  const timelineRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    void createSession().then(setSession)
    if (DEV_AUTH_BYPASS) {
      setSupabaseAccessToken('dev-auth-bypass')
      setAuthenticated(true)
      authRevisionRef.current += 1
      setAuthRevision(authRevisionRef.current)
      setAuthReady(true)
      return
    }
    const applyAuth = (authSession: Awaited<ReturnType<typeof currentAuthSession>>) => {
      setSupabaseAccessToken(authSession?.access_token ?? null)
      setAuthenticated(Boolean(authSession))
      authRevisionRef.current += 1
      setAuthRevision(authRevisionRef.current)
      setAuthReady(true)
    }
    void currentAuthSession().then(applyAuth).catch(() => applyAuth(null))
    return onAuthSessionChange(applyAuth)
  }, [])

  useEffect(() => {
    if (!authReady) return
    let cancelled = false
    if (!authenticated) {
      setConversations([])
      setActiveId('')
      return () => {
        cancelled = true
      }
    }
    void loadConversations()
      .then((stored) => {
        if (cancelled) return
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
        setOperationError(`Chua tai duoc lich su hoi thoai: ${recovery.message}`)
        if (recovery.requiresSessionRecovery) setSession({ status: 'missing', message: recovery.message })
      })
    return () => {
      cancelled = true
    }
  }, [authReady, authenticated, authRevision])

  useEffect(() => {
    if (session.status !== 'ready' || session.mock) return
    const delay = Math.max(0, session.expiresAt * 1000 - Date.now() - 30000)
    const timer = window.setTimeout(() => {
      setSession({
        status: 'missing',
        message: 'Phien bao mat da het han. Xac minh lai truoc khi dang nhap hoac gui cau hoi.',
      })
    }, delay)
    return () => window.clearTimeout(timer)
  }, [session])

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
    if (!authReady) return
    if (!authenticated && (route.surface === 'chat' || route.surface === 'history')) {
      setOperationError('')
      navigate(homePath(), { replace: true })
      return
    }
    if (authenticated && route.surface === 'history') {
      navigate(chatPath(), { replace: true })
      return
    }
    if (authenticated && (route.surface === 'home' || route.surface === 'login')) {
      navigate(chatPath(), { replace: true })
    }
  }, [authReady, authenticated, route])

  useEffect(() => {
    timelineRef.current?.scrollTo({ top: timelineRef.current.scrollHeight, behavior: 'smooth' })
  }, [active?.messages.length, latestAssistant?.content, latestAssistant?.stage])

  useEffect(() => {
    if (route.surface !== 'chat' || !route.conversationId || conversations.length === 0) return
    const routed = conversations.find((conversation) => conversation.id === route.conversationId)
    if (!routed) {
      setOperationError(
        authenticated
          ? 'Khong tim thay hoi thoai nay trong lich su tai khoan.'
          : 'Dang nhap bang Google de vao chat va mo lich su hoi thoai nay.',
      )
      return
    }
    setOperationError('')
    if (activeId !== routed.id) setActiveId(routed.id)
    if (!hasAuthenticatedUser() || routed.messages.length > 0 || isLocalConversationId(routed.id)) return
    void loadConversationMessages(routed.id)
      .then((messages) => {
        setConversations((current) =>
          current.map((conversation) => (conversation.id === routed.id ? { ...conversation, messages } : conversation)),
        )
      })
      .catch((error) => {
        setOperationError(`Chua tai duoc lich su hoi thoai: ${userFacingError(error)}`)
      })
  }, [route, conversations, activeId, authenticated])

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

  async function handleSignOut() {
    setOperationError('')
    try {
      await signOut()
    } catch (error) {
      setOperationError(`Chua dang xuat duoc: ${userFacingError(error)}`)
      return
    }
    activeRequestCleanup.current?.()
    activeRequestCleanup.current = null
    activeRequestTarget.current = null
    requestInFlight.current = false
    setIsSending(false)
    setSupabaseAccessToken(null)
    setAuthenticated(false)
    setConversations([])
    setActiveId('')
    setSearch('')
    setSelectedCitation(null)
    setRenamingId(null)
    setSidebarOpen(false)
    navigate(homePath(), { replace: true })
  }

  async function removeChat(id: string) {
    setOperationError('')
    const serverBacked = !isLocalConversationId(id)
    if (serverBacked && session.status !== 'ready') {
      setOperationError('Can xac minh lai phien bao mat truoc khi xoa hoi thoai.')
      return
    }
    try {
      if (hasAuthenticatedUser() && serverBacked && session.status === 'ready') {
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
    const serverBacked = !isLocalConversationId(id)
    if (serverBacked && session.status !== 'ready') {
      setOperationError('Can xac minh lai phien bao mat truoc khi doi ten hoi thoai.')
      return
    }
    try {
      if (hasAuthenticatedUser() && serverBacked && session.status === 'ready') {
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
    navigate(isLocalConversationId(id) ? chatPath() : chatPath(id))
    const selected = conversations.find((item) => item.id === id)
    if (!hasAuthenticatedUser() || !selected || selected.messages.length > 0 || isLocalConversationId(id)) return
    const revision = authRevisionRef.current
    try {
      const messages = await loadConversationMessages(id)
      if (revision !== authRevisionRef.current) return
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
    const serverConversationId = active ? conversationIdForAsk(active.id) : undefined
    if (serverConversationId) navigate(sourcePath(serverConversationId, citation.id))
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
      const accepted = await ask(session, {
        conversationId: conversationIdForAsk(active.id),
        idempotencyKey: userMessage.id,
        message,
        clarificationId: clarification?.id,
        clarificationAction: clarification?.action,
      })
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
        if (pollingStarted) return
        pollingStarted = true
        updateAssistant(resolvedConversationId, assistantMessage.id, {
          errorClass: 'Ket noi truc tiep bi gian doan. Dang tiep tuc cho ket qua.',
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
          onCompleted: (payload) => completeAssistant(resolvedConversationId, assistantMessage.id, payload),
          onError: startPolling,
        })
      } catch (error) {
        cleanup = () => undefined
        startPolling(error instanceof Error ? error.message : 'Khong mo duoc ket noi truc tiep.')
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
      if (recovery.preserveComposer) setComposer(message)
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
      finishRequest(conversationId, id)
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

  function stopRequest() {
    const target = activeRequestTarget.current
    activeRequestCleanup.current?.()
    activeRequestCleanup.current = null
    activeRequestTarget.current = null
    requestInFlight.current = false
    setIsSending(false)
    if (target) {
      updateAssistant(target.conversationId, target.messageId, {
        content: 'Da dung cho ket qua tren thiet bi nay.',
        stage: 'failed',
        errorClass: 'local subscription cancelled',
      })
    }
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
    if (!message.clarification || message.clarificationHandled || requestInFlight.current) return
    void sendMessage(text, {
      id: message.clarification.clarification_id,
      action,
      sourceMessageId: message.id,
    })
  }

  const ready = session.status === 'ready'
  const canSend = ready && composer.trim().length > 0 && !isSending
  const showChatRoute = route.surface === 'chat'
  const sourceAvailable = sourceCitations.length > 0
  const showSourcePanel = showChatRoute && sourceOpen && sourceAvailable

  if (!authReady) return <div className="session-band">Dang kiem tra dang nhap...</div>
  if (route.surface === 'home' || route.surface === 'login') {
    return (
      <AuthSurface
        configured={authConfigured}
        authenticated={authenticated}
        securityReady={session.status === 'ready' && !isSessionExpired(session)}
        securityControl={
          <div className="home-security" data-status={session.status} aria-live="polite">
            <SessionStatus session={session} onRetry={refreshSession} />
            <TurnstileChallenge
              session={session}
              onToken={(token) => {
                setSession({ status: 'checking' })
                void createSession(token).then(setSession)
              }}
            />
          </div>
        }
        showBack={route.surface === 'login'}
        onGoogleLogin={signInWithGoogle}
        onBackToHome={() => navigate(homePath())}
      />
    )
  }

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
            authEntryVisible={true}
            onLogin={() => navigate(homePath())}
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
                authEntryVisible={true}
                onLogin={() => {
                  navigate(homePath())
                  setSidebarOpen(false)
                }}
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
            <div className="top-actions">
              {authenticated ? (
                <button type="button" className="sign-out-button" onClick={() => void handleSignOut()}>
                  Dang xuat
                </button>
              ) : null}
              {!authenticated && authConfigured ? (
                <button type="button" className="sign-out-button" onClick={() => navigate(homePath())}>
                  Dang nhap
                </button>
              ) : null}
              <IconButton label="Mo danh sach" onClick={() => setSidebarOpen(true)} className="mobile-only">
                <Menu size={18} />
              </IconButton>
              <IconButton
                label={sourceAvailable ? (sourceOpen ? 'An nguon' : 'Mo nguon') : 'Chua co nguon'}
                className={sourceAvailable ? 'source-action' : ''}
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
              </IconButton>
            </div>
          </div>

          {operationError ? <div className="operation-error" role="alert">{operationError}</div> : null}

          <section
            className="session-band"
            data-visible={session.status !== 'ready'}
            data-status={session.status}
            aria-live="polite"
          >
            <SessionStatus session={session} onRetry={refreshSession} />
            <TurnstileChallenge
              session={session}
              onToken={(token) => {
                setSession({ status: 'checking' })
                void createSession(token).then(setSession)
              }}
            />
          </section>

          <div className="chat-grid" data-source-open={showSourcePanel}>
            <AssistantThreadRoot className="thread-panel">
              <div ref={timelineRef} className="timeline" aria-label="Noi dung hoi thoai">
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
                    Thong tin chi de tham khao. Luon doi chieu van ban chinh thuc va ngay hieu luc truoc khi ap dung.
                  </p>
                </>
              ) : null}
            </AssistantThreadRoot>

            <aside className="source-panel" data-open={sourceOpen} aria-label="Nguon va trich dan">
              <SourcePanel citations={sourceCitations} selected={sourceSelection} onSelect={selectCitation} />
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

function RouteFallback({ path, onBackToChat }: { path: string; onBackToChat: () => void }) {
  return (
    <section className="empty-state" aria-labelledby="route-fallback-title">
      <p className="eyebrow">Duong dan khong ho tro</p>
      <h2 id="route-fallback-title">Khong tim thay man hinh nay.</h2>
      <p>Duong dan {path} khong thuoc public chat workspace. Quay lai chat de tiep tuc hoi dap.</p>
      <div className="sample-grid">
        <button type="button" onClick={onBackToChat}>
          Quay lai chat
        </button>
      </div>
    </section>
  )
}

function AuthHistoryPrompt() {
  return (
    <section className="history-auth-prompt" aria-labelledby="history-auth-title">
      <div>
        <p className="eyebrow">Lich su tai khoan</p>
        <h2 id="history-auth-title">Dang nhap de mo lich su</h2>
        <p>Dang nhap de vao chat va tai lich su theo tai khoan tren server.</p>
      </div>
    </section>
  )
}

function TurnstileChallenge({ session, onToken }: { session: SessionState; onToken: (token: string) => void }) {
  const ref = useRef<HTMLDivElement | null>(null)
  const rendered = useRef(false)
  const widgetId = useRef<string | null>(null)
  const onTokenRef = useRef(onToken)
  onTokenRef.current = onToken

  useEffect(() => {
    if (session.status !== 'missing') {
      rendered.current = false
      return
    }
    if (!TURNSTILE_SITE_KEY || rendered.current || !ref.current) return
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

    let disposed = false
    void ensureScript().then(() => {
      const api = turnstileApi()
      if (disposed || !api || !ref.current || rendered.current) return
      widgetId.current = api.render(ref.current, {
        sitekey: TURNSTILE_SITE_KEY,
        action: 'chat_session',
        callback: (token) => onTokenRef.current(token),
      })
      rendered.current = true
    })
    return () => {
      disposed = true
      const id = widgetId.current
      widgetId.current = null
      rendered.current = false
      if (!id) return
      try {
        turnstileApi()?.remove(id)
      } catch {
        // The script can discard the widget first during navigation.
      }
    }
  }, [session.status])

  if (session.status !== 'missing' || !TURNSTILE_SITE_KEY) return null
  return <div ref={ref} className="turnstile-slot" aria-label="Turnstile verification" />
}

function turnstileApi(): TurnstileApi | undefined {
  return (window as unknown as { turnstile?: TurnstileApi }).turnstile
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

function historyMode(session: SessionState, authenticated: boolean): string {
  if (session.status === 'ready' && session.mock) return 'Mock local, hoi thoai chi giu trong bo nho tab nay'
  if (authenticated) return 'Lich su server-backed theo tai khoan'
  return 'Hoi thoai hien tai giu tam trong phien nay'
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
  authEntryVisible,
  onLogin,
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
  authEntryVisible: boolean
  onLogin: () => void
}) {
  const showHistory = authenticated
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
      {authAvailable && !authenticated && authEntryVisible ? (
        <>
          <AuthHistoryPrompt />
          <button type="button" className="history-login-link" onClick={onLogin}>
            Dang nhap bang Google
          </button>
        </>
      ) : null}
      {showHistory ? (
        <label className="search-box">
          <Search size={16} />
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Tim hoi thoai" />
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
                aria-label={`Doi ten hoi thoai ${conversation.title}`}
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
        )) : (
          <div className="ephemeral-history-note" aria-label="Chat bi khoa">
            <strong>Chat dang khoa</strong>
            <span>Dang nhap bang Google de bat dau hoi dap.</span>
          </div>
        )}
      </div>
      <div className="foundation-note">
        <ShieldCheck size={16} />
        <span>{historyMode}</span>
      </div>
    </div>
  )
}

function SessionStatus({ session, onRetry }: { session: SessionState; onRetry: () => void }) {
  if (session.status === 'checking') return <span>Dang chuan bi phien bao mat...</span>
  if (session.status === 'ready') {
    return (
      <>
        <Check size={16} />
        <span>{session.mock ? 'Che do thu nghiem da san sang' : 'Phien bao mat da san sang'}</span>
      </>
    )
  }
  if (session.status === 'error') {
    return (
      <>
        <span>{session.message}</span>
        <button type="button" className="inline-action" onClick={onRetry}>
          Xac minh lai phien
        </button>
      </>
    )
  }
  return (
    <>
      <span>{session.message}</span>
      <button type="button" className="inline-action" onClick={onRetry}>
        Xac minh lai phien
      </button>
    </>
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
