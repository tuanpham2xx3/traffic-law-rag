import { describe, expect, it } from 'vitest'
import {
  chatPath,
  citationIdFromViewerUrl,
  citationViewerPath,
  DEFAULT_OPS_HOST,
  isOpsSurface,
  parsePublicRoute,
  policyPath,
  sourcePath,
  type PublicRoute,
} from './routes'

describe('parsePublicRoute', () => {
  it('builds and reads a stable citation viewer URL', () => {
    const id = 'TT-79-2024-BCA::dieu_6::khoan_3::0045'
    const url = new URL(citationViewerPath(id), 'https://pl.tuanpq.com')
    expect(url.pathname).toBe('/viewer')
    expect(citationIdFromViewerUrl(url)).toBe(id)
  })

  it.each([
    ['/', { surface: 'home' }],
    ['/disclaimer', { surface: 'policy', section: 'disclaimer' }],
    ['/privacy', { surface: 'policy', section: 'privacy' }],
    ['/terms', { surface: 'policy', section: 'terms' }],
    ['/chat', { surface: 'chat' }],
    ['/chat/', { surface: 'chat' }],
    ['/chat?utm=ignored#top', { surface: 'chat' }],
    ['https://example.test/chat?utm=ignored#top', { surface: 'chat' }],
  ] as const)('parses %s', (path, expected) => {
    expect(parsePublicRoute(path)).toEqual(expected)
  })

  it('parses server-backed chat and source detail routes', () => {
    expect(parsePublicRoute('/chat/conversation-1')).toEqual({
      surface: 'chat',
      conversationId: 'conversation-1',
    })
    expect(parsePublicRoute('/chat/conversation-1/sources/LAW-1%3A%3Achunk-1')).toEqual({
      surface: 'chat',
      conversationId: 'conversation-1',
      citationId: 'LAW-1::chunk-1',
    })
  })

  it('treats malformed or unsupported public paths as not found', () => {
    for (const path of [
      '/chat//sources/chunk-1',
      '/chat/conversation-1/sources',
      '/chat/conversation-1/sources/',
      '/chat/conversation-1/sources/chunk-1/extra',
      '/chat/conversation-1/extra',
      '/chat/conversation-1%2Fsource',
      '/chat/conversation-1/sources/LAW-1%2Fchunk-1',
      '/chat/%E0%A4%A',
      '/ops/usage',
      '/login',
      '/history',
    ]) {
      expect(parsePublicRoute(path)).toEqual({
        surface: 'not_found',
        path: path.replace(/[?#].*$/, '').replace(/\/+$/, ''),
      })
    }
  })
})

describe('route builders', () => {
  it('builds chat, policy, and source paths with encoded opaque IDs', () => {
    expect(chatPath()).toBe('/chat')
    expect(policyPath('disclaimer')).toBe('/disclaimer')
    expect(policyPath('privacy')).toBe('/privacy')
    expect(policyPath('terms')).toBe('/terms')
    expect(chatPath('conversation 1')).toBe('/chat/conversation%201')
    expect(sourcePath('conversation 1', 'LAW-1::chunk/1')).toBe('/chat/conversation%201/sources/LAW-1%3A%3Achunk%2F1')
  })

  it('round trips every supported route shape', () => {
    const routes: PublicRoute[] = [
    { surface: 'chat' },
      { surface: 'chat', conversationId: 'conversation:1' },
      { surface: 'chat', conversationId: 'conversation:1', citationId: 'LAW 1::dieu 6::0001' },
    ]

    for (const route of routes) {
      const path = route.surface === 'chat' && route.citationId
        ? sourcePath(route.conversationId!, route.citationId)
        : chatPath(route.surface === 'chat' ? route.conversationId : undefined)
      expect(parsePublicRoute(path)).toEqual(route)
    }
  })
})

describe('isOpsSurface', () => {
  it('keeps ops on the configured ops host or explicit dev preview path', () => {
    expect(isOpsSurface({
      hostname: DEFAULT_OPS_HOST,
      pathname: '/',
      opsHost: DEFAULT_OPS_HOST,
    })).toBe(true)
    expect(isOpsSurface({
      hostname: 'localhost',
      pathname: '/ops-preview',
      opsHost: DEFAULT_OPS_HOST,
    })).toBe(true)
    expect(isOpsSurface({
      hostname: 'localhost',
      pathname: '/ops-preview/usage',
      opsHost: DEFAULT_OPS_HOST,
    })).toBe(true)
    expect(isOpsSurface({
      hostname: '127.0.0.1',
      pathname: '/ops-preview/usage',
      opsHost: DEFAULT_OPS_HOST,
    })).toBe(true)
  })

  it('does not treat public /ops routes or similar prefixes as ops preview', () => {
    expect(isOpsSurface({
      hostname: 'hoidapgiaothong.pqt69.site',
      pathname: '/ops/usage',
      opsHost: DEFAULT_OPS_HOST,
    })).toBe(false)
    expect(isOpsSurface({
      hostname: 'localhost',
      pathname: '/ops-previewing',
      opsHost: DEFAULT_OPS_HOST,
    })).toBe(false)
    expect(isOpsSurface({
      hostname: 'hoidapgiaothong.pqt69.site',
      pathname: '/ops-preview',
      opsHost: DEFAULT_OPS_HOST,
    })).toBe(false)
    expect(isOpsSurface({
      hostname: 'traffic-rag.vercel.app',
      pathname: '/ops-preview/usage',
      opsHost: DEFAULT_OPS_HOST,
    })).toBe(false)
  })
})
