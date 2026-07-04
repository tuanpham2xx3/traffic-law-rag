import { afterEach, describe, expect, it, vi } from 'vitest'

const authMocks = vi.hoisted(() => ({
  signInWithOAuth: vi.fn(),
  signOut: vi.fn(),
  getSession: vi.fn(),
  refreshSession: vi.fn(),
  onAuthStateChange: vi.fn(),
  createClient: vi.fn(),
}))

vi.mock('@supabase/supabase-js', () => ({
  createClient: authMocks.createClient,
}))

afterEach(() => {
  vi.unstubAllEnvs()
  vi.resetModules()
  vi.clearAllMocks()
})

function mockSupabaseClient() {
  authMocks.signInWithOAuth.mockResolvedValue({ error: null })
  authMocks.signOut.mockResolvedValue({ error: null })
  authMocks.getSession.mockResolvedValue({ data: { session: null }, error: null })
  authMocks.refreshSession.mockResolvedValue({ data: { session: null }, error: null })
  authMocks.onAuthStateChange.mockReturnValue({
    data: { subscription: { unsubscribe: vi.fn() } },
  })
  authMocks.createClient.mockReturnValue({
    auth: {
      signInWithOAuth: authMocks.signInWithOAuth,
      signOut: authMocks.signOut,
      getSession: authMocks.getSession,
      refreshSession: authMocks.refreshSession,
      onAuthStateChange: authMocks.onAuthStateChange,
    },
  })
}

describe('Google-only Supabase auth', () => {
  it('fails closed when Supabase public config is missing', async () => {
    vi.stubEnv('VITE_SUPABASE_URL', '')
    vi.stubEnv('VITE_SUPABASE_PUBLISHABLE_KEY', '')

    const auth = await import('./auth')

    expect(auth.authConfigured).toBe(false)
    await expect(auth.signInWithGoogle()).rejects.toThrow('Supabase Auth is not configured')
    expect(authMocks.createClient).not.toHaveBeenCalled()
  })

  it('starts Google OAuth through Supabase PKCE auth', async () => {
    vi.stubEnv('VITE_SUPABASE_URL', 'https://supabase.example.test')
    vi.stubEnv('VITE_SUPABASE_PUBLISHABLE_KEY', 'publishable-key')
    mockSupabaseClient()

    const auth = await import('./auth')
    await auth.signInWithGoogle()

    expect(auth.authConfigured).toBe(true)
    expect(authMocks.createClient).toHaveBeenCalledWith('https://supabase.example.test', 'publishable-key', {
      auth: expect.objectContaining({
        flowType: 'pkce',
        persistSession: true,
        storage: window.sessionStorage,
        autoRefreshToken: true,
        detectSessionInUrl: true,
      }),
    })
    expect(authMocks.signInWithOAuth).toHaveBeenCalledWith({
      provider: 'google',
      options: { redirectTo: window.location.origin },
    })
  })
})
