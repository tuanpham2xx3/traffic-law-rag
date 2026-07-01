export function makeId(prefix: string): string {
  const random = globalThis.crypto?.randomUUID?.() ?? Math.random().toString(36).slice(2)
  return `${prefix}_${random}`
}

export function titleFromQuestion(question: string): string {
  const normalized = question.replace(/\s+/g, ' ').trim()
  if (!normalized) return 'Cuoc tro chuyen moi'
  return normalized.length > 54 ? `${normalized.slice(0, 51).trim()}...` : normalized
}

export function conversationIdForAsk(conversationId: string): string | undefined {
  return /^thread[-_]/.test(conversationId) ? undefined : conversationId
}

export function isLocalConversationId(conversationId: string): boolean {
  return /^thread[-_]/.test(conversationId)
}
