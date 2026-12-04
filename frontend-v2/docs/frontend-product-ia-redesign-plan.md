# Frontend Product IA Redesign Plan

Status: planning note before implementation.
Created: 2026-07-01.

Design read: redesign of a trust-first public legal RAG chat product for users
who need clear answers, recoverable states, and inspectable legal sources.
This is a regulated/service UI problem, not a decorative landing-page problem.

Design dials:

- DESIGN_VARIANCE: 3. Keep the product calm, predictable, and accessible.
- MOTION_INTENSITY: 2. Use motion only for state transition and feedback.
- VISUAL_DENSITY: 5. Operational enough for source/history work, but still
  chat-first.

## 1. Why This Plan Exists

The current frontend already satisfies many backend contracts, but the product
shape still feels like a frontend contract harness. `src/main.tsx` only splits
public app vs ops preview, and `src/App.tsx` owns auth, session, Turnstile,
history, chat, clarification, citation resolution, feedback, analytics consent,
desktop source panel, and mobile drawers in one component.

The biggest issue is not button styling. It is missing product IA:

- no real route model for login, chat, history, source detail, or recovery;
- auth is a history gate but still visually competes with core workspace;
- source inspection can occupy space before the user has citations;
- technical status labels are too visible for a public legal product;
- multiple flows share one screen state, making mobile and recovery fragile.

Goal: move from "one screen contains everything" to a route-backed product
architecture while preserving backend contracts and current working behavior.

## 2. Non-Negotiable Backend Invariants

These cannot regress during the redesign.

- `/v1/ask` sends only `conversation_id`, `idempotency_key`, `message`, and
  optional `clarification_id` / `clarification_action`.
- The browser never sends prior messages, `context`, model ID, task role, user
  ID, provider routing fields, or memory payloads.
- Real API calls use `credentials: "include"` and keep CSRF token in memory.
- `X-CSRF-Token` remains required for chat admission and authenticated
  mutation paths that require it.
- Google-only Supabase OAuth remains the only auth UI. No email, password,
  magic link, phone, anonymous, or custom credential login.
- Google OAuth must remain disabled until the Cloudflare Turnstile-backed
  browser session is ready.
- Backend receives only the Supabase Bearer access token, never Google tokens,
  client secrets, provider profile payloads, or JWT-derived user IDs.
- A new chat remains a frontend-only empty state until the first `/v1/ask`.
- Authenticated history remains server-backed and owner-scoped through backend
  endpoints. IndexedDB/localStorage must not become authoritative history.
- Legacy `traffic-rag-chat` IndexedDB cleanup remains delete-only and
  best-effort.
- `needs_clarification` remains an intermediate assistant state. It must not
  show citations, final-answer status, source verdicts, or feedback.
- Citation detail resolves only through `POST /v1/citations/resolve` with
  `citation_ids`. The browser must not call R2, official-law websites, raw PDF
  URLs, Supabase storage, or local paths.
- Citation detail failure must keep the answer and inline markers intact.
- Feedback remains message-scoped and uses backend message IDs only.
- GA4 remains optional, consent-gated, and must never receive chat text,
  comments, citations, excerpts, request IDs, message IDs, conversation IDs,
  trace IDs, JWTs, or user IDs.
- Protected `/ops/*` endpoints are not part of the public chat UI.

## 3. Target Route And Surface Model

First implement a small internal router with `window.history` and route parsing.
Do not add a new server or a heavy routing dependency unless the implementation
shows it is needed.

### Public Routes

- `/` renders the home auth gate.
- `/chat` renders the chat workspace only after Google login.
- `/chat/:conversationId` renders a specific authenticated conversation when
  signed in. If unauthenticated, replace the route back to `/` and keep chat
  unavailable.
- `/chat/:conversationId/sources/:citationId` opens source inspection only when
  the conversation and final-answer citation are loaded. If not available, show
  a controlled unavailable state and keep chat visible.
