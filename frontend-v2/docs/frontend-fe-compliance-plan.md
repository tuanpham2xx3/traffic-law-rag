# Frontend FE Compliance Plan

Status: planning note before implementation.
Updated: 2026-06-30.

This plan tracks frontend-owned work needed to satisfy `docs/frontend-requirements.md`.
Backend labels such as BE-11, BE-12, BE-14, and BE-15 are treated only as backend
contracts that the frontend must comply with. Frontend tasks use FE labels.

## Implementation Status

Implemented on 2026-06-30:

- FE-01 copy audit: mode-aware mock/ephemeral/authenticated history copy is in
  the public UI.
- FE-02 ask adapter: `/v1/ask` supports optional clarification fields while
  keeping the no-browser-context contract.
- FE-03 clarification state model: `needs_clarification` is parsed through
  polling/SSE/mock paths.
- FE-04 clarification UI: choice, free-text, unknown, cancel, and new-question
  actions are available.
- FE-05 top bar: product identity, API mode, auth state, session state, and
  source toggle are present.
- FE-06 error hardening: 400/422 correction copy and composer preservation were
  added.
- FE-07 feedback hardening: controls are gated to completed assistant messages
  with backend message ids.
- FE-08 source rules: citations/source panel are tied to the latest completed
  assistant answer only.
- FE-09 verification: `npm run lint`, `npm run test`, `npm run build`, and
  `npm run test:e2e` pass locally.
- FE-10 docs cleanup: stale IndexedDB/context docs were corrected or superseded.

Additional verification pass:

- `npm run test:e2e:analytics` passes with
  `VITE_GA4_ENABLED=true` and `VITE_GA4_MEASUREMENT_ID=G-ABC123`.
- Read-only sub-agent audit gaps were addressed:
  - malformed `needs_clarification` payloads now fail closed instead of being
    treated as final answers;
  - clarification controls are disabled during follow-up sends and guarded by a
    synchronous in-flight ref;
  - source toggle is inside the top bar;
  - rename/delete/history-load failures surface visible operation errors;
  - clarification e2e now covers choice, free text, unknown, cancel,
    new-question, mobile overflow, and double-click duplicate-send behavior.

New requirement delta on 2026-07-01:

- FE-11 must replace magic-link auth with Google-only Supabase OAuth.
- The unauthenticated auth gate must not render email/password/phone/anonymous
  controls or magic-link copy.
- OAuth must call Supabase `signInWithOAuth({ provider: "google" })` and rely on
  Supabase PKCE/session handling.
- Backend calls still receive only the Supabase Bearer access token.

Implemented on 2026-07-01:

- FE-11 Google-only OAuth replaced the previous magic-link UI and helper.
- Auth helper now calls Supabase `signInWithOAuth({ provider: "google" })`
  while preserving PKCE/session handling.
- Auth gate renders one primary Google login action and no credential inputs.
- Added `src/lib/auth.test.ts` and `e2e/auth-gate-smoke.spec.ts`.
- Verification added:
  - `npm run test:e2e:auth` passes with fake Supabase public config.

## Ground Rules

- Do not name frontend backlog items as BE tasks.
- Use the format `FE-xx: task name`.
- Each task must include requirements, dev checklist, test/debug checklist, and
  acceptance criteria before implementation starts.
- Do not merge a risky flow without unit coverage or browser smoke coverage.
- Do not use IndexedDB, localStorage, or another browser database as an
  authoritative conversation-history cache or fallback.
- `localStorage` is allowed only for optional GA4 consent.
- The browser must not build or submit conversation context.
- Light theme only for first release.

## FE-01: Contract Baseline And Copy Audit

Backend contract: BE-11, BE-14.

### Goal

Make the UI copy accurately distinguish mock/local state, unauthenticated
ephemeral chat state, and authenticated server-backed history. Remove stale copy
that says history is only stored on this device when authenticated history is
enabled.

### Requirements

- Sidebar copy must not claim history is stored only on-device by default.
- Session band must describe the current mode accurately.
- Authenticated mode must say history is stored server-side for the signed-in
  account.
- Unauthenticated mode must say the active chat is temporary/in-memory for the
  current session/tab.
- Mock mode must clearly state it is local mock behavior.
- Legacy `traffic-rag-chat` IndexedDB cleanup remains best-effort only.
- No IndexedDB/localStorage conversation-history persistence or fallback.

### Dev Checklist

