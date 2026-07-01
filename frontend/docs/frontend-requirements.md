# Frontend Requirements

Status: updated for BE-11, BE-12, BE-14, and BE-15 backend contracts on
2026-06-30.

This document is the handoff spec for Traffic-RAG frontend work. It supersedes
older requirements that asked the browser to persist conversation history in
IndexedDB or send bounded prior context to `/v1/ask`.

## Scope

Build a public, source-grounded legal RAG chat application for Vietnamese road
traffic law questions.

The first release is a light-theme-only conversational product. Do not add dark
mode, autonomous agent tools, file-system actions, deployment actions, hidden web
search, provider SDK calls in the browser, Assistant Cloud, or a separate
Next.js/Express server.

The static React/Vite production build is served by FastAPI. The browser calls
only the public API host. Protected `/ops/*` endpoints are not part of the
public chat UI, except for the separate ops surface loaded only on the ops host.

## Stack

- React + Vite + TypeScript.
- Tailwind CSS.
- shadcn-style owned components using Radix primitives where useful.
- `@assistant-ui/react` primitives/custom-runtime foundation.
- Lucide icons only when an icon clarifies a concrete action or state.
- Supabase browser auth may use only public/publishable Supabase values.
- Authentication is Google-only through Supabase OAuth for the first release.
- Static production build served by FastAPI.

## Current backend-aligned rules

### BE-11 — authenticated server-backed history

- Supabase Auth is the source of authenticated user identity.
- The frontend must support Google-only Supabase OAuth login when auth is
  configured:
  - call Supabase `signInWithOAuth({ provider: "google" })`;
  - use Supabase PKCE/session handling in the browser;
  - do not implement email/password, magic-link, phone, anonymous, or custom
    credential login UI;
  - do not ask the user to type an email address for authentication;
  - show a single primary action such as "Đăng nhập bằng Google".
- The backend still receives only the Supabase Bearer access token. It must not
  receive Google OAuth client secrets, Google ID tokens directly from the
  browser, or provider-specific profile payloads.
- Persistent conversation history is server-backed, owner-scoped, and loaded
  through backend endpoints:
  - `GET /v1/conversations`
  - `GET /v1/conversations/{conversation_id}/messages`
  - `PATCH /v1/conversations/{conversation_id}`
  - `DELETE /v1/conversations/{conversation_id}`
- Do not use IndexedDB, localStorage, or another browser database as an
  authoritative conversation-history cache or fallback.
- Keep only ephemeral in-memory UI state for the active tab/session.
- On startup, delete the legacy `traffic-rag-chat` IndexedDB database
  best-effort without uploading its contents.
- A new chat is a frontend-only empty state. It must not create a server
  conversation until the first `/v1/ask`.
- Authenticated history requests must send the Supabase Bearer token. Mutating
  history requests must also send the anonymous session CSRF token.
- UI copy must not say “history is only stored on this device” when authenticated
  history is enabled.

### BE-12 — product feedback and optional GA4

- Feedback is message-scoped, authenticated, and authoritative in the backend.
- The preferred feedback body is:

```json
{
  "message_id": "assistant-message-uuid",
  "rating": "like",
  "categories": ["helpful"],
  "comment": "optional bounded comment"
}
```

- `rating` is exactly `like` or `dislike`.
- Categories are allowlisted only:
  - `helpful`
  - `incorrect`
  - `outdated_law`
  - `wrong_citation`
  - `unclear`
  - `irrelevant`
- Do not send `user_id`, `conversation_id`, `model_id`, `task_role`, JWT claims,
  provider metadata, request status payloads, or fabricated message IDs.
- Disable feedback or show “feedback unavailable” when the assistant message has
  no backend `message_id`/`assistant_message_id`.
- Like/dislike writes immediately. Optional reason/comment is a second explicit
  user action and must be bounded.
- GA4 is disabled by default and optional.
- GA4 may load only after explicit user consent and only when
  `VITE_GA4_ENABLED=true` plus a valid `VITE_GA4_MEASUREMENT_ID`.
