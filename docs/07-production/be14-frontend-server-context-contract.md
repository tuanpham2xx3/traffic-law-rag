# BE-14 frontend contract — server-built conversation context

Status 2026-06-30: implemented locally.

The frontend must not build or submit conversation context. In history-enabled
production, `/v1/ask` accepts only the current message, the conversation ID, and
an idempotency key. The backend owns conversation context assembly from
encrypted Supabase history.

BE-14B adds deterministic backend memory compaction. This does not change the
frontend request contract: compacted memory is read and decrypted only by the
backend, and dislike feedback can cause linked active memory to be disputed.

## `/v1/ask` request body

Allowed fields:

```json
{
  "conversation_id": "uuid or omitted for a new conversation",
  "idempotency_key": "stable client message id",
  "message": "current user question"
}
```

Do not send:

- `context`
- previous chat messages
- model ID, task role, user ID, or any provider routing fields

If a non-empty `context` field is sent while history is enabled, the backend
rejects the request with `422 client context disabled`.

## Frontend implementation note

- `frontend/src/lib/api.ts` omits `context` from ask requests.
- `frontend/src/lib/context.ts` and its client-side bounded-context test were
  removed intentionally.
- The optimistic local chat UI may still render local messages, but those
  messages are not authoritative model context.
