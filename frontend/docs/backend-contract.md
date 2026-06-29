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
  "conversation_id": "client-generated-id",
  "idempotency_key": "client-generated-id",
  "message": "current user question",
  "context": [
    { "role": "user", "content": "bounded prior user message" },
    { "role": "assistant", "content": "bounded prior assistant answer" }
  ]
}
```

Constraints enforced by backend:

- Authenticated anonymous session.
- Valid CSRF token.
- Exact CORS origin.
- `message` required.
- `context` is an array.
- Context roles are only `user` or `assistant`.
- Latest six context messages maximum.
- 4,000 context characters maximum.
- Session RPM and daily limits.
- Queue saturation returns `429`.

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
  "status": "accepted|completed|failed|refused",
  "result": {}
}
```

Use this as fallback/polling if SSE disconnects or browser support is limited.

## SSE Events

`GET /v1/requests/{request_id}/events`

Use `EventSource` with credentials. Only the owning session may subscribe.

Required event types:

```text
accepted
queued
retrieving
verifying_sources
generating
verifying_answer
completed
refused
failed
```

Current local backend may emit only `accepted` and `completed`; the frontend must
still support all event names because the production contract includes all of
them.

`completed`, `refused`, and `failed` events may include final payload data.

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

## Feedback

Planned endpoint:

`POST /v1/feedback`

Frontend payload should be bounded and explicit:

```json
{
  "requestId": "safe-trace-or-request-id",
  "rating": "accepted|reported",
  "categories": ["accepted_answer"],
  "comment": "optional bounded comment"
}
```

If feedback endpoint is not available yet, the UI must not break. It may show
local acknowledgement and surface controlled failure if the request is rejected.

## Error Mapping

- `400`: invalid message/context, keep composer content and explain correction.
- `401`: session missing/expired, recreate session.
- `403`: Turnstile/CSRF/CORS rejected, show security/configuration message.
- `429`: rate limit or queue full, show retry guidance.
- `503`: runtime/provider unavailable, fail closed with retry later message.
- Network/SSE error: preserve conversation and allow retry.

## Security Boundaries

- No browser API key.
- No Gemini/provider SDK calls from browser.
- No Assistant Cloud.
- No upstream persistence.
- No raw server-side chat retention by default.
- No operations endpoints in public UI.
- No hidden web fallback or unapproved source fallback.

## Known Backend Gaps

The frontend should code to the target contract above, but keep these current
backend implementation gaps in mind during separate UI/UX development:

- `POST /v1/feedback` is documented but not currently implemented.
- The target SSE contract includes all progress events, but the current local
  backend may emit only `accepted` and `completed`.
- Queue saturation is documented to return `Retry-After`, but the current local
  backend may return `429` without that header.
- Operations endpoints beyond `/ops/health` are not part of this public FE and
  may not exist yet.

The UI must degrade gracefully when these backend pieces are absent.
