import { ThreadPrimitive } from '@assistant-ui/react'
import type { ExternalThreadMessage } from '@assistant-ui/react'

export type AssistantUiMessageContract = ExternalThreadMessage
export const AssistantThreadRoot = ThreadPrimitive.Root

export const assistantUiFoundation = {
  package: '@assistant-ui/react',
  role: 'Installed primitive foundation for Thread, Message, Composer, and custom runtime integration.',
  cloudEnabled: false,
  providerSdkInBrowser: false,
} as const
