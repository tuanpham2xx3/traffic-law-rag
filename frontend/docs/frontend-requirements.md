# Frontend Requirements

This document is the handoff spec for developing the Traffic RAG UI/UX as a
separate frontend project while staying compatible with the FastAPI backend.

## Scope

Build a public, source-grounded legal RAG chat application for Vietnamese road
traffic law questions.

The first release is a light-theme-only conversational product. Do not add dark
mode, autonomous agent tools, file-system actions, deployment actions, hidden web
search, provider SDK calls in the browser, or a separate Next.js/Express server.

## Stack

- React + Vite + TypeScript.
- Tailwind CSS.
- shadcn-style owned components using Radix primitives where useful.
- `@assistant-ui/react` primitives/custom-runtime foundation.
- Lucide icons only when an icon clarifies a concrete action or state.
- Static production build served by FastAPI.

## Required User Flows

1. Anonymous session start.
   - In mock/local mode, the UI may bypass Turnstile with mock state.
   - In real API mode, the UI must obtain a Cloudflare Turnstile token using
     action `chat_session` before calling `/v1/session`.
   - Store the returned CSRF token only in browser memory.

2. Conversation management.
   - Create new conversation.
   - Rename conversation.
   - Delete conversation.
   - Search local conversation history.
   - Persist anonymous history in browser IndexedDB only.
   - Generate deterministic titles from the first user question. Do not call an
     LLM to title threads.

3. Chat request.
   - Send the current user message plus bounded recent context.
   - Context limit: latest 6 user/assistant messages and at most 4,000
     characters total.
   - Send idempotency key scoped to the user action.
   - Show accepted/queued/progress states before final reveal.

4. Verified answer reveal.
   - Do not display raw Gemini/provider tokens.
   - Do not show a partial legal claim before backend verification.
   - Reveal only a final `completed` answer, or a controlled `refused`/`failed`
     state.

5. Source inspection.
   - Show inline citation markers in assistant answers.
   - Provide an inspectable source panel.
   - Display document title, provision/chunk id, effective date when available,
     verification/source verdict, excerpt when available, and safe trace id.

6. Feedback.
   - Provide accept/helpful and report/problem actions for assistant answers.
   - Store content only when the user explicitly submits feedback.
   - Do not store raw user questions server-side by default.

7. Error and recovery states.
   - `401`: session missing/expired, prompt user to recreate session.
   - `403`: CSRF/CORS/Turnstile rejected, show configuration/session message.
   - `429`: queue full or rate-limited, show retry guidance and `Retry-After`
     when present.
   - `503`: runtime/provider unavailable, explain controlled fail-closed state.
   - Offline/SSE disconnect: preserve local conversation and allow retry.

## Required Screens and Regions

- Full-height responsive chat workspace.
- Collapsible desktop sidebar.
- Mobile conversation drawer.
- Top bar with product identity, API/mock mode, source-panel toggle.
- Session/security status band.
- Message timeline.
- Multiline composer with send and local stop/cancel.
- Source/citation panel.
- Disclaimer visible near the composer.
- Empty state with useful sample questions.

## Design Rules

- Light theme only for P10.14.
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

## Accessibility Requirements

- Keyboard reachable sidebar, composer, source panel, message actions, and drawer.
- No nested interactive controls.
- Icon-only buttons require accessible labels and tooltips.
- Session/progress/error updates must use appropriate live regions.
- Focus must move predictably in mobile drawer and rename input.
- Reduced-motion fallback must avoid essential information being animation-only.

## Local Development Rules

- Default local mode may use mock SSE data and no secrets.
- Real API mode requires:
  - `VITE_TRAFFIC_RAG_API_BASE`
  - `VITE_TURNSTILE_SITE_KEY`
- Run before handoff:
  - `npm run lint`
  - `npm run test`
  - `npm run build`
  - browser smoke at desktop and mobile widths.