- GA4 events must never include chat text, comments, citations, excerpts, JWTs,
  user IDs, request IDs, message IDs, conversation IDs, trace IDs, or free text.
- Chat and feedback must keep working when GA4 is absent, blocked, disabled, or
  throws.

### BE-14 — server-built context and memory

- The browser must not build or submit conversation context.
- `/v1/ask` sends only:

```json
{
  "conversation_id": "uuid or omitted for a new conversation",
  "idempotency_key": "stable-client-message-id",
  "message": "current user question"
}
```

- Do not send:
  - `context`
  - previous chat messages
  - model ID
  - task role
  - user ID
  - provider routing fields
- The local UI may optimistically render messages, but those messages are not
  authoritative model context.
- Dislike feedback may invalidate linked backend memory, but the frontend must
  not inspect, send, edit, or reconstruct memory payloads.

### BE-15 — pre-RAG clarification gate

The frontend must handle a backend response with
`status: "needs_clarification"` as an intermediate assistant state, not as a
final legal answer.

Expected shape:

```json
{
  "status": "needs_clarification",
  "request_id": "uuid",
  "conversation_id": "uuid",
  "clarification": {
    "clarification_id": "uuid",
    "round": 1,
    "intent": "speeding_penalty",
    "slot": "vehicle_type",
    "question": "Bạn đang đi xe gì?",
    "choices": [
      {"value": "motorcycle", "label": "Xe máy"},
      {"value": "car", "label": "Ô tô"},
      {"value": "unknown", "label": "Tôi không biết"}
    ]
  }
}
```

Clarification UI requirements:

- Render the clarification question as an assistant message/state.
- Show choice buttons when `choices` are present.
- Provide a free-text fallback when appropriate.
- Support:
  - answer
  - “Tôi không biết”
  - cancel
  - ask a new question instead
- Follow-up `/v1/ask` should send the user reply plus:

```json
{
  "clarification_id": "uuid",
  "clarification_action": "answer"
}
```

- Allowed `clarification_action` values:
  - `answer`
  - `cancel`
  - `new_question`
  - omitted, where the backend resolves from active pending state.
- Do not show citations, final-answer status, like/dislike, source verdict, or
  verified-answer affordances on clarification prompts.
- Do not treat collected slot values in browser state as authoritative. The
  backend owns active pending state and slot resolution.
- Do not send clarification slot values to GA4, logs, support traces, or
  feedback.

## Required user flows

1. Session start.
   - In mock/local mode, the UI may bypass Turnstile with mock state.
   - In real API mode, the UI must obtain a Cloudflare Turnstile token using
     action `chat_session` before calling `/v1/session`.
   - Store the returned CSRF token only in browser memory.

2. Authentication and conversation management.
   - If Supabase Auth is configured, show a clear Google-only login flow before
     authenticated history access.
   - The unauthenticated auth gate must not render email input, password input,
     magic-link copy, phone login, or anonymous login controls.
   - After Google OAuth callback/session detection, store only the Supabase
     access token in memory for backend `Authorization: Bearer ...` calls.
   - Provide a visible sign-out action that calls Supabase `signOut`.
   - Create a new local empty chat.
   - Load server-backed conversations for the authenticated user.
   - Rename conversation through the backend.
   - Delete/tombstone conversation through the backend.
   - Search currently loaded conversation titles locally.
   - Generate deterministic optimistic titles from the first user question; do
     not call an LLM to title threads.

3. Chat request.
   - Send the current user message only, with `conversation_id` when available
     and an idempotency key scoped to the user action.
   - Show accepted/queued/progress states before final reveal.
   - Support the `needs_clarification` branch before final RAG admission.

4. Verified answer reveal.
   - Do not display raw Gemini/provider tokens.
   - Do not show a partial legal claim before backend verification.
   - Reveal only a final `completed` answer, a controlled `refused`/`failed`
     state, or a `needs_clarification` prompt.

5. Source inspection.
   - Show inline citation markers only for final assistant answers.
   - Provide an inspectable source panel/drawer.
   - Display document title, provision/chunk id, effective date when available,
     verification/source verdict, excerpt when available, and safe trace id.

