export type PolicySection = 'disclaimer' | 'privacy' | 'terms'

export type PublicRoute =
  | { surface: 'home' }
  | { surface: 'chat'; conversationId?: string; citationId?: string }
  | { surface: 'policy'; section: PolicySection }
  | { surface: 'not_found'; path: string }

const POLICY_SECTIONS = new Set<string>(['disclaimer', 'privacy', 'terms'])

export const DEFAULT_OPS_HOST = 'opshoidapgiaothong.pqt69.site'

export function parsePublicRoute(pathname: string): PublicRoute {
  const normalized = normalizePath(pathname)
  const segments: string[] = []

  for (const segment of normalized.split('/').filter(Boolean)) {
    const decoded = decodeSegment(segment)
    if (!decoded || decoded.includes('/')) {
      return { surface: 'not_found', path: normalized }
    }
    segments.push(decoded)
  }

  if (segments.length === 0) return { surface: 'home' }
  if (segments.length === 1 && POLICY_SECTIONS.has(segments[0])) {
    return { surface: 'policy', section: segments[0] as PolicySection }
  }
  if (segments.length === 1 && segments[0] === 'chat') return { surface: 'chat' }
  if (segments[0] === 'chat' && segments.length === 2 && segments[1]) {
    return { surface: 'chat', conversationId: segments[1] }
  }

  if (
    segments[0] === 'chat' &&
    segments.length === 4 &&
    segments[1] &&
    segments[2] === 'sources' &&
    segments[3]
  ) {
    return { surface: 'chat', conversationId: segments[1], citationId: segments[3] }
  }

  return { surface: 'not_found', path: normalizePath(pathname) }
}

export function chatPath(conversationId?: string): string {
  return conversationId ? `/chat/${encodeSegment(conversationId)}` : '/chat'
}

export function homePath(): string {
  return '/'
}

export function policyPath(section: PolicySection): string {
  return `/${section}`
}

export function sourcePath(conversationId: string, citationId: string): string {
  return `${chatPath(conversationId)}/sources/${encodeSegment(citationId)}`
}

export function citationViewerPath(citationId: string): string {
  return `/viewer?citation=${encodeURIComponent(citationId)}`
}

export function citationIdFromViewerUrl(location: Pick<Location, 'pathname' | 'search'>): string | null {
  if (normalizePath(location.pathname) !== '/viewer') return null
  const citationId = new URLSearchParams(location.search).get('citation')?.trim()
  return citationId || null
}

export function isOpsSurface(input: { hostname: string; pathname: string; opsHost: string }): boolean {
  return input.hostname === input.opsHost || (isLocalPreviewHost(input.hostname) && isOpsPreviewPath(input.pathname))
}

function normalizePath(pathname: string): string {
  const withoutQuery = parsePathname(pathname)
  if (withoutQuery === '/') return '/'
  return withoutQuery.replace(/\/+$/, '')
}

function parsePathname(input: string): string {
  try {
    return new URL(input, 'https://frontend.local').pathname
  } catch {
    return input.split(/[?#]/, 1)[0] || '/'
  }
}

function isOpsPreviewPath(pathname: string): boolean {
  const normalized = normalizePath(pathname)
  return normalized === '/ops-preview' || normalized.startsWith('/ops-preview/')
}

function isLocalPreviewHost(hostname: string): boolean {
  return hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '[::1]'
}

function encodeSegment(segment: string): string {
  return encodeURIComponent(segment)
}

function decodeSegment(segment: string): string | undefined {
  try {
    return decodeURIComponent(segment)
  } catch {
    return undefined
  }
}
