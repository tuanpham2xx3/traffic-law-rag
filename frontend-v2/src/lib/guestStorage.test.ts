import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DEMO_HISTORY_TTL_MS, getOrCreateTabId, loadGuestConversations, saveGuestConversations } from './guestStorage'
import type { Conversation } from '../types'

describe('demo guest tab storage', () => {
  beforeEach(() => window.sessionStorage.clear())

  it('uses one opaque id for the lifetime of a tab', () => {
    vi.spyOn(globalThis.crypto, 'randomUUID').mockReturnValue('9d8db0c0-f536-4651-9247-e27d81f190ba')
    expect(getOrCreateTabId()).toBe('9d8db0c0-f536-4651-9247-e27d81f190ba')
    expect(getOrCreateTabId()).toBe('9d8db0c0-f536-4651-9247-e27d81f190ba')
  })

  it('restores conversations before the seven-day TTL', () => {
    const conversations: Conversation[] = [{
      id: 'conversation-1',
      title: 'Test',
      createdAt: 10,
      updatedAt: 20,
      messages: [{ id: 'message-1', role: 'user', content: 'Không lưu nội dung này', createdAt: 15 }],
    }]
    saveGuestConversations(conversations, window.sessionStorage, 1_000)
    expect(loadGuestConversations(window.sessionStorage, 1_000 + DEMO_HISTORY_TTL_MS - 1)).toEqual([
      { ...conversations[0], messages: [] },
    ])
  })

  it('deletes expired or malformed state', () => {
    const conversations: Conversation[] = [{
      id: 'conversation-1', title: 'Test', createdAt: 10, updatedAt: 20, messages: [],
    }]
    saveGuestConversations(conversations, window.sessionStorage, 1_000)
    expect(loadGuestConversations(window.sessionStorage, 1_000 + DEMO_HISTORY_TTL_MS)).toEqual([])
    window.sessionStorage.setItem('traffic-rag:demo:conversations:v1', '{bad json')
    expect(loadGuestConversations()).toEqual([])
  })
})
