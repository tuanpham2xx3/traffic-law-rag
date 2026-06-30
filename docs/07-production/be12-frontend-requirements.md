# BE-12 frontend requirements

This document captures frontend work required by BE-12 so it can be assigned to
a separate frontend agent without reopening the backend security plan.

## Scope

BE-12 is split into two frontend-relevant slices:

- **BE-12A:** update feedback UI/API payloads to use authoritative,
  authenticated, message-scoped Supabase feedback.
- **BE-12B:** add optional sanitized GA4 analytics with consent/opt-out.

Do not implement GA4 during BE-12A unless the backend BE-12B contract has been
merged.

## Existing state to change

The current frontend feedback flow is request-oriented and uses legacy labels:

- UI states such as `accepted` / `reported`.
- Categories such as `accepted_answer` / `user_reported_answer`.
- `submitFeedback` sends `request_id` and currently includes both `requestId`
  and `request_id`.

BE-12 requires message-scoped product feedback tied to the authenticated
assistant message stored in Supabase.

## BE-12A feedback API contract

Use:

```http
POST /v1/feedback
Authorization: Bearer <supabase-user-jwt>
X-CSRF-Token: <anonymous-session-csrf>
Cookie: __Host-traffic_rag_session=<session>
Content-Type: application/json
```

Preferred body:

```json
{
  "message_id": "assistant-message-uuid",
  "rating": "like",
  "categories": ["helpful"],
  "comment": "optional short text"
}
```

Rules:

- `message_id` must be the backend/Supabase assistant message ID.
- `rating` is exactly `like` or `dislike`.
- `categories` is optional but, when sent, must use only:
  - `helpful`
  - `incorrect`
  - `outdated_law`
  - `wrong_citation`
  - `unclear`
  - `irrelevant`
- `comment` is optional and may be sent only after the user explicitly submits
  the detail form.
- Do not send `user_id`, `conversation_id`, `model_id`, `task_role`, raw JWT
  claims, request status payloads, provider metadata, or any hidden internal
  identifiers beyond the required `message_id`.
- During migration, the backend may temporarily accept `request_id`; the FE
  should prefer `message_id` as soon as the backend returns it.

## Feedback UX behavior

- Thumbs-up immediately writes `{rating: "like"}`.
- Thumbs-down immediately writes `{rating: "dislike"}` and then may open an
  optional reason/comment form.
- Closing the optional form must not undo the rating.
- Clicking the other rating updates the existing feedback row instead of
  creating a duplicate.
- Retry UI may retry the same payload; backend idempotency is by
  `(user_id, message_id)`.
- If feedback write fails, do not remove the assistant answer and do not emit
  analytics. Show a local retry/failure state only.

Suggested local UI states:

```text
idle
sending
liked
disliked
detail_sending
failed
```

## Message identity requirements

- The frontend must preserve backend `message_id` for assistant messages loaded
  from `/v1/conversations/{conversation_id}/messages`.
- For newly completed answers, the frontend must use the assistant `message_id`
  returned by backend status/SSE/polling once BE exposes it.
- BE-12A backend exposes both `message_id` and `assistant_message_id` in the
  terminal `/v1/requests/{request_id}` and SSE result for completed answers.
- If a newly completed answer does not yet expose a backend assistant
  `message_id`, disable feedback for that answer or show a non-blocking
  "feedback unavailable" state. Do not fabricate message IDs for feedback.

## BE-12B GA4 analytics contract

Status 2026-06-30: implemented locally in the React frontend. Production still
needs the public GA4 measurement ID configured and a deployed browser smoke test
that confirms opt-in loads GA4, opt-out does not, and chat/feedback still work
when GA4 is blocked. Use
`docs/07-production/be12b-ga4-production-activation.md` as the production
activation checklist.

GA4 is optional and must be disabled by default until BE-12B is explicitly
enabled.

Allowed public env/config only:

```text
VITE_GA4_ENABLED
VITE_GA4_MEASUREMENT_ID
```

Required consent behavior:

- No GA4 script load or event emission before consent.
- User opt-out disables all GA4 calls.
- Chat, auth, history, ask, and feedback must continue working when GA4 is
  blocked, absent, or disabled.

Allowed events:

```text
chat_started
question_submitted
answer_completed
answer_feedback
feedback_detail_sent
```

Allowed parameters:

```text
answer_completed:
  status
  model_family
  cache_hit

answer_feedback:
  rating
  has_reason
  model_family
  response_status

feedback_detail_sent:
  rating
  category_count
```

Forbidden GA4 payload fields:

- chat text;
- feedback comments;
- legal citations/excerpts;
- email, phone, name, or other direct identifiers;
- Supabase JWT, refresh token, or JWT claims;
- Supabase user ID;
- `request_id`, `message_id`, `conversation_id`, `safe_trace_id`;
- provider project/key/model raw labels beyond sanitized `model_family`;
- provider request/response payloads;
- free-text categories or arbitrary user input.

Feedback GA4 rule:

- Emit `answer_feedback` only after `/v1/feedback` succeeds.
- Emit `feedback_detail_sent` only after optional detail succeeds.
- If GA4 fails, do not retry with richer payloads and do not roll back the
  authoritative backend feedback.

## Frontend files likely touched

- `frontend/src/App.tsx`
- `frontend/src/lib/api.ts`
- `frontend/src/types.ts`
- `frontend/src/lib/analytics.ts` (new for BE-12B)
- `frontend/src/lib/analytics.test.ts` (new for BE-12B)
- `frontend/src/lib/api.test.ts`

## Frontend acceptance tests

BE-12A:

- Feedback sends `message_id`, `rating`, and allowlisted categories only.
- Feedback never sends raw user IDs, conversation IDs, model IDs, task roles, or
  free-text comment unless the user submits the optional detail form.
- Like/dislike update the same assistant message state without deleting the
  answer.
- Feedback is disabled or clearly unavailable when no backend assistant
  `message_id` exists.

BE-12B:

- GA4 is disabled by default.
- No GA4 event fires before consent.
- GA4 payload validator rejects forbidden keys and free text.
- Feedback analytics fires only after backend feedback success.
- Chat and feedback still work when GA4 is blocked or throws.
- Production activation browser smoke is available as
  `npm run test:e2e:analytics` from `frontend/` when the deployed or local
  bundle was built with `VITE_GA4_ENABLED=true` and a real
  `VITE_GA4_MEASUREMENT_ID`.