- [ ] Replace stale sidebar copy in `src/App.tsx`.
- [ ] Replace stale session-band copy in `src/App.tsx`.
- [ ] Add mode-aware copy helpers if needed.
- [ ] Keep legacy IndexedDB delete-only cleanup.
- [ ] Audit docs that still mention IndexedDB or client-built context.

### Test And Debug Checklist

- [ ] `rg "Lich su luu tren thiet bi|Khong luu lich su hoi dap tren may chu|Lich su chi luu" src docs`.
- [ ] `rg "indexedDB|localStorage" src docs` and verify only allowed usage remains.
- [ ] Browser smoke in mock mode.
- [ ] Browser smoke in real API mode with missing Turnstile.
- [ ] Browser smoke with Supabase configured and not signed in.
- [ ] Browser smoke with authenticated history loaded.

### Acceptance Criteria

- No public chat copy contradicts server-backed authenticated history.
- Users can tell whether history is mock, ephemeral, or authenticated
  server-backed.

## FE-02: Ask Contract Adapter

Backend contract: BE-14, BE-15.

### Goal

Keep `/v1/ask` payload minimal while adding clarification follow-up support.

### Requirements

- `AskRequest` supports:
  - `conversationId?`
  - `idempotencyKey`
  - `message`
  - `clarificationId?`
  - `clarificationAction?: "answer" | "cancel" | "new_question"`
- `/v1/ask` body may contain only:
  - `conversation_id`
  - `idempotency_key`
  - `message`
  - optional `clarification_id`
  - optional `clarification_action`
- Do not send previous chat messages, context, model id, task role, user id,
  provider routing fields, memory payloads, or authoritative slot values.
- Use a fresh idempotency key per user action.

### Dev Checklist

- [ ] Extend `AskRequest` in `src/types.ts`.
- [ ] Update `ask()` in `src/lib/api.ts`.
- [ ] Ensure local thread ids are not sent as server conversation ids.
- [ ] Keep authenticated Bearer and CSRF behavior unchanged.

### Test And Debug Checklist

- [ ] Unit test normal ask payload exact body.
- [ ] Unit test clarification answer payload exact body.
- [ ] Unit test clarification cancel payload exact body.
- [ ] Unit test clarification new-question payload exact body.
- [ ] Negative assertions: no `context`, `messages`, `model_id`,
      `task_role`, `user_id`, `memory`, `slot`.
- [ ] Inspect `fetchMock.mock.calls[0][1].body` for every request variant.

### Acceptance Criteria

- FE adapter satisfies the BE-14 minimal-context rule and BE-15 clarification
  follow-up shape.

## FE-03: Clarification State Model

Backend contract: BE-15.

### Goal

Treat `status: "needs_clarification"` as an intermediate assistant state, not a
final legal answer.

### Requirements

- Add a first-class clarification type model:
  - `ClarificationPrompt`
  - `ClarificationChoice`
  - `ClarificationAction`
- Add `needs_clarification` to state handling.
- Parse backend `clarification` payload.
- SSE must handle `needs_clarification` when streamed.
- Polling must return/detect `needs_clarification`.
- UI state must wait for user clarification instead of marking the answer
  failed/completed.
- No citations, source verdict, verified-answer affordance, or feedback on
  clarification prompts.

### Dev Checklist

- [ ] Extend `RequestStage` or add a separate clarification state in
      `src/types.ts`.
- [ ] Extend `AnswerPayload` in `src/types.ts`.
- [ ] Update `EVENT_TYPES` in `src/lib/api.ts`.
- [ ] Update `pollRequestStatus()` terminal/intermediate behavior.
- [ ] Update `subscribeToRequest()` to parse clarification payload.
- [ ] Split final-answer completion from clarification handling in `src/App.tsx`.
- [ ] Add mock clarification payload/path.

### Test And Debug Checklist

- [ ] Unit test normal stage normalization.
- [ ] Unit test `needs_clarification` stage handling.
- [ ] Unit test poll returns clarification payload.
- [ ] Unit test mock SSE clarification path.
- [ ] Payload missing choices still renders fallback UI.
- [ ] Payload missing question does not crash.
- [ ] SSE parse failure falls back to polling.

### Acceptance Criteria

- Clarification is not treated as a completed/refused/failed answer.
- App remains in a user-action-needed state.

## FE-04: Clarification UI Flow

Backend contract: BE-15.

### Goal

Let users answer, skip, cancel, or replace the clarification prompt accessibly
on desktop and mobile.

