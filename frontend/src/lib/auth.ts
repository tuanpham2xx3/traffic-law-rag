import { createClient, type Session } from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL ?? ''
const publishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ?? ''

export const authConfigured = Boolean(url && publishableKey)

const client = authConfigured
  ? createClient(url, publishableKey, {
      auth: {
        flowType: 'pkce',
        persistSession: true,
        storage: window.sessionStorage,
        autoRefreshToken: true,
        detectSessionInUrl: true,
      },
    })
  : null

let sessionProbe: Promise<Session | null> | null = null

export async function currentAuthSession(): Promise<Session | null> {
  if (!client) return null
  const { data, error } = await client.auth.getSession()
  if (error) throw error
  return data.session
}

export async function refreshAuthSession(): Promise<Session | null> {
  if (!client) return null
  sessionProbe ??= currentAuthSession().finally(() => {
    sessionProbe = null
  })
  return sessionProbe
}

export function onAuthSessionChange(callback: (session: Session | null) => void): () => void {
  if (!client) return () => undefined
  const { data } = client.auth.onAuthStateChange((_event, session) => callback(session))
  return () => data.subscription.unsubscribe()
}

export async function signInWithGoogle(): Promise<void> {
  if (!client) throw new Error('Supabase Auth is not configured')
  const { error } = await client.auth.signInWithOAuth({
    provider: 'google',
    options: { redirectTo: window.location.origin },
  })
  if (error) throw error
}

export async function signOut(): Promise<void> {
  if (!client) return
  const { error } = await client.auth.signOut()
  if (error) throw error
}
