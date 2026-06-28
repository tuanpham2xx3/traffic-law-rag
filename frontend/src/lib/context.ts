import type { ChatMessage, Role } from '../types'

const MAX_CONTEXT_MESSAGES = 6
const MAX_CONTEXT_CHARS = 4000

export function buildBoundedContext(messages: ChatMessage[]): Array<{ role: Role; content: string }> {
  const selected = messages
    .filter((message) => message.role === 'user' || message.role === 'assistant')
    .slice(-MAX_CONTEXT_MESSAGES)
  const bounded: Array<{ role: Role; content: string }> = []
  let used = 0

  for (const message of selected) {
    const remaining = MAX_CONTEXT_CHARS - used
    if (remaining <= 0) break
    const content = message.content.slice(0, remaining)
    used += content.length
    bounded.push({ role: message.role, content })
  }

  return bounded
}