- `/login` renders a Google-only auth surface. It can also be opened as a modal
  from the top bar, but the URL should be shareable/recoverable.
- `/history` is optional for first pass. If implemented, it should be a
  dedicated conversation management surface, not another overloaded sidebar.

### Session And Recovery Surfaces

Session recovery should stay inline in the workspace for first implementation:

- session checking: "Dang chuan bi phien bao mat";
- session expired/missing: show a clear "Xac minh lai phien" action;
- Turnstile required: use user-facing copy, not backend/debug language;
- 401/403/429/503: show mapped recovery copy while preserving composer text.

Only add `/session-expired` if inline recovery becomes too complex or browser
back/forward behavior requires a dedicated screen.

### Ops Surface

Keep the current host split, but make the boundary explicit:

- ops host or `/ops-preview` may render `OpsUsageDashboard`;
- public host must not expose `/ops/*` as chat UI;
- future `/ops`, `/ops/usage`, `/ops/health` should live behind the ops host
  boundary, not inside public chat routing.

## 4. Target Layout And UX Rules

- Chat is the primary surface. Source panel is closed by default until there is
  a completed answer with citations.
- Desktop source inspection opens by citation click or source toggle.
- Mobile source inspection opens as a drawer/bottom sheet and remains keyboard
  reachable.
- Sidebar should mean history. It should not carry product identity, auth,
  session, search, thread status, and notices with equal weight.
- Unauthenticated state:
  - user cannot enter chat, source detail, or history;
  - router replaces protected chat/source routes with `/`;
  - home says sign in with Google to use chat and see server-backed history;
  - no local fake thread labels imply anonymous history exists.
- Authenticated state:
  - sidebar shows server-backed conversations;
  - load/rename/delete failures appear visibly and do not silently diverge;
  - new chat remains local until first ask.
- Top bar should contain product identity, new chat/history/source controls,
  auth/avatar/sign-out, and only necessary session state.
- Technical chips such as API host, CSRF, Turnstile, provider, and debug state
  should appear only when they need user action or when dev mode is explicit.
- Empty state should be a compact chat empty state with sample legal questions,
  not a landing hero inside the app.
- Keep light theme only.
- Keep one accent color, one icon family, one radius system, stable icon button
  dimensions, and WCAG AA button/form contrast.

## 5. Implementation Phases

### Phase 0: Safety Baseline

Purpose: lock current behavior before moving state around.

Dev checklist:

- [x] Add route regression tests before adding routes.
- [x] Add payload regression tests before adding routes.
- [x] Add tests for local `thread-*` / `thread_*` to server conversation ID
      transition.
- [x] Add tests that unauthenticated new chat does not create a server
      conversation before first ask.
- [ ] Add absence tests for email/password/magic-link auth controls.
- [x] Add source-detail failure test that keeps answer and citation markers.

Debug checklist:

- [x] Inspect `/v1/ask` request body in unit/e2e mocks.
- [x] Inspect citation resolve body contains only `citation_ids`.
- [x] Run `npm run lint`, `npm run test`, `npm run build`.

Acceptance:

- Existing app behavior is captured well enough that route refactor failures are
  visible immediately.

### Phase 1: Extract Product Boundaries Without Changing Routes

Purpose: reduce `App.tsx` blast radius before router work.

Suggested module boundaries:

- `src/state/chatWorkspace.ts` or hook for conversations, active conversation,
  send, retry, stop, clarification, and server ID transition.
- `src/state/sessionState.ts` or hook for anonymous session, Turnstile token,
  expiry, and recovery.
- `src/state/authState.ts` or hook for Supabase session, Google login, sign-out,
  and Bearer token installation.