### Requirements

- Render the clarification question as an assistant message/state.
- Show choice buttons when `choices` are present.
- Provide free-text fallback when appropriate.
- Support:
  - answer
  - `Toi khong biet`
  - cancel
  - ask a new question instead
- Follow-up `/v1/ask` sends user reply plus `clarification_id` and
  `clarification_action`.
- Do not show citations, final-answer status, source verdict, verified-answer
  affordances, or feedback on clarification prompts.
- Focus must move predictably to clarification choices/input.
- Updates must use an appropriate live region.
- Controls must be keyboard reachable and mobile-safe.

### Dev Checklist

- [ ] Add `ClarificationPrompt` UI component or equivalent local section.
- [ ] Add choice-button handling.
- [ ] Add free-text fallback handling.
- [ ] Add unknown handling.
- [ ] Add cancel handling.
- [ ] Add new-question handling.
- [ ] Disable duplicate sends while clarification follow-up is in flight.
- [ ] Clear selected citation when clarification appears.
- [ ] Add CSS for mobile-safe layout.

### Test And Debug Checklist

- [ ] UI test choice click sends `answer`.
- [ ] UI test free text submit sends `answer`.
- [ ] UI test unknown sends `answer`.
- [ ] UI test cancel sends `cancel`.
- [ ] UI test new question sends `new_question`.
- [ ] UI test no feedback buttons on clarification.
- [ ] UI test no citation buttons on clarification.
- [ ] E2E desktop clarification smoke.
- [ ] E2E mobile clarification smoke.
- [ ] Keyboard focus smoke.
- [ ] Repeat-click same clarification does not duplicate sends.
- [ ] Second clarification round works.

### Acceptance Criteria

- Full clarification flow is usable without storing authoritative slot state in
  the browser.

## FE-05: Top Bar And Mode Indicators

Backend contract: BE-11 and required screens.

### Goal

Provide the required top bar with product identity, API/mock mode, auth/session
state, and source-panel toggle.

### Requirements

- Product identity visible in the workspace, not only the sidebar.
- Show API/mock mode using `apiModeLabel()` or equivalent.
- Show auth state:
  - auth not configured
  - not signed in
  - signed in
- Show session state:
  - checking
  - ready
  - missing/error
- Keep source toggle accessible.
- Desktop top bar stays one line where possible.
- Mobile layout must not overlap composer/timeline controls.
- Icon-only controls require accessible labels and tooltips.

### Dev Checklist

- [ ] Import/use `apiModeLabel()` in `src/App.tsx`.
- [ ] Add top bar markup.
- [ ] Add mode/auth/session chips.
- [ ] Keep mobile menu and source toggle stable.
- [ ] Add responsive CSS.

### Test And Debug Checklist

- [ ] Browser smoke at 390x844.
- [ ] Browser smoke at 430x932.
- [ ] Browser smoke at 768x1024.
- [ ] Browser smoke at 1440x900.
- [ ] Check no horizontal overflow.
- [ ] Check long API host.
- [ ] Check auth configured but not signed in.
- [ ] Check session missing with Turnstile.

### Acceptance Criteria

- Required top region is present, operational, and not marketing-like.

## FE-06: Error And Recovery Hardening

Backend contract: required error states.

### Goal

Map backend and network errors to controlled, recoverable UI states without
losing user input or mutating valid answer content.

### Requirements

- `400`/`422`: invalid message/payload, keep composer content and explain
  correction.
- `401`: session/auth missing or expired, prompt recreate session or sign in.
- `403`: CSRF/CORS/Turnstile rejected, show configuration/session message.
- `429`: queue full or rate limited, show retry guidance and `Retry-After`.
- `503`: runtime/provider/reporting unavailable, explain fail-closed state.
- Offline/SSE disconnect: preserve conversation UI and allow retry or polling
  fallback.
- Feedback failures must not erase or mutate answer content.
- Rename/delete failures must not leave the UI silently inconsistent with the
  server.

### Dev Checklist

- [ ] Add 400/422 handling in `userFacingError()`.
- [ ] Preserve composer on 400/422 ask failures.
- [ ] Verify 401 session reset path.
- [ ] Verify 403 messaging.
- [ ] Verify 429 `Retry-After` propagation.
- [ ] Verify 503 fail-closed copy.
- [ ] Add visible failure handling for rename/delete if needed.

### Test And Debug Checklist

