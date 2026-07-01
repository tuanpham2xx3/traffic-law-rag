import { describe, expect, it } from 'vitest'
import { conversationIdForAsk, titleFromQuestion } from './ids'

describe('conversationIdForAsk', () => {
  it('omits local thread IDs before the backend creates a conversation', () => {
    expect(conversationIdForAsk('thread-abc123')).toBeUndefined()
    expect(conversationIdForAsk('thread_abc123')).toBeUndefined()
  })

  it('keeps server-backed conversation IDs for follow-up asks', () => {
    expect(conversationIdForAsk('conversation-1')).toBe('conversation-1')
    expect(conversationIdForAsk('550e8400-e29b-41d4-a716-446655440000')).toBe('550e8400-e29b-41d4-a716-446655440000')
  })
})

describe('titleFromQuestion', () => {
  it('keeps new empty chats local and untitled until a user question exists', () => {
    expect(titleFromQuestion('   ')).toBe('Cuộc trò chuyện mới')
  })
})
