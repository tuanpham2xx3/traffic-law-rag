import type { Conversation } from '../types'

const TAB_ID_KEY = 'traffic-rag:demo:tab-id'
const CONVERSATIONS_KEY = 'traffic-rag:demo:conversations:v1'
export const DEMO_HISTORY_TTL_MS = 7 * 24 * 60 * 60 * 1000

type StoredConversations = {
  expiresAt: number
  conversations: Conversation[]
}

function opaqueId(): string {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID()
  const bytes = new Uint8Array(16)
  globalThis.crypto.getRandomValues(bytes)
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = [...bytes].map((value) => value.toString(16).padStart(2, '0'))
  return `${hex.slice(0, 4).join('')}-${hex.slice(4, 6).join('')}-${hex.slice(6, 8).join('')}-${hex.slice(8, 10).join('')}-${hex.slice(10).join('')}`
}

export function getOrCreateTabId(storage: Storage = window.sessionStorage): string {
  const current = storage.getItem(TAB_ID_KEY)?.trim()
  if (current) return current
  const created = opaqueId()
  storage.setItem(TAB_ID_KEY, created)
  return created
}

export function createGuestConversationId(): string {
  return opaqueId()
}

export function loadGuestConversations(
  storage: Storage = window.sessionStorage,
  now = Date.now(),
): Conversation[] {
  try {
    const raw = storage.getItem(CONVERSATIONS_KEY)
    if (!raw) return []
    const stored = JSON.parse(raw) as StoredConversations
    if (!Number.isFinite(stored.expiresAt) || stored.expiresAt <= now || !Array.isArray(stored.conversations)) {
      storage.removeItem(CONVERSATIONS_KEY)
      return []
    }
    return stored.conversations.filter(isConversation)
  } catch {
    storage.removeItem(CONVERSATIONS_KEY)
    return []
  }
}

export function saveGuestConversations(
  conversations: Conversation[],
  storage: Storage = window.sessionStorage,
  now = Date.now(),
): void {
  // The encrypted backend is the source of truth for message content. Browser
  // storage keeps only lightweight routing metadata for this tab.
  const metadataOnly = conversations.map((conversation) => ({ ...conversation, messages: [] }))
  const value: StoredConversations = { expiresAt: now + DEMO_HISTORY_TTL_MS, conversations: metadataOnly }
  storage.setItem(CONVERSATIONS_KEY, JSON.stringify(value))
}

function isConversation(value: unknown): value is Conversation {
  if (!value || typeof value !== 'object') return false
  const item = value as Partial<Conversation>
  return typeof item.id === 'string' && typeof item.title === 'string' && Array.isArray(item.messages)
}