- [ ] Unit test `userFacingError()` for 400.
- [ ] Unit test `userFacingError()` for 422.
- [ ] Unit test `userFacingError()` for 401.
- [ ] Unit test `userFacingError()` for 403.
- [ ] Unit test `userFacingError()` for 429 with retry-after.
- [ ] Unit test `userFacingError()` for 503.
- [ ] UI test composer keeps content after 400/422.
- [ ] UI test SSE error triggers polling fallback.
- [ ] UI test feedback failure keeps answer text.
- [ ] Debug with `navigator.onLine=false`.

### Acceptance Criteria

- Error behavior matches requirements and does not lose user-entered text.

## FE-07: Feedback UX Hardening

Backend contract: BE-12.

### Goal

Ensure feedback is message-scoped, authenticated, safe, and only available for
eligible final assistant answers.

### Requirements

- Like/dislike only for final assistant answers with backend message ids.
- Feedback unavailable state when backend message id is missing.
- No feedback on clarification prompts or in-progress answers.
- Like writes immediately with `categories: ["helpful"]`.
- Dislike writes immediately, then opens optional detail form as a second
  explicit action.
- Detail categories are allowlisted.
- Comment is bounded.
- Do not send user id, conversation id, model id, task role, JWT claims,
  provider metadata, request status payloads, or fabricated message ids.
- GA4 events must not include chat text, comments, citations, excerpts, JWTs,
  user ids, request ids, message ids, conversation ids, trace ids, or free text.

### Dev Checklist

- [ ] Gate feedback controls by final answer state.
- [ ] Gate feedback controls by backend message id.
- [ ] Ensure clarification prompt never renders feedback controls.
- [ ] Keep submit body exact in `submitFeedback()`.
- [ ] Keep GA4 sanitizer denylist strict.

### Test And Debug Checklist

- [ ] Unit test feedback body exact for like.
- [ ] Unit test feedback body exact for dislike.
- [ ] Unit test detail feedback body exact.
- [ ] UI test no feedback for clarification.
- [ ] UI test unavailable feedback if no message id.
- [ ] UI test feedback 503 keeps answer content.
- [ ] Analytics sanitizer rejects forbidden keys.
- [ ] Long comment is bounded by UI max length.
- [ ] Tampered category is rejected client-side helper.

### Acceptance Criteria

- Normal FE paths cannot send forbidden feedback or analytics payloads.

## FE-08: Source Panel Rules

Backend contract: verified answer reveal and source inspection.

### Goal

Show source inspection only for final assistant answers and avoid false
verification signals.

### Requirements

- Inline citation markers only for final assistant answers.
- Source panel displays:
  - document title
  - provision/chunk id
  - effective date when available
  - verification/source verdict
  - excerpt when available
  - safe trace id when available
- Clarification must not show or auto-open source/citation UI.
- Failed/refused states must not fabricate verified sources.
- Raw provider or Gemini tokens must not display.

### Dev Checklist

- [ ] Gate citation row by final-answer state.
- [ ] Gate source panel selected citation by final-answer citations.
- [ ] Clear source selection on clarification.
- [ ] Verify safe trace handling only.
- [ ] Verify citation metadata mapping.

### Test And Debug Checklist

- [ ] E2E final answer shows citations/source details.
- [ ] E2E clarification shows no citations/source actions.
- [ ] E2E failed answer shows no fake source verdict.
- [ ] Unit test string citation mapping.
- [ ] Unit test snake_case citation metadata mapping.
- [ ] Mobile test long excerpt.

### Acceptance Criteria

- Source panel never creates a false final-answer or verified-source signal.

## FE-09: Tests And Browser QA Gate

### Goal

Enforce strict verification before handoff.

### Required Commands

- [ ] `npm run lint`
- [ ] `npm run test`
- [ ] `npm run build`
- [ ] `npm run test:e2e`
- [ ] `npm run test:e2e:analytics` when GA4 env is explicitly enabled.

### Required E2E Additions

- [ ] `e2e/clarification-smoke.spec.ts`
- [ ] Error recovery smoke with route mocking.
- [ ] History rename/delete smoke if auth/history mocking is practical.

### Browser QA Checklist

- [ ] Desktop 1440x900.
- [ ] Tablet 768x1024.
- [ ] Mobile 430x932.
- [ ] Mobile 390x844.
- [ ] No horizontal overflow.
- [ ] No severe console errors.
- [ ] Composer usable.
- [ ] Mobile drawer focus and close behavior.
- [ ] Source drawer focus and close behavior.
- [ ] Clarification focus and keyboard behavior.
- [ ] Reduced-motion behavior does not hide essential information.