- `src/components/TopBar.tsx`.
- `src/components/Sidebar.tsx`.
- `src/components/ChatTimeline.tsx`.
- [x] `src/components/Composer.tsx`.
- [x] `src/components/EmptyState.tsx`.
- [x] `src/components/MessageBubble.tsx`.
- [x] `src/components/SourcePanel.tsx` / future `SourceInspector.tsx`.
- `src/components/AuthSurface.tsx`.
- `src/components/SessionRecovery.tsx`.

Rules:

- Do not change API payload shapes while extracting.
- Do not change copy and layout in the same patch if it hides contract changes.
- Keep all exported helpers typed and unit-tested where they transform backend
  data.

Progress:

- [x] Extract source panel without changing citation resolution ownership.
- [x] Extract composer form without changing submit/stop behavior.
- [x] Add component tests for composer submit, disabled, and stop states.
- [x] Extract empty state without changing sample-question behavior.
- [x] Add component test for empty-state sample question selection.
- [x] Extract message bubble, clarification prompt, progress strip, and
      feedback detail UI without changing message state ownership.
- [x] Add component tests for clarification affordance gating, citation
      selection, feedback disabled state, and dislike detail submission.
- [x] Extract compact empty state without changing sample-question submit
      behavior.
- [x] Extract message bubble, clarification UI, progress strip, and feedback
      detail UI without changing App-owned backend callbacks.
- [x] Add component tests for clarification intermediate affordances, completed
      citation actions, disabled feedback without backend message ID, and
      dislike detail submit.

Tests:

- [x] Unit tests still pass for `src/lib/api.ts`, `src/lib/auth.ts`, analytics,
      citations, and source panel.
- [x] E2E mock chat/source flow still passes on desktop/mobile.

Acceptance:

- `App.tsx` becomes composition plus route/surface state, not the owner of every
  feature implementation.

### Phase 2: Add Route Model

Purpose: make browser URL reflect product state.

Dev checklist:

- [x] Create `src/lib/routes.ts` route parser/builders.
- [x] Support `/`, `/chat`, `/chat/:conversationId`, `/login`, and
      `/chat/:conversationId/sources/:citationId`.
- [x] Preserve Vite SPA serving for direct deep links. FastAPI/static production
      fallback should keep returning the frontend shell for the same paths.
- [x] Keep ops host and `/ops-preview` boundary separate from public routes.
- [x] Update navigation actions to use `history.pushState` / `replaceState`.
- [x] Sync active conversation and selected citation from route params.
- [x] Use controlled fallback when a route references inaccessible history or
      missing citation detail.

Tests:

- [x] Unit test route parser for every supported path.
- [x] E2E open `/chat` directly.
- [x] Unit integration test `/chat/:conversationId` authenticated mock route.
- [x] E2E open `/login` and verify only Google login is present.
- [x] E2E source deep link opens inspector only after final citations are
      available or shows unavailable source state safely.
- [x] E2E public host `/ops/*` does not accidentally render protected ops UI.

Acceptance:

- URL, browser back/forward, and visible surface agree.

Progress:

- [x] App route state now parses public routes, keeps `/` as home, and
      handles `popstate`.
- [x] New chat, conversation select, server conversation ID transition, and
      citation select update the URL without exposing local `thread_*` IDs.
- [x] `/login` renders the Google-only account/history surface.
- [x] Source deep links use a safe unavailable citation fallback until matching
      final-answer citations are available.
- [x] Public `/ops/*` routes stay outside the ops dashboard and render a
      controlled fallback on the public host.

### Phase 3: Auth And History IA

Purpose: make Google login a clear history/account flow, not a sidebar notice.

Dev checklist:

- [x] Create `/login` surface with one primary Google action.
- [x] Keep sidebar auth prompt as a lightweight entry point to `/login`.
- [x] Block unauthenticated chat and redirect protected chat/source routes home.
- [x] Hide or simplify history search/list when unauthenticated.
- [x] Load server-backed conversations only after authenticated session exists.
- [x] Preserve sign-out behavior and clear authenticated history state.
- [x] Ensure missing Supabase public config fails closed with clear copy.

