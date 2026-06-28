import { describe, expect, it } from 'vitest'
import { buildBoundedContext } from './context'
import type { ChatMessage } from '../types'

function message(index: number, content = `message-${index}`): ChatMessage {
  return {
    id: `m-${index}`,
    role: index % 2 === 0 ? 'assistant' : 'user',
    content,
    createdAt: index,
  }
}

describe('buildBoundedContext', () => {
  it('keeps only the latest six messages', () => {
    const result = buildBoundedContext(Array.from({ length: 9 }, (_, index) => message(index)))
    expect(result).toHaveLength(6)
    expect(result[0].content).toBe('message-3')
  })

  it('caps total context content at 4000 characters', () => {
    const result = buildBoundedContext([message(1, 'a'.repeat(4500))])
    expect(result[0].content).toHaveLength(4000)
  })
})