### Debug Artifacts

- [ ] Playwright trace on failure.
- [ ] Screenshots for desktop and mobile.
- [ ] Network payload inspection for `/v1/ask`.
- [ ] Network payload inspection for `/v1/feedback`.
- [ ] Console error review.

### Acceptance Criteria

- Test commands pass and browser smoke validates critical flows.

## FE-10: Documentation Handoff

### Goal

Keep repo docs aligned with the current frontend requirements and FE task
ownership.

### Requirements

- Docs must use FE labels for frontend tasks.
- Backend contract labels may appear only as referenced contracts.
- Stale IndexedDB/context docs must be corrected or marked superseded.
- Include environment matrix:
  - mock local
  - real API
  - real API plus Supabase
  - GA4 opt-in
- Include forbidden payload list for `/v1/ask`, feedback, and GA4.

### Dev Checklist

- [ ] Keep this plan updated as work lands.
- [ ] Update stale docs that contradict `docs/frontend-requirements.md`.
- [ ] Add final implementation notes after each FE item.

### Test And Debug Checklist

- [ ] `rg "IndexedDB|bounded prior context|Latest six messages|4000" docs`.
- [ ] `rg "BE-15" docs` and verify references are contract-only.
- [ ] Verify handoff docs mention required test commands.

### Acceptance Criteria

- Future readers are not guided toward deprecated IndexedDB or browser-context
  behavior.

## FE-11: Google-Only Supabase OAuth

Backend contract: BE-11.

### Goal

Replace the previous magic-link/email auth gate with a Google-only Supabase
OAuth flow for the first release.

### Requirements

- When Supabase public config is present, unauthenticated users see one primary
  action: `Dang nhap bang Google`.
- The UI must not render email inputs, password inputs, phone login, anonymous
  login, magic-link controls, or custom credential controls.
- Login uses Supabase browser auth with PKCE and
  `signInWithOAuth({ provider: "google" })`.
- OAuth callback/session detection continues through Supabase session handling.
- The frontend stores only the Supabase access token in memory for backend
  `Authorization: Bearer ...` calls.
- Backend must not receive Google OAuth client secrets, Google ID tokens
  directly from the browser, or provider-specific profile payloads.
- A visible sign-out action calls Supabase `signOut`.
- If public Supabase config is missing, copy must fail closed as auth not
  configured.

### Dev Checklist

- [x] Replace `sendMagicLink()` with `signInWithGoogle()` in `src/lib/auth.ts`.
- [x] Remove email state/input/copy from `AuthGate`.
- [x] Render a single Google login primary action.
- [x] Keep PKCE/session handling and session storage.
- [x] Keep sign-out behavior.
- [x] Update docs/checklists that mention magic-link auth.

### Test And Debug Checklist

- [x] Unit test `signInWithGoogle()` calls Supabase OAuth provider `google`.
- [x] Unit test auth helper fails closed when Supabase config is missing.
- [x] Browser smoke with fake Supabase public config shows only Google login.
- [x] Browser smoke verifies email/password/magic-link controls are absent.
- [x] Existing chat/session tests still pass in mock unauthenticated mode.

### Acceptance Criteria

- No runtime UI path asks the user to type an email for authentication.
- No source code path calls Supabase OTP/magic-link login.
- Google-only auth gate meets the first-release requirements.

## FE-12: CIT-01 Citation Detail Resolution

Backend contract: CIT-01.

### Goal

Make final-answer sources inspectable through backend-resolved citation details
only. The browser must treat citation IDs as opaque and must preserve the answer
when detail resolution is missing or fails.

### Requirements

- Resolve source details only through `POST /v1/citations/resolve`.
- Send only `citation_ids` in the request body.
- Do not fetch official-law websites, R2, Supabase storage, raw PDF URLs, local
  paths, provider payloads, answer text, chat text, JWT-derived user IDs, or
  trace internals for citation detail.
- Merge resolved details into the existing citation array by exact ID while
  preserving backend answer order.
- Show document title, official symbol, provision label, effective date/status,
  verifier/source status, full public legal text, content hash, and corpus
  version when present.
- Render legal text as text, never unsanitized HTML.
- If resolution fails or a citation is unknown, keep inline markers and show a
  controlled "source detail unavailable" state.
- Show source detail only for final assistant answers.

### Dev Checklist