Tests:

- [x] Auth smoke with fake Supabase config: only Google action is present.
- [x] Absence tests: no email/password/magic-link/phone/anonymous controls.
- [ ] OAuth callback/session detection smoke where practical.
- [x] Sign-out clears authenticated UI state.
- [x] Unauthenticated composer remains visible and usable in mock/session-ready
      mode.

Acceptance:

- Users understand that Google login is required before entering chat, viewing
  server-backed history, or opening source deep links.

Progress:

- [x] Sidebar unauthenticated state no longer exposes chat history controls.
- [x] Sidebar login entry navigates to `/login`; OAuth starts only from the
      account surface.
- [x] `/login` hides duplicate sidebar Google actions and keeps credential
      controls absent.
- [x] Google login is disabled until the Turnstile-backed session is ready.
- [x] Sign-out clears Supabase token, authenticated history, selected source,
      search, rename state, and returns to `/`.

### Phase 4: Source Inspection IA

Purpose: make source detail contextual, inspectable, and deep-linkable.

Dev checklist:

- [x] Set source panel closed by default before first final answer.
- [x] Open source panel/drawer on citation click.
- [x] Route selected citation to `/chat/:conversationId/sources/:citationId`
      when possible.
- [x] Resolve details only after final answer citations exist.
- [x] Merge detail by exact citation ID and preserve answer order.
- [x] Render unavailable detail without erasing answer.
- [x] Keep source drawer focus management on mobile.

Tests:

- [x] CIT-01 unit tests for normalize/resolve/merge.
- [x] Component test SourcePanel renders legal text as text, not HTML.
- [x] Component test SourcePanel never renders `source_md`, local paths, or raw
      provider internals.
- [x] Contract test citation click opens source panel and routes source detail.
- [ ] E2E mobile citation click opens drawer and focus is reachable.
- [x] Contract test failed citation resolve keeps answer and marker visible.

Acceptance:

- Source inspection is important but does not steal workspace real estate before
  it is useful.

Progress:

- [x] Source panel starts closed and source toggle stays disabled until a final
      answer or route-backed citation exists.
- [x] Citation click opens source inspection, routes selected citation, and
      keeps the mobile drawer state aligned with the source toggle.
- [x] History/source deep links now resolve citation details after completed
      messages load, even when history only contains citation IDs.
- [x] SourcePanel no longer renders corpus/hash traces, `source_md`, local paths,
      raw URLs, or provider payload fields.
- [ ] Authenticated mobile source-drawer E2E still needs a real OAuth/session
      harness; current coverage is component/contract-level.

### Phase 5: Session, Error, And Clarification Recovery

Purpose: turn backend/session states into user-facing product states.

Dev checklist:

- [x] Replace technical session copy with product-language state map.
- [x] Preserve composer text on 400/422/401/403/429/503 and session expiry.
- [x] Provide retry/recreate-session CTA for 401/403 and session expired.
- [x] Provide clear Turnstile action copy when required.
- [x] Keep 429 retry guidance and `Retry-After` when present.
- [x] Keep 503 fail-closed state.
- [x] Keep `needs_clarification` as intermediate state with choices, free text,
      unknown, cancel, and new question.

Tests:

- [x] Unit tests for `userFacingError()` status mapping.
- [ ] E2E session recovery for 401/403 where mockable.
- [ ] E2E clarification choices, free text, unknown, cancel, new question.
- [x] Duplicate-click clarification does not duplicate sends.
- [x] SSE disconnect falls back to polling and preserves conversation UI.

Acceptance:

- Error and recovery states feel like part of the product, not leaked backend
  internals.

Progress:

- [x] HTTP failures now map to product-language recovery state without exposing
      CSRF, CORS, provider, or fail-closed implementation terms.
- [x] Failed sends restore the submitted question for correction or retry.
- [x] 401/403 move the workspace into session verification with a clear action.
- [x] Clarification actions are hidden while a response is in flight and are
      restored when admission fails.
