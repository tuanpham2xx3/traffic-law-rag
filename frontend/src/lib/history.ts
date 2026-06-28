import { openDB, type DBSchema } from 'idb'
import type { Conversation } from '../types'

const DB_NAME = 'traffic-rag-chat'
const STORE_NAME = 'conversations'

interface TrafficRagDb extends DBSchema {
  conversations: {
    key: string
    value: Conversation
    indexes: { 'by-updated': number }
  }
}

async function database() {
  return openDB<TrafficRagDb>(DB_NAME, 1, {
    upgrade(db) {
      const store = db.createObjectStore(STORE_NAME, { keyPath: 'id' })
      store.createIndex('by-updated', 'updatedAt')
    },
  })
}

export async function loadConversations(): Promise<Conversation[]> {
  const db = await database()
  const rows = await db.getAllFromIndex(STORE_NAME, 'by-updated')
  return rows.sort((a, b) => b.updatedAt - a.updatedAt)
}

export async function saveConversation(conversation: Conversation): Promise<void> {
  const db = await database()
  await db.put(STORE_NAME, conversation)
}

export async function deleteConversation(id: string): Promise<void> {
  const db = await database()
  await db.delete(STORE_NAME, id)
}

export async function clearConversations(): Promise<void> {
  const db = await database()
  await db.clear(STORE_NAME)
}