6. Feedback.
   - Provide like/dislike actions only for final assistant answers with backend
     message IDs.
   - Store optional comment content only when the user explicitly submits the
     detail form.
   - Feedback failures must not erase or mutate the answer content.

7. Error and recovery states.
   - `400`/`422`: invalid message/payload; keep composer content and explain the
     correction.
   - `401`: session/auth missing or expired; prompt the user to recreate session
     or sign in again.
   - `403`: CSRF/CORS/Turnstile rejected; show configuration/session message.
   - `429`: queue full or rate-limited; show retry guidance and `Retry-After`
     when present.
   - `503`: runtime/provider/reporting unavailable; explain controlled
     fail-closed state.
   - Offline/SSE disconnect: preserve the conversation UI and allow retry or
     polling fallback.

## Required screens and regions

- Full-height responsive chat workspace.
- Collapsible desktop sidebar.
- Mobile conversation drawer.
- Top bar with product identity, API/mock mode, auth/session state, and
  source-panel toggle.
- Session/security/auth status band.
- Message timeline.
- Clarification prompt region/state when applicable.
- Multiline composer with send and local stop/cancel.
- Source/citation panel.
- Feedback detail form for disliked final answers.
- Optional GA4 consent banner when analytics is enabled.
- Disclaimer visible near the composer.
- Empty state with useful sample questions.

## Design rules

- Light theme only for the first release.
- No cheap generic template icons or decorative icon spam.
- One icon family, one stroke weight, stable icon button dimensions.
- Prefer typography, spacing, labels, state chips, and source metadata over
  redundant icons.
- Do not use novelty icons, emoji-style glyphs, generic warning clutter, or
  repeated legal/source symbols.
- Interface should feel trust-first and operational, not marketing-like.
- Cards are allowed for messages, source entries, and modal/drawer content only;
  avoid nested decorative cards.
- Keep buttons readable at WCAG AA contrast.
- Text must not overflow buttons or fixed controls on mobile.
- Copy must accurately distinguish local/mock, unauthenticated, authenticated
  server-backed history, and protected ops surfaces.

## Accessibility requirements

- Keyboard reachable sidebar, composer, source panel, message actions,
  clarification choices, feedback form, and drawers.
- No nested interactive controls.
- Icon-only buttons require accessible labels and tooltips.
- Session/progress/error/clarification updates must use appropriate live
  regions.
- Focus must move predictably in mobile drawer, source drawer, clarification
  choices, and rename input.
- Reduced-motion fallback must avoid essential information being animation-only.

## Local development and handoff rules

- Default local mode may use mock SSE data and no secrets.
- Real API mode requires:
  - `VITE_TRAFFIC_RAG_API_BASE`
  - `VITE_TURNSTILE_SITE_KEY`
- Authenticated history mode additionally requires public Supabase browser
  configuration:
  - `VITE_SUPABASE_URL`
  - `VITE_SUPABASE_PUBLISHABLE_KEY`
- Google-only auth mode requires Supabase Google provider to be enabled and the
  production/local app origins to be registered in Google OAuth and Supabase
  redirect URL settings. The frontend must fail closed with "auth not
  configured" copy when either public Supabase value is missing.
- Optional GA4 mode requires:
  - `VITE_GA4_ENABLED=true`
  - `VITE_GA4_MEASUREMENT_ID=G-...`
- Never put service-role keys, Gemini keys, backup keys, session secrets,
  Turnstile secrets, JWTs, or private R2 credentials in Vite env.
- Run before handoff:
  - `npm run lint`
  - `npm run test`
  - `npm run build`
  - browser smoke at desktop and mobile widths
  - Google OAuth browser smoke:
    - unauthenticated UI shows only the Google login action;
    - OAuth redirects through Supabase and returns to the app;
    - authenticated top bar/session state changes to signed in;
    - sign-out clears authenticated UI state;
    - email/password/magic-link controls are absent;
  - BE-15 clarification browser smoke once implemented
  - GA4 activation smoke only when GA4 is explicitly enabled
