s# Backend requirement: one-time answer feedback

## Goal

Feedback for an assistant answer must be accepted at most once per authenticated user and backend assistant message.

The frontend disables the like/dislike controls after one successful action, but the backend must still enforce this rule because clients can call the API directly.

## Scope

Endpoint:

- `POST /v1/feedback`

Primary identity:

- `user_id` from the authenticated session
- `message_id` / backend assistant message id

## Required behavior

1. Store only one primary rating per `(user_id, message_id)`.
2. Primary rating is one of:
   - `like`
   - `dislike`
3. If feedback already exists for `(user_id, message_id)`, the backend must not create another primary rating.
4. Recommended response for duplicate rating:
   - return `409 Conflict` with a stable error code such as `feedback_already_submitted`; or
   - return `200 OK` idempotently with the existing rating if the product wants silent duplicate handling.
5. Do not allow users to submit feedback for messages they do not own or cannot access.
6. Do not trust client-provided user identifiers.
7. Keep the existing validation for allowed categories and max comment length.

## Database recommendation

Add a unique constraint or unique index:

```sql
unique (user_id, message_id)
```

If feedback details are stored separately from the primary rating, keep the primary rating unique and let optional detail updates attach to the existing feedback row.

## Frontend expectation

The frontend currently:

- disables like/dislike while feedback is sending;
- disables both like and dislike after one successful `liked` or `disliked` state;
- allows retry only if the previous feedback request failed.

Backend enforcement is still required for correctness.
