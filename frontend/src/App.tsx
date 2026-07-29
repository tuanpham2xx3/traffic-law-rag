import { useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties, PointerEvent as ReactPointerEvent } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import * as Tooltip from '@radix-ui/react-tooltip'
import {
  Check,
  ChevronRight,
  Edit3,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  SquarePen,
  PanelRightOpen,
  Search,
  Settings,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react'
import {
  ApiRequestError,
  answerTextFromPayload,
  ask,
  createCheckout,
  createSession,
  clearConversations,
  deleteConversation,
  loadAccountPlan,
  loadPlanCatalog,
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
  validatePromotion,
  userFacingError,
  userFacingErrorState,
} from './lib/api'
import type { AccountPlan, CommercialPlan, PromotionValidationResult } from './lib/api'
import { authConfigured, currentAuthSession, onAuthSessionChange, refreshAuthSession, signInWithGoogle, signOut } from './lib/auth'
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
import { PUBLIC_DEMO } from './lib/runtimeMode'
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

const TURNSTILE_SITE_KEY = import.meta.env.VITE_TURNSTILE_SITE_KEY ?? ''
const DEV_AUTH_BYPASS =
  import.meta.env.MODE === 'development' && import.meta.env.VITE_DEV_AUTH_BYPASS === 'true'
const TERMINAL_STAGES = new Set<RequestStage>(['completed', 'refused', 'failed', 'expired', 'cancelled', 'rejected'])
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

type TurnstileApi = {
  render: (
    element: HTMLElement,
    options: {
      sitekey: string
      action: string
      callback: (token: string) => void
      language: string
      size: 'flexible'
    },
  ) => string
  remove: (widgetId: string) => void
}

type AccountSummary = {
  name: string
  plan: string
  initials: string
  avatarUrl?: string
}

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

function accountFromSession(authSession: NonNullable<Awaited<ReturnType<typeof currentAuthSession>>>): AccountSummary {
  const user = authSession.user as typeof authSession.user | undefined
  const metadata = (user?.user_metadata ?? {}) as Record<string, unknown>
  const rawName =
    typeof metadata.full_name === 'string' ? metadata.full_name :
    typeof metadata.name === 'string' ? metadata.name :
    typeof user?.email === 'string' ? user.email.split('@')[0] :
    'GptPlus'
  const name = rawName.trim() || 'GptPlus'
  const avatarUrl =
    typeof metadata.avatar_url === 'string' ? metadata.avatar_url :
    typeof metadata.picture === 'string' ? metadata.picture :
    undefined
  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase() || 'GP'

  return {
    name,
    plan: 'Free',
    initials,
    avatarUrl,
  }
}

function planDisplayName(planCode: string | undefined, plans: CommercialPlan[]): string {
  if (!planCode) return 'Free'
  const plan = plans.find((item) => item.code === planCode)
  return plan?.display_name ?? planCode.charAt(0).toUpperCase() + planCode.slice(1)
}

function includedPlanFeatures(plan: CommercialPlan): string[] {
  const featureItems = plan.feature_items
    ?.filter((item) => item.included)
    .sort((left, right) => left.sort_order - right.sort_order)
    .map((item) => item.label)
  return featureItems?.length ? featureItems : plan.features
}

function App() {
  const [route, setRoute] = useState<PublicRoute>(() => parsePublicRoute(window.location.pathname))
  const [authReady, setAuthReady] = useState(false)
  const [authenticated, setAuthenticated] = useState(false)
  const [account, setAccount] = useState<AccountSummary | null>(null)
  const [authRevision, setAuthRevision] = useState(0)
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
  const [upgradeDialogOpen, setUpgradeDialogOpen] = useState(false)
  const [planCatalog, setPlanCatalog] = useState<CommercialPlan[]>([])
  const [planCatalogLoadedAt, setPlanCatalogLoadedAt] = useState(0)
  const [accountPlan, setAccountPlan] = useState<AccountPlan | null>(null)
  const [isSending, setIsSending] = useState(false)
  const [composer, setComposer] = useState('')
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [operationError, setOperationError] = useState('')
  const [selectedTags, setSelectedTags] = useState<string[]>([])
  const [analyticsConsent, setAnalyticsConsentState] = useState(() => getAnalyticsConsent())
  const activeRequestCleanup = useRef<(() => void) | null>(null)
  const activeRequestTarget = useRef<{ conversationId: string; messageId: string } | null>(null)
  const authRevisionRef = useRef(0)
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
    void createSession().then(setSession)
    if (PUBLIC_DEMO) {
      setSupabaseAccessToken(null)
      setAuthenticated(false)
      setAccount(null)
      setAuthReady(true)
      return
    }
    if (DEV_AUTH_BYPASS) {
      setSupabaseAccessToken('dev-auth-bypass')
      setAuthenticated(true)
      setAccount({ name: 'GptPlus', plan: 'Free', initials: 'GP' })
      authRevisionRef.current += 1
      setAuthRevision(authRevisionRef.current)
      setAuthReady(true)
      return
    }
    const applyAuth = (authSession: Awaited<ReturnType<typeof currentAuthSession>>) => {
      setSupabaseAccessToken(authSession?.access_token ?? null)
      setAuthenticated(Boolean(authSession))
      setAccount(authSession ? accountFromSession(authSession) : null)
      authRevisionRef.current += 1
      setAuthRevision(authRevisionRef.current)
      setAuthReady(true)
    }
    void currentAuthSession().then(applyAuth).catch(() => applyAuth(null))
    return onAuthSessionChange(applyAuth)
  }, [])

  function clearAuthenticatedSession(): void {
    setSupabaseAccessToken(null)
    setAuthenticated(false)
    setAccount(null)
    setAccountPlan(null)
    setConversations([])
    setActiveId('')
  }

  async function refreshAuthForServerRead(): Promise<boolean> {
    try {
      const authSession = await refreshAuthSession()
      setSupabaseAccessToken(authSession?.access_token ?? null)
      setAuthenticated(Boolean(authSession))
      setAccount(authSession ? accountFromSession(authSession) : null)
      return Boolean(authSession)
    } catch {
      clearAuthenticatedSession()
      return false
    }
  }

  useEffect(() => {
    if (PUBLIC_DEMO) return
    let cancelled = false
    void loadPlanCatalog()
      .then((catalog) => {
        if (cancelled) return
        setPlanCatalog([...catalog.plans].sort((left, right) => left.sort_order - right.sort_order))
        setPlanCatalogLoadedAt(Date.now())
      })
      .catch(() => {
        if (!cancelled) setPlanCatalog([])
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (PUBLIC_DEMO) return
    if (!upgradeDialogOpen) return
    if (planCatalog.length > 0 && Date.now() - planCatalogLoadedAt < 300000) return
    let cancelled = false
    void loadPlanCatalog()
      .then((catalog) => {
        if (cancelled) return
        setPlanCatalog([...catalog.plans].sort((left, right) => left.sort_order - right.sort_order))
        setPlanCatalogLoadedAt(Date.now())
      })
      .catch(() => {
        if (!cancelled) setPlanCatalog([])
      })
    return () => {
      cancelled = true
    }
  }, [upgradeDialogOpen, planCatalog.length, planCatalogLoadedAt])

  useEffect(() => {
    if (!authReady) return
    if (PUBLIC_DEMO) {
      setAccountPlan(null)
      return
    }
    let cancelled = false
    if (!authenticated) {
      setAccountPlan(null)
      return () => {
        cancelled = true
      }
    }
    void refreshAuthForServerRead()
      .then((ready) => (ready ? loadAccountPlan() : null))
      .then((plan) => {
        if (cancelled || !plan) return
        setAccountPlan(plan)
        setAccount((current) =>
          current ? { ...current, plan: planDisplayName(plan.current_plan_code, planCatalog) } : current,
        )
      })
      .catch((error) => {
        if (cancelled) return
        if (error instanceof ApiRequestError && error.kind === 'authentication_required') {
          clearAuthenticatedSession()
        }
        const recovery = userFacingErrorState(error)
        if (recovery.requiresSessionRecovery) setSession({ status: 'missing', message: recovery.message })
      })
    return () => {
      cancelled = true
    }
  }, [authReady, authenticated, authRevision, planCatalog])

  useEffect(() => {
    if (PUBLIC_DEMO) return
    if (!authReady) return
    let cancelled = false
    if (!authenticated) {
      setConversations([])
      setActiveId('')
      return () => {
        cancelled = true
      }
    }
    void refreshAuthForServerRead()
      .then((ready) => (ready ? loadConversations() : []))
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
        if (error instanceof ApiRequestError && error.kind === 'authentication_required') {
          clearAuthenticatedSession()
        }
        const recovery = userFacingErrorState(error)
        setOperationError(`Chưa tải được lịch sử hội thoại: ${recovery.message}`)
        if (recovery.requiresSessionRecovery) setSession({ status: 'missing', message: recovery.message })
      })
    return () => {
      cancelled = true
    }
  }, [authReady, authenticated, authRevision])

  useEffect(() => {
    if (!PUBLIC_DEMO || !authReady) return
    let cancelled = false
    if (session.status !== 'ready') {
      const first = createConversation()
      setConversations((current) => (current.length > 0 ? current : [first]))
      setActiveId((current) => current || first.id)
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
        setOperationError(`Chưa tải được lịch sử hội thoại: ${recovery.message}`)
        if (recovery.requiresSessionRecovery) setSession({ status: 'missing', message: recovery.message })
      })
    return () => {
      cancelled = true
    }
  }, [authReady, session.status])

  useEffect(() => {
    if (session.status !== 'ready' || session.mock) return
    const delay = Math.max(0, session.expiresAt * 1000 - Date.now() - 30000)
    const timer = window.setTimeout(() => {
      setSession({
        status: 'missing',
        message: 'Phiên bảo mật đã hết hạn. Xác minh lại trước khi đăng nhập hoặc gửi câu hỏi.',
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
    if (PUBLIC_DEMO) {
      if (route.surface !== 'chat' && route.surface !== 'not_found') {
        navigate(chatPath(), { replace: true })
      }
      return
    }
    if (!authenticated && (route.surface === 'chat' || route.surface === 'history')) {
      setOperationError('')
      navigate(homePath(), { replace: true })
      return
    }
    if (authenticated && route.surface === 'history') {
      navigate(chatPath(), { replace: true })
      return
    }
    if (!DEV_AUTH_BYPASS && authenticated && (route.surface === 'home' || route.surface === 'login')) {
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
        authenticated || PUBLIC_DEMO
          ? 'Không tìm thấy hội thoại này trong lịch sử tài khoản.'
          : 'Đăng nhập bằng Google để vào chat và mở lịch sử hội thoại này.',
      )
      return
    }
    setOperationError('')
    if (activeId !== routed.id) setActiveId(routed.id)
    if ((!PUBLIC_DEMO && !hasAuthenticatedUser()) || routed.messages.length > 0 || isLocalConversationId(routed.id)) return
    void loadConversationMessages(routed.id)
      .then((messages) => {
        setConversations((current) =>
          current.map((conversation) => (conversation.id === routed.id ? { ...conversation, messages } : conversation)),
        )
      })
      .catch((error) => {
        setOperationError(`Chưa tải được lịch sử hội thoại: ${userFacingError(error)}`)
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
      setOperationError(`Chưa đăng xuất được: ${userFacingError(error)}`)
      return
    }
    activeRequestCleanup.current?.()
    activeRequestCleanup.current = null
    activeRequestTarget.current = null
    requestInFlight.current = false
    setIsSending(false)
    setSupabaseAccessToken(null)
    setAuthenticated(false)
    setAccount(null)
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
      setOperationError('Cần xác minh lại phiên bảo mật trước khi xóa hội thoại.')
      return
    }
    try {
      if ((PUBLIC_DEMO || hasAuthenticatedUser()) && serverBacked && session.status === 'ready') {
        await deleteConversation(id, session.csrfToken)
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
      setOperationError('Cần xác minh lại phiên bảo mật trước khi đổi tên hội thoại.')
      return
    }
    try {
      if ((PUBLIC_DEMO || hasAuthenticatedUser()) && serverBacked && session.status === 'ready') {
        await renameConversation(id, clean, session.csrfToken)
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
    const selected = conversations.find((item) => item.id === id)
    if ((!PUBLIC_DEMO && !hasAuthenticatedUser()) || !selected || selected.messages.length > 0 || isLocalConversationId(id)) return
    const revision = authRevisionRef.current
    try {
      const messages = await loadConversationMessages(id)
      if (revision !== authRevisionRef.current) return
      updateConversation(id, (conversation) => ({ ...conversation, messages }))
    } catch (error) {
      setOperationError(`Chưa tải được lịch sử hội thoại: ${userFacingError(error)}`)
    }
  }

  function refreshSession() {
    setSession({ status: 'checking' })
    void createSession().then(setSession)
  }

  async function clearDemoHistory() {
    if (!PUBLIC_DEMO || session.status !== 'ready') return
    if (!window.confirm('Xóa toàn bộ lịch sử demo trên thiết bị và mạng hiện tại?')) return
    setOperationError('')
    try {
      await clearConversations(session.csrfToken)
      activeRequestCleanup.current?.()
      activeRequestCleanup.current = null
      requestInFlight.current = false
      setIsSending(false)
      const first = createConversation()
      setConversations([first])
      setActiveId(first.id)
      setSearch('')
      setSession({
        status: 'missing',
        message: 'Lịch sử đã được xóa. Xác minh lại để tạo danh tính demo mới.',
      })
      navigate(chatPath(), { replace: true })
    } catch (error) {
      setOperationError(`Chưa xóa được toàn bộ lịch sử: ${userFacingError(error)}`)
    }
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
    const authenticatedAsk = hasAuthenticatedUser()
    const readySession = !authenticatedAsk && session.status === 'ready' ? session : undefined
    if (!message || !active || (!authenticatedAsk && !readySession) || requestInFlight.current) return
    if (!authenticatedAsk && readySession && isSessionExpired(readySession)) {
      setComposer(message)
      setSession({
        status: 'missing',
        message: 'Phiên đã hết hạn. Xác minh lại phiên bảo mật rồi gửi lại câu hỏi.',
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
      const accepted = await ask(readySession, {
        conversationId: conversationIdForAsk(active.id),
        idempotencyKey: userMessage.id,
        message,
        clientTags: selectedTags,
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
    if (message.stage !== 'completed' || !message.backendMessageId) {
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
    if (!active || !message.backendMessageId) return
    const categories = message.feedbackCategories ?? []
    const comment = message.feedbackComment?.trim()
    if (categories.length === 0 && !comment) return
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

  function toggleTag(tag: string) {
    setSelectedTags((current) =>
      current.includes(tag)
        ? current.filter((item) => item !== tag)
        : [...current, tag],
    )
  }

  const ready = PUBLIC_DEMO ? session.status === 'ready' : authenticated || session.status === 'ready'
  const canSend = ready && composer.trim().length > 0 && !isSending
  const showChatRoute = route.surface === 'chat'
  const sourceAvailable = sourceCitations.length > 0
  const showSourcePanel = showChatRoute && sourceOpen && sourceAvailable

  if (!authReady) return <div className="session-band">Đang kiểm tra đăng nhập...</div>
  if (PUBLIC_DEMO && session.status !== 'ready') {
    return (
      <DemoEntryGate
        session={session}
        onRetry={refreshSession}
        onToken={(token) => {
          setSession({ status: 'checking' })
          void createSession(token).then(setSession)
        }}
      />
    )
  }
  if (!PUBLIC_DEMO && (route.surface === 'home' || route.surface === 'login')) {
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
            authenticated={authenticated}
            demoMode={PUBLIC_DEMO}
            account={account}
            authAvailable={authConfigured}
            authEntryVisible={true}
            onLogin={() => navigate(homePath())}
            onUpgrade={() => setUpgradeDialogOpen(true)}
            onLogout={() => void handleSignOut()}
            onClearAll={() => void clearDemoHistory()}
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
                authenticated={authenticated}
                demoMode={PUBLIC_DEMO}
                account={account}
                authAvailable={authConfigured}
                authEntryVisible={true}
                onLogin={() => {
                  navigate(homePath())
                  setSidebarOpen(false)
                }}
                onUpgrade={() => {
                  setSidebarOpen(false)
                  setUpgradeDialogOpen(true)
                }}
                onLogout={() => void handleSignOut()}
                onClearAll={() => void clearDemoHistory()}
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

          {PUBLIC_DEMO ? (
            <div className="demo-privacy-banner" role="note">
              <strong>Demo công khai</strong>
              <span>Không cần đăng nhập. Lịch sử được mã hóa, gắn với IP và cookie thiết bị, tự xóa sau 7 ngày.</span>
            </div>
          ) : null}

          {!PUBLIC_DEMO && !authenticated ? (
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

          {!PUBLIC_DEMO ? (
            <UpgradePlanDialog
              open={upgradeDialogOpen}
              onOpenChange={setUpgradeDialogOpen}
              plans={planCatalog}
              accountPlan={accountPlan}
              session={session}
            />
          ) : null}
        </main>
      </div>
    </Tooltip.Provider>
  )
}

function UpgradePlanDialog({
  open,
  onOpenChange,
  plans,
  accountPlan,
  session,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  plans: CommercialPlan[]
  accountPlan: AccountPlan | null
  session: SessionState
}) {
  const currentPlanCode = accountPlan?.current_plan_code ?? 'free'
  const [couponCode, setCouponCode] = useState('')
  const [promotionResult, setPromotionResult] = useState<PromotionValidationResult | null>(null)
  const [pendingPlanCode, setPendingPlanCode] = useState<string | null>(null)
  const [checkoutNotice, setCheckoutNotice] = useState('')
  const [checkoutError, setCheckoutError] = useState('')
  const sortedPlans = useMemo(
    () => [...plans].sort((left, right) => left.sort_order - right.sort_order),
    [plans],
  )

  useEffect(() => {
    if (!open) {
      setPromotionResult(null)
      setPendingPlanCode(null)
      setCheckoutNotice('')
      setCheckoutError('')
    }
  }, [open])

  async function startCheckout(plan: CommercialPlan) {
    if (session.status !== 'ready') {
      setCheckoutError('Phiên bảo mật chưa sẵn sàng. Vui lòng thử lại sau ít giây.')
      return
    }
    setPendingPlanCode(plan.code)
    setCheckoutNotice('')
    setCheckoutError('')
    setPromotionResult(null)
    try {
      let promotionId: string | undefined
      const normalizedCoupon = couponCode.trim()
      if (normalizedCoupon) {
        const promotion = await validatePromotion(
          normalizedCoupon,
          plan.code,
          plan.price.billing_interval,
          session.csrfToken,
        )
        setPromotionResult(promotion)
        if (!promotion.valid) {
          setCheckoutError(`Mã ưu đãi không hợp lệ: ${promotion.reason ?? 'không áp dụng được'}.`)
          return
        }
        promotionId = promotion.promotion_id
      }
      const checkout = await createCheckout(
        plan.code,
        plan.price.billing_interval,
        session.csrfToken,
        promotionId,
        makeId('checkout'),
      )
      setCheckoutNotice(checkout.message || 'Yêu cầu nâng cấp đã được ghi nhận.')
    } catch (error) {
      setCheckoutError(userFacingError(error))
    } finally {
      setPendingPlanCode(null)
    }
  }

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="drawer-overlay upgrade-overlay" />
        <Dialog.Content className="upgrade-dialog" aria-describedby="upgrade-dialog-description">
          <div className="upgrade-dialog-header">
            <div>
              <Dialog.Title className="upgrade-dialog-title">Nâng cấp gói</Dialog.Title>
              <Dialog.Description id="upgrade-dialog-description" className="upgrade-dialog-description">
                Chọn gói phù hợp với nhu cầu hỏi đáp và lưu lịch sử của bạn.
              </Dialog.Description>
            </div>
            <Dialog.Close className="upgrade-dialog-close" aria-label="Đóng">
              <X size={18} />
            </Dialog.Close>
          </div>

          <label className="coupon-field">
            <span>Mã ưu đãi</span>
            <input
              value={couponCode}
              onChange={(event) => setCouponCode(event.currentTarget.value)}
              placeholder="Nhập mã nếu có"
              autoComplete="off"
            />
          </label>
          {promotionResult?.valid ? (
            <p className="checkout-status" data-tone="success">
              {promotionResult.display_label ?? 'Mã ưu đãi hợp lệ'}
              {promotionResult.price_after?.display ? ` - còn ${promotionResult.price_after.display}` : ''}
            </p>
          ) : null}
          {checkoutNotice ? <p className="checkout-status" data-tone="success">{checkoutNotice}</p> : null}
          {checkoutError ? <p className="checkout-status" data-tone="error">{checkoutError}</p> : null}

          <div className="plan-grid">
            {sortedPlans.length === 0 ? (
              <p className="checkout-status">Đang tải danh sách gói...</p>
            ) : null}
            {sortedPlans.map((plan) => {
              const current = plan.code === currentPlanCode
              const pending = pendingPlanCode === plan.code
              const badge = current ? 'Gói hiện tại' : plan.badge_label
              return (
              <article key={plan.code} className="plan-card" data-featured={!current}>
                <div className="plan-card-top">
                  <div>
                    <span className="plan-name">{plan.display_name}</span>
                    <span className="plan-price">
                      <strong>{plan.price.display}</strong>
                      <small>{plan.price.display_suffix}</small>
                    </span>
                  </div>
                  {badge ? <span className="plan-badge">{badge}</span> : null}
                </div>
                <p>{plan.description}</p>
                <button
                  type="button"
                  className="plan-action"
                  disabled={current || pending || session.status !== 'ready'}
                  onClick={() => void startCheckout(plan)}
                >
                  {current ? 'Gói hiện tại' : pending ? 'Đang xử lý...' : `Nâng cấp lên ${plan.display_name}`}
                </button>
                <span className="plan-feature-title">{plan.feature_title}</span>
                <ul>
                  {includedPlanFeatures(plan).map((feature) => (
                    <li key={feature}>
                      <Check size={16} />
                      <span>{feature}</span>
                    </li>
                  ))}
                </ul>
              </article>
              )
            })}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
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

function AuthHistoryPrompt() {
  return (
    <section className="history-auth-prompt" aria-labelledby="history-auth-title">
      <div>
        <p className="eyebrow">Lịch sử tài khoản</p>
        <h2 id="history-auth-title">Đăng nhập để mở lịch sử</h2>
        <p>Đăng nhập để vào chat và tải lịch sử theo tài khoản trên máy chủ.</p>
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
        language: 'vi',
        size: 'flexible',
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
  return <div ref={ref} className="turnstile-slot" aria-label="Xác minh Turnstile" />
}

function DemoEntryGate({
  session,
  onRetry,
  onToken,
}: {
  session: SessionState
  onRetry: () => void
  onToken: (token: string) => void
}) {
  return (
    <main className="demo-entry-gate">
      <section className="demo-entry-card" aria-labelledby="demo-entry-title">
        <div className="demo-entry-mark" aria-hidden="true">GT</div>
        <p className="eyebrow">Hỏi Đáp Giao Thông</p>
        <h1 id="demo-entry-title">Xác minh trước khi truy cập</h1>
        <p className="demo-entry-copy">
          Cloudflare đang kiểm tra trình duyệt để bảo vệ bản demo khỏi lưu lượng tự động.
          Không cần đăng nhập.
        </p>
        <div className="demo-entry-security" data-status={session.status} aria-live="polite">
          <SessionStatus session={session} onRetry={onRetry} />
          <TurnstileChallenge session={session} onToken={onToken} />
        </div>
        <p className="demo-entry-footnote">
          Chỉ sau khi xác minh thành công, giao diện chat và lịch sử hội thoại mới được tải.
        </p>
      </section>
    </main>
  )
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
  authenticated,
  demoMode,
  account,
  authAvailable,
  authEntryVisible,
  onLogin,
  onUpgrade,
  onLogout,
  onClearAll,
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
  authenticated: boolean
  demoMode: boolean
  account: AccountSummary | null
  authAvailable: boolean
  authEntryVisible: boolean
  onLogin: () => void
  onUpgrade: () => void
  onLogout: () => void
  onClearAll: () => void
}) {
  const showHistory = authenticated || demoMode
  const [accountMenuOpen, setAccountMenuOpen] = useState(false)
  const accountMenuRef = useRef<HTMLDivElement | null>(null)
  const accountInfo = account ?? { name: 'GptPlus', plan: 'Plus', initials: 'GP' }

  useEffect(() => {
    if (!accountMenuOpen) return
    function closeOnOutsidePointer(event: PointerEvent) {
      const target = event.target
      if (!(target instanceof Node)) return
      if (accountMenuRef.current?.contains(target)) return
      setAccountMenuOpen(false)
    }
    document.addEventListener('pointerdown', closeOnOutsidePointer, true)
    return () => document.removeEventListener('pointerdown', closeOnOutsidePointer, true)
  }, [accountMenuOpen])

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
        {authAvailable && !authenticated && !demoMode && authEntryVisible ? (
          <>
            <AuthHistoryPrompt />
            <button type="button" className="history-login-link" onClick={onLogin}>
              Đăng nhập bằng Google
            </button>
          </>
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
          )) : (
            <div className="ephemeral-history-note" aria-label="Chat bị khóa">
              <strong>Chat đang khóa</strong>
              <span>Đăng nhập bằng Google để bắt đầu hỏi đáp.</span>
            </div>
          )}
        </div>
      </div>
      {demoMode ? (
        <div className="demo-sidebar-actions">
          <p>Lịch sử demo được lưu tối đa 7 ngày.</p>
          <button type="button" className="clear-demo-history" onClick={onClearAll}>
            <Trash2 size={16} />
            Xóa toàn bộ lịch sử
          </button>
        </div>
      ) : null}
      {authenticated ? (
        <div ref={accountMenuRef} className="account-menu" data-open={accountMenuOpen}>
          {accountMenuOpen ? (
            <div className="account-popover" role="menu" aria-label="Tài khoản">
              <button type="button" className="account-menu-profile" role="menuitem" aria-disabled="true">
                <AccountAvatar account={accountInfo} />
                <span className="account-copy">
                  <strong>{accountInfo.name}</strong>
                  <small>{accountInfo.plan}</small>
                </span>
                <ChevronRight size={18} />
              </button>
              <div className="account-menu-separator" />
              <button
                type="button"
                className="account-menu-item"
                role="menuitem"
                onClick={() => {
                  setAccountMenuOpen(false)
                  onUpgrade()
                }}
              >
                <Sparkles size={18} />
                <span>Nâng cấp gói</span>
              </button>
              <button
                type="button"
                className="account-menu-item"
                role="menuitem"
                aria-disabled="true"
              >
                <Settings size={18} />
                <span>Cài đặt</span>
              </button>
              <div className="account-menu-separator" />
              <button
                type="button"
                className="account-menu-item"
                role="menuitem"
                onClick={() => {
                  setAccountMenuOpen(false)
                  onLogout()
                }}
              >
                <LogOut size={18} />
                <span>Đăng xuất</span>
              </button>
            </div>
          ) : null}
          <button
            type="button"
            className="account-trigger"
            aria-haspopup="menu"
            aria-expanded={accountMenuOpen}
            onClick={() => setAccountMenuOpen((open) => !open)}
          >
            <AccountAvatar account={accountInfo} />
            <span className="account-copy">
              <strong>{accountInfo.name}</strong>
              <small>{accountInfo.plan}</small>
            </span>
          </button>
        </div>
      ) : null}
    </div>
  )
}

function AccountAvatar({ account }: { account: AccountSummary }) {
  return (
    <span className="account-avatar">
      {account.avatarUrl ? <img src={account.avatarUrl} alt="" referrerPolicy="no-referrer" /> : account.initials}
    </span>
  )
}

function SessionStatus({ session, onRetry }: { session: SessionState; onRetry: () => void }) {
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
  if (session.status === 'error') {
    return (
      <div className="security-status" data-state="error">
        <span className="security-status-message">{session.message}</span>
        <button type="button" className="inline-action security-retry" onClick={onRetry}>
          Xác minh lại phiên
        </button>
      </div>
    )
  }
  return (
    <div className="security-status" data-state="missing">
      <span className="security-status-message">{session.message}</span>
      <button type="button" className="inline-action security-retry" onClick={onRetry}>
        Xác minh lại phiên
      </button>
    </div>
  )
}

export default App
