# UI/UX Acceptance Checklist

Use this checklist before handing frontend work back to backend/production.

## Product Shape

- [ ] The app opens directly to the chat experience, not a landing page.
- [ ] Light theme only.
- [ ] Desktop layout has sidebar, timeline, composer, and source panel.
- [ ] Mobile layout uses a drawer for conversations.
- [ ] No horizontal overflow at 390px width.
- [ ] No dark/auto theme toggle.

## Conversation

- [ ] New chat works.
- [ ] Rename works and persists.
- [ ] Delete works and persists.
- [ ] Search filters local conversations.
- [ ] Authenticated conversation history loads from server-backed owner-scoped endpoints.
- [ ] Unauthenticated/mock conversations are ephemeral in-memory UI state.
- [ ] Legacy `traffic-rag-chat` IndexedDB is deleted best-effort only.
- [ ] Thread title is deterministic first-question truncation.

## Composer

- [ ] Multiline input works.
- [ ] Enter sends, Shift+Enter inserts newline.
- [ ] Send disabled without session or empty input.
- [ ] Stop/cancel clearly says it is local subscription cancellation unless a
      backend cancel endpoint exists.
- [ ] `/v1/ask` sends only the current user message, idempotency key, optional
      server conversation id, and optional clarification fields.
- [ ] Browser does not build or submit prior-message context.
- [ ] Idempotency key is generated per send action.

## Session and Security

- [ ] Mock mode works without secrets.
- [ ] Real API mode does not send fake Turnstile tokens.
- [ ] Turnstile uses action `chat_session`.
- [ ] `/v1/session` uses credentials.
- [ ] `/v1/ask` sends `X-CSRF-Token`.
- [ ] Supabase auth gate uses only the Google OAuth primary action.
- [ ] Auth gate has no email input, password input, magic-link copy, phone login,
      anonymous login, or custom credential controls.
- [ ] Google OAuth callback/session detection updates authenticated UI state.
- [ ] Sign-out calls Supabase `signOut`.
- [ ] `401`, `403`, `429`, `503`, offline, and SSE disconnect states are visible
      and understandable.

## SSE and Answer Reveal

- [ ] Supports `accepted`.
- [ ] Supports `queued`.
- [ ] Supports `retrieving`.
- [ ] Supports `verifying_sources`.
- [ ] Supports `generating`.
- [ ] Supports `verifying_answer`.
- [ ] Supports `needs_clarification`.
- [ ] Supports `completed`.
- [ ] Supports `refused`.
- [ ] Supports `failed`.
- [ ] No raw Gemini/provider token is displayed before backend verification.
- [ ] Clarification prompts do not show citations, feedback, source verdict, or
      final-answer affordances.
- [ ] Final answer is tied to the originating conversation, even if the user
      switches threads before SSE completes.

## Sources

- [ ] Inline citation markers are visible.
- [ ] Source panel is inspectable.
- [ ] Source title is visible when present.
- [ ] Provision/chunk id is visible.
- [ ] Effective date is visible when present.
- [ ] Verification/source verdict is visible.
- [ ] Safe trace id is visible or otherwise available for support.
- [ ] Missing metadata is handled gracefully.

## Feedback

- [ ] Copy answer works.
- [ ] Retry works.
- [ ] Accept/helpful works.
- [ ] Report/problem works.
- [ ] Feedback failures do not erase the answer.
- [ ] Optional comments are bounded if implemented.
- [ ] Feedback is available only for final assistant answers with backend
      message ids.

## Visual Quality

- [ ] No Vite/React starter graphics or template icons remain.
- [ ] No decorative icon spam.
- [ ] Icons clarify concrete actions or states.
- [ ] One icon family and one stroke weight.
- [ ] Icon-only controls have labels and tooltips.
- [ ] UI reads as legal/trust-first, not generic AI SaaS.
- [ ] Buttons have stable dimensions and readable contrast.
- [ ] Text does not wrap awkwardly inside compact controls.

## Accessibility

- [ ] No nested interactive controls.
- [ ] Keyboard can reach sidebar, composer, source panel, drawer, and actions.
- [ ] Focus state is visible.
- [ ] Rename input has keyboard commit/cancel.
- [ ] Mobile drawer is keyboard usable.
- [ ] Progress/session updates use live-region behavior.
- [ ] Reduced-motion users still get all state information.

## Verification

- [ ] `npm run lint` passes.
- [ ] `npm run test` passes.
- [ ] `npm run build` passes.
- [ ] Browser smoke sends a mock question and receives final answer.
- [ ] Browser smoke confirms citation/source panel.
- [ ] Browser smoke confirms BE-15-compatible clarification prompt flow.
- [ ] Browser smoke confirms Google-only auth gate when Supabase config is set.
- [ ] Browser smoke confirms mobile drawer and no horizontal overflow.
