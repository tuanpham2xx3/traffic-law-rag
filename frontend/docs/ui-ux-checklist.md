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
- [ ] Conversation history persists in IndexedDB.
- [ ] Server raw-history storage is not assumed.
- [ ] Thread title is deterministic first-question truncation.

## Composer

- [ ] Multiline input works.
- [ ] Enter sends, Shift+Enter inserts newline.
- [ ] Send disabled without session or empty input.
- [ ] Stop/cancel clearly says it is local subscription cancellation unless a
      backend cancel endpoint exists.
- [ ] Latest six messages and 4,000 total context characters are enforced.
- [ ] Idempotency key is generated per send action.

## Session and Security

- [ ] Mock mode works without secrets.
- [ ] Real API mode does not send fake Turnstile tokens.
- [ ] Turnstile uses action `chat_session`.
- [ ] `/v1/session` uses credentials.
- [ ] `/v1/ask` sends `X-CSRF-Token`.
- [ ] `401`, `403`, `429`, `503`, offline, and SSE disconnect states are visible
      and understandable.

## SSE and Answer Reveal

- [ ] Supports `accepted`.
- [ ] Supports `queued`.
- [ ] Supports `retrieving`.
- [ ] Supports `verifying_sources`.
- [ ] Supports `generating`.
- [ ] Supports `verifying_answer`.
- [ ] Supports `completed`.
- [ ] Supports `refused`.
- [ ] Supports `failed`.
- [ ] No raw Gemini/provider token is displayed before backend verification.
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
- [ ] Browser smoke confirms mobile drawer and no horizontal overflow.
