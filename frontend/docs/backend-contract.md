# Backend Integration Contract

The frontend must integrate with the FastAPI production API without embedding
provider keys or replacing backend retrieval/runtime logic.

## Hosts

Production host split:

```text
Public app:  hoidapgiaothong.pqt69.site
Public API:  apihoidapgiaothong.pqt69.site
Ops API:     opshoidapgiaothong.pqt69.site
```

The browser frontend must call only the public API endpoints. Operations
endpoints are not part of the public frontend.

## Session

`POST /v1/session`

Request:

```json
{
  "turnstile_token": "browser-token",
  "action": "chat_session"
}
```

Response:

```json
{
  "csrf_token": "per-session-token",
  "expires_at": 1780000000.0
}
```

Backend behavior:

- Requires exact allowed `Origin`.
- Validates Turnstile server-side.
- Checks Turnstile hostname and action.
- Sets a host-only, Secure, HttpOnly, SameSite=Lax session cookie.
- Stores only session/token hashes.

Frontend requirements:

- Use `credentials: "include"` for real API calls.
- Keep the CSRF token in memory.
- Send CSRF token as `X-CSRF-Token` on chat admission.
- Recreate session on expiry or `401`.
- Never expose Turnstile secret or session signing secret.

`DELETE /v1/session`

- Requires the exact allowed `Origin`, session cookie, and `X-CSRF-Token`.
- Returns `204` and clears the locked host-only cookie.
- Revokes the session persistently and cancels queued requests.
- Repeating deletion with the same signed, unexpired cookie remains `204`.

## Supabase Auth

First-release frontend authentication is Google-only through Supabase OAuth.

Frontend requirements:

- Use Supabase browser auth with PKCE.
- Start login with `signInWithOAuth({ provider: "google" })`.
- Do not render email/password, magic-link, phone, anonymous, or custom
  credential login controls.
- Do not ask the user to type an email address for authentication.
- After OAuth callback/session detection, keep only the Supabase access token in
  memory for backend `Authorization: Bearer ...` calls.
- Do not send Google OAuth client secrets, Google ID tokens directly from the
  browser, or provider-specific profile payloads to the backend.
- Sign-out must call Supabase `signOut`.

## Ask

`POST /v1/ask`

Headers:

```text
Content-Type: application/json
X-CSRF-Token: <csrf_token>
```

Request:

```json
{
  "conversation_id": "server-conversation-id-or-omitted-for-new-chat",
  "idempotency_key": "stable-client-message-id",
  "message": "current user question"
}
```

Constraints enforced by backend:

- Authenticated anonymous session.
- Valid CSRF token.
- Exact CORS origin.
- `message` required.
- The browser must not send prior-message `context`.
- The backend owns server-built context and memory.
- Session RPM and daily limits.
- Queue saturation returns `429`.

Clarification follow-up request:

```json
{
  "conversation_id": "server-conversation-id",
  "idempotency_key": "stable-client-message-id",
  "message": "user clarification reply or new question",
  "clarification_id": "clarification-id",
  "clarification_action": "answer"
}
```

Allowed `clarification_action` values are `answer`, `cancel`, and
`new_question`.

Accepted response:

```json
{
  "request_id": "safe-request-id",
  "event_url": "/v1/requests/{request_id}/events"
}
```

Status: `202 Accepted`.

## Request Status

`GET /v1/requests/{request_id}`

Response:

```json
{
  "request_id": "safe-request-id",
  "status": "accepted|needs_clarification|completed|failed|refused",
  "result": {}
}
```

Use this as fallback/polling if SSE disconnects or browser support is limited.

## SSE Events

`GET /v1/requests/{request_id}/events`

Use `EventSource` with credentials. Only the owning session may subscribe.

The backend emits progress using a single SSE event name:

```text
status
```

The JSON payload includes both lifecycle `status` and UI `stage`. See
`frontend/docs/backend-progress-contract.md` for the authoritative progress
snapshot contract.

`needs_clarification`, `completed`, `refused`, and `failed` snapshots may include
payload data. The frontend must treat `needs_clarification` as an intermediate
assistant state, not as a final legal answer.

Expected final payload shape:

```json
{
  "ok": true,
  "request_id": "safe-request-id",
  "status": "completed",
  "answer": "verified final answer",
  "citations": ["chunk-id-1"],
  "source_verdict": "passed",
  "retriever_variant": "rule_router-selected-variant",
  "router_variant": "rule_router",
  "safe_trace_id": "safe-trace-id",
  "meta": {
    "retrieved_chunk_ids": ["chunk-id-1"],
    "source_verification": {},
    "route_decision": {},
    "rollback_used": false
  },
  "error": null
}
```

The frontend should also tolerate richer citation/source objects:

```json
{
  "id": "chunk-id",
  "title": "document title",
  "provision": "Article/provision",
  "effective_date": "YYYY-MM-DD",
  "verifier_status": "passed",
  "excerpt": "bounded excerpt"
}
```

Expected clarification payload shape:

```json
{
  "status": "needs_clarification",
  "request_id": "safe-request-id",
  "conversation_id": "server-conversation-id",
  "clarification": {
    "clarification_id": "clarification-id",
    "round": 1,
    "intent": "speeding_penalty",
    "slot": "vehicle_type",
    "question": "Ban dang di xe gi?",
    "choices": [
      { "value": "motorcycle", "label": "Xe may" },
      { "value": "car", "label": "O to" },
      { "value": "unknown", "label": "Toi khong biet" }
    ]
  }
}
```

## Feedback

Planned endpoint:

`POST /v1/feedback`

Frontend payload should be bounded and explicit:

```json
{
  "message_id": "assistant-message-uuid",
  "rating": "like",
  "categories": ["helpful"],
  "comment": "optional bounded comment"
}
```

Feedback is authenticated and message-scoped. The frontend must not send user id,
conversation id, model id, task role, JWT claims, provider metadata, request
status payloads, or fabricated message ids.

## Error Mapping

- `400`: invalid message/payload, keep composer content and explain correction.
- `401`: session missing/expired, recreate session.
- `403`: Turnstile/CSRF/CORS rejected, show security/configuration message.
- `429`: rate limit or queue full, show retry guidance.
- `503`: runtime/provider unavailable, fail closed with retry later message.
- Network/SSE error: preserve conversation and allow retry.

## Commercial Plans

Plan/pricing display is backend-owned. The frontend should use
`GET /v1/plans` for upgrade modal cards and `GET /v1/account/plan` for the
authenticated user's current plan and entitlements. See
`frontend/docs/backend-commercial-contract.md` for the BE-17A/BE-17B contract.
`questions_per_day` and `priority_queue` are enforced by backend; FE uses
entitlements for display and UX hints only.

## Security Boundaries

- No browser API key.
- No Gemini/provider SDK calls from browser.
- No Assistant Cloud.
- No browser-authored conversation history persistence.
- Authenticated history is server-backed and owner-scoped.
- No operations endpoints in public UI.
- No hidden web fallback or unapproved source fallback.

## Known Backend Gaps

The frontend should code to the target contract above, but keep these current
backend implementation gaps in mind during separate UI/UX development:

- `POST /v1/feedback` is documented but not currently implemented.
- Queue saturation is documented to return `Retry-After`, but the current local
  backend may return `429` without that header.
- Operations endpoints beyond `/ops/health` are not part of this public FE and
  may not exist yet.

The UI must degrade gracefully when these backend pieces are absent.