- [x] Turnstile can render again after a ready session later expires or is
      rejected.
- [x] Rejected admission rolls back optimistic transcript entries before the
      preserved draft is retried.

### Phase 6: Visual Hierarchy Polish

Purpose: make the existing product IA read clearly without a full visual reset.

Dev checklist:

- [x] Reduce visible technical chips in top bar.
- [x] Make primary actions obvious: send, login when needed, source after final
      answer.
- [x] Make secondary actions quieter: history, source toggle, retry.
- [x] Make destructive/error/security states visually distinct.
- [x] Tighten empty state into compact chat-first state.
- [x] Use cards only for messages, source entries, drawers, and modals.
- [x] Audit mobile text wrapping and fixed control dimensions.

Tests:

- [x] Browser QA at 1440x900, 768x1024, 430x932, 390x844.
- [x] No horizontal overflow.
- [x] No severe console errors.
- [x] Keyboard reaches sidebar/drawer/source/clarification/composer.
- [x] Reduced-motion mode does not hide essential information.

Acceptance:

- The UI reads as a legal chat product with source inspection, not a debug
  dashboard for backend contracts.

## 6. Recommended PR Order

1. PR 1: Add regression tests for payloads, auth absence, server-ID transition,
   and source fallback.
2. PR 2: Extract session/auth/chat/source UI boundaries without route behavior
   change.
3. PR 3: Add route parser and route-backed `/chat`, `/login`, and source detail
   state.
4. PR 4: Rework auth/history IA and unauthenticated sidebar behavior.
5. PR 5: Rework source inspection default-open behavior and deep-link flow.
6. PR 6: Polish session/error/clarification product copy and recovery states.
7. PR 7: Visual hierarchy/mobile QA pass and docs update.

## 7. Required Handoff Gate

Run before handoff:

- [ ] `npm run lint`
- [ ] `npm run test`
- [ ] `npm run build`
- [ ] `npm run test:e2e`
- [ ] `npm run test:e2e:auth`
- [ ] `npm run test:e2e:analytics` only when GA4 is explicitly enabled.

Manual/browser QA:

- [ ] Desktop 1440x900 chat, source panel, source closed/open.
- [ ] Tablet 768x1024 drawer/source behavior.
- [ ] Mobile 430x932 and 390x844 no horizontal overflow.
- [ ] `/login` shows Google-only auth.
- [ ] `/chat` direct load works.
- [ ] `/chat/:conversationId` handles authenticated load and unauthenticated
      redirect home.
- [ ] Source detail route/drawer works and failure is controlled.
- [ ] Clarification flow works across choice/free text/unknown/cancel/new
      question.
- [ ] 401/403/429/503 states preserve user input where required.
- [ ] Console reviewed for severe errors.

## 8. Main Risks

- Route refactor can accidentally change hidden API/session behavior. Mitigate
  by adding payload and session tests before moving UI.
- Local `thread-*` to server conversation ID mutation is fragile. Test the
  transition directly.
- Source deep links can resolve citations too early. Resolve only after final
  answer citations exist.
- Login route can accidentally reintroduce credential UI. Lock it with absence
  tests.
- Debug/status copy can leak into public UX. Centralize user-facing state labels.
- Ops/public routing can blur. Keep host guard and route tests explicit.

## 9. Definition Of Done

- [ ] Product route model exists for chat, login, and source inspection.
- [ ] Auth is clearly a Google-only history/account flow.
- [ ] Chat is blocked before login and protected routes redirect home.
- [ ] Source panel is contextual and does not occupy desktop space before
      final-answer citations.
- [ ] Backend payload invariants are covered by tests.
- [ ] Session, clarification, source, and feedback states are recoverable and
      user-facing.
- [ ] Mobile drawer/source/history behavior is keyboard reachable.
- [ ] Required commands and browser QA pass.