- [x] Keep `resolveCitations()` scoped to `/v1/citations/resolve`.
- [x] Filter/unique citation IDs before sending.
- [x] Map snake_case backend detail fields into frontend citation metadata.
- [x] Add unavailable markers for citations missing from resolve output.
- [x] Ensure SourcePanel hides local path/source internals and raw HTML.
- [x] Keep source drawer keyboard focus after selecting/resolving details.

### Test And Debug Checklist

- [x] Unit test `normalizeCitations()` preserves opaque IDs and verifier status.
- [x] Unit test `resolveCitations()` sends only citation IDs.
- [x] Unit test merge preserves answer order and marks unknown citations
      unavailable.
- [x] Component test SourcePanel renders legal text and provision metadata.
- [x] Component test SourcePanel never renders `source_md`, local paths, or raw
      HTML as markup.
- [x] Browser smoke final-answer source panel on desktop and mobile widths.

### Acceptance Criteria

- Source inspection is backend-controlled and safe.
- A citation resolve failure never erases or reclassifies the answer.
- Users can see when details are unavailable without losing citation markers.

## FE-13: Authenticated History Access Prompt

Backend contract: BE-11.

### Goal

Google OAuth should gate authenticated server-backed history access, not the
entire public chat workspace. Unauthenticated users can still use the active
ephemeral tab/session chat when the anonymous session is ready.

### Requirements

- When Supabase auth is configured and the user is unauthenticated, render the
  chat workspace with an in-context Google-only login prompt before history
  access.
- The login prompt must expose one primary action:
  `Dang nhap bang Google`.
- Do not render email, password, magic-link, phone, anonymous, or custom
  credential controls.
- Keep unauthenticated conversation state in memory only.
- After OAuth/session detection, load server-backed conversations and send only
  the Supabase Bearer access token to backend history endpoints.
- Keep sign-out visible when authenticated and clear authenticated UI state
  after Supabase `signOut`.

### Dev Checklist

- [x] Remove the full-app unauthenticated return gate.
- [x] Add a sidebar/top-bar Google login prompt for server history access.
- [x] Keep local new chat, composer, Turnstile/session handling, and source
      panel reachable while unauthenticated.
- [x] Keep history load/rename/delete behind `hasAuthenticatedUser()`.
- [x] Preserve auth-not-configured copy when Supabase public values are missing.

### Test And Debug Checklist

- [x] Browser smoke with auth configured shows chat workspace plus only Google
      login controls.
- [x] Browser smoke confirms email/password/magic-link controls are absent.
- [x] Browser smoke confirms the composer remains visible in unauthenticated
      ephemeral mode.
- [x] Unit/e2e coverage keeps sign-out and signed-in status behavior intact.

### Acceptance Criteria

- Google login is required for authenticated history, not for reading the public
  chat UI.
- Public chat and session recovery remain usable before login.

## Recommended Implementation Order

1. FE-10: create and maintain this plan document.
2. FE-02 and FE-03: implement ask contract and clarification state model.
3. FE-04: implement clarification UI flow.
4. FE-01 and FE-05: fix copy and top bar mode indicators.
5. FE-06, FE-07, and FE-08: harden error, feedback, and source rules.
6. FE-09: complete test gate and browser QA.
7. FE-11: replace magic-link auth with Google-only OAuth.
8. FE-12: harden backend-resolved citation detail.
9. FE-13: make auth the history access prompt, not a full workspace lock.
10. FE-10 final pass: update docs and handoff notes.

## Overall Definition Of Done

- [ ] No stale copy contradicts server-backed authenticated history.
- [ ] `/v1/ask` never sends browser-built context or forbidden fields.
- [ ] `needs_clarification` works from API parsing through UI interaction.
- [ ] Clarification prompts never show citations, final-answer status, source
      verdicts, or feedback controls.
- [ ] Error states preserve user input and provide recovery.
- [ ] Feedback is message-scoped and safe.
- [ ] Source panel appears only for eligible final answers.
- [ ] `npm run lint` passes.
- [ ] `npm run test` passes.
- [ ] `npm run build` passes.
- [x] Browser smoke passes at desktop and mobile widths.
- [ ] Docs use FE ownership labels and do not revive deprecated requirements.
- [ ] Auth gate is Google-only when Supabase auth is configured.
- [x] Citation detail is resolved only through backend `/v1/citations/resolve`.
- [x] Authenticated history access is Google-gated without blocking ephemeral
      chat.
