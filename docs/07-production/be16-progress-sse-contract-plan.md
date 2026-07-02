# BE-16 Progress SSE Contract Plan

Date: 2026-07-02

Status: implemented

Scope: make backend request progress observable for the frontend without
streaming raw Gemini tokens, prompts, user questions, provider payloads, or
unverified legal claims.

## Background

The current frontend can show progress labels such as queued, retrieving,
generating, and verifying, but the backend implementation is still coarse.
`POST /v1/ask` admits work into the in-process queue, the worker mostly moves
requests through `accepted -> processing -> terminal`, and
`GET /v1/requests/{request_id}/events` emits `event: status` snapshots when the
stored status changes.

The existing frontend contract document mentions stage-like SSE events, but the
current backend does not emit those event names. This creates a gap where the
frontend may need to fall back to polling or synthetic progress.

## Goals

- Preserve the existing safe final-answer model: no raw provider token stream.
- Let the frontend distinguish queue wait from active backend work.
- Keep polling and SSE semantically aligned.
- Avoid breaking existing lifecycle status transitions and idempotency behavior.
- Return controlled retry guidance for queue, quota, and provider saturation.
- Produce a dedicated frontend handoff document after backend implementation.

## Non-Goals

- Do not add Redis or an external queue for the initial single-VPS deployment.
- Do not increase `uvicorn_workers` above 1.
- Do not stream partial answer text before source and answer verification.
- Do not expose raw query text, prompt text, retrieved chunk text, provider
  traces, exception stack traces, or secret-bearing metadata.
- Do not promise an exact wait time before measured latency supports it.

## Contract Decision

Keep `status` as the backend lifecycle state:

```text
accepted
processing
clarification_pending
completed
refused
failed
expired
cancelled
rejected
```

Add a separate UI-oriented `stage` field:

```text
accepted
queued
retrieving
verifying_sources
generating
verifying_answer
needs_clarification
completed
refused
failed
expired
cancelled
rejected
```

Do not turn stage names into primary `status` values. The SQLite store, worker
transition rules, terminal-state logic, idempotency replay, and client polling
depend on stable lifecycle statuses.

Use `event: status` for SSE, with `status` and `stage` inside the JSON payload.
This matches the current backend event naming shape and avoids requiring the
frontend to listen to many event names.

Example non-terminal SSE payload:

```json
{
  "request_id": "uuid",
  "status": "processing",
  "stage": "generating",
  "queue": {
    "position": null,
    "estimated_wait_seconds": null
  },
  "updated_at": 1780000000.0
}
```

Example terminal SSE payload:

```json
{
  "request_id": "uuid",
  "status": "completed",
  "stage": "completed",
  "queue": {
    "position": null,
    "estimated_wait_seconds": null
  },
  "updated_at": 1780000001.0,
  "result": {
    "ok": true,
    "answer": "verified final answer",
    "citations": []
  }
}
```

## Backend Implementation Plan

### 1. Storage Migration

Update `traffic_rag/storage/sqlite.py` with a migration that adds nullable safe
progress fields to `request_status`:

```text
stage TEXT
stage_updated_at REAL
queue_position INTEGER
estimated_wait_seconds INTEGER
```

Add store methods:

- `update_request_stage(request_id, from_statuses, stage, queue_position=None,
  estimated_wait_seconds=None)`;
- update `get_request_status()` to return `stage`, `stage_updated_at`, and a
  normalized `queue` object;
- ensure old rows return a safe fallback stage derived from status.

The fallback mapping should be conservative:

```text
accepted -> queued
processing -> generating
clarification_pending -> needs_clarification
completed/refused/failed/expired/cancelled/rejected -> same value
```

### 2. Ask Admission

In `traffic_rag/api/app.py`, after `claim_request_for_active_session()` creates
a new request and before queue admission succeeds, keep lifecycle status as
`accepted`.

After successful queue admission:

- set `stage=queued`;
- include safe queue metadata in the accepted response when available:

```json
{
  "request_id": "uuid",
  "event_url": "/v1/requests/uuid/events",
  "conversation_id": "uuid-or-null",
  "status": "accepted",
  "stage": "queued"
}
```

Do not enqueue requests when quota, rate limit, queue full, or provider breaker
checks fail. Preserve current behavior:

- queue full: `429` with `Retry-After`;
- rate/quota limited: `429` with `Retry-After`;
- provider unavailable/breaker open: `503` with `Retry-After`.

### 3. Worker Stage Updates

In `ProductionState._worker_loop()`:

1. Item dequeued but not yet running:
   - transition lifecycle `accepted -> processing`;
   - set `stage=retrieving`.
2. Before runtime call:
   - if runtime remains a black box, set `stage=generating`.
3. After runtime returns but before terminal write:
   - set `stage=verifying_answer`.
4. On terminal transition:
   - set terminal-aligned stage:
     - `completed`;
     - `refused`;
     - `failed`;
     - `expired`;
     - `cancelled`.

If later work splits `runtime.answer()` into explicit retrieval, source
verification, generation, and answer verification steps, replace the coarse
updates with exact callbacks. BE-16 should not require a runtime refactor unless
tests show the coarse stages are misleading.

### 4. SSE Snapshot and Change Stream

Update `GET /v1/requests/{request_id}/events` so it:

- validates the owning session as today;
- sends the current snapshot immediately on connect;
- emits a new `event: status` whenever `status` or `stage` changes;
- includes terminal `result` for terminal statuses;
- ends after terminal event;
- keeps `sse_max_seconds`, `sse_event_max_bytes`, `sse_poll_interval`, and
  `sse_per_session` limits;
- continues to send keepalive comments for long waits.

Terminal statuses:

```text
completed
refused
failed
expired
cancelled
rejected
```

### 5. Polling Parity

Update `GET /v1/requests/{request_id}` to return the same snapshot shape as SSE
data:

```json
{
  "request_id": "uuid",
  "status": "processing",
  "stage": "generating",
  "queue": {
    "position": null,
    "estimated_wait_seconds": null
  },
  "updated_at": 1780000000.0,
  "result": {}
}
```

This endpoint remains the fallback when EventSource fails, disconnects, or the
browser reloads after request admission.

### 6. Queue Metadata Policy

Expose only bounded, non-sensitive queue metadata.

Initial acceptable fields:

```text
position: nullable integer
estimated_wait_seconds: nullable integer
```

For BE-16, `position` may be omitted or null if calculating it would require
unsafe queue inspection or unstable ordering. `estimated_wait_seconds` must be
treated as an estimate, not a promise. If no reliable estimate exists, return
null instead of a fake value.

Do not expose full queue depth per user request unless explicitly needed; use
ops metrics for operator-level queue depth.

## Test Plan

Add or update production tests for:

- newly admitted request reports `status=accepted`, `stage=queued`;
- worker updates stage before terminal status;
- polling returns `stage` and `queue` fields;
- SSE sends snapshot immediately after connect;
- SSE emits terminal payload for success;
- SSE emits terminal payload for refused/failed/runtime error;
- queue full still returns `429` and `Retry-After`;
- quota/rate limit still returns `429` and does not enqueue;
- provider breaker still returns `503` and does not enqueue;
- session revocation cancels queued work and terminal snapshot is safe;
- no raw user query, prompt, provider payload, stack trace, secret, or token
  appears in ask response, polling response, SSE response, or safe audit.

Recommended files to extend:

- `tests/production/test_phase2_worker_sse_budget.py`;
- `tests/production/test_production_storage_queue.py`;
- `tests/production/test_phase2_rate_limits.py`;
- `tests/production/test_session_revocation.py`.

## Frontend Handoff Deliverable

After BE-16 implementation and tests pass, create or update this frontend
handoff document:

```text
frontend/docs/backend-progress-contract.md
```

The document must include:

- `POST /v1/ask` accepted response shape;
- `GET /v1/requests/{request_id}` snapshot shape;
- `GET /v1/requests/{request_id}/events` SSE behavior;
- statement that SSE uses `event: status`;
- lifecycle `status` enum;
- UI `stage` enum;
- terminal statuses;
- sample non-terminal and terminal payloads;
- polling fallback guidance;
- queue full, rate limit, and provider unavailable examples;
- `Retry-After` handling rules;
- guidance that `estimated_wait_seconds` is nullable and approximate;
- UI label mapping for progress states;
- rule that final answer text is shown only after `status=completed`;
- rule that FE must not treat `stage=generating` as permission to display any
  partial legal claim.

Suggested FE implementation notes:

- update `frontend/src/lib/api.ts` to listen for `event: status`;
- derive UI progress from payload `stage`;
- keep synthetic progress only as a fallback for older backend responses with
  missing `stage`;
- keep polling fallback and timeout behavior;
- preserve composer text on `429`, `503`, and network/SSE errors.

## Rollout Order

1. Implement storage migration and safe snapshot helpers.
2. Set `stage=queued` at successful admission.
3. Add worker stage updates.
4. Update request polling response.
5. Update SSE snapshot/change behavior.
6. Add BE tests and run the focused production test slice.
7. Create `frontend/docs/backend-progress-contract.md`.
8. Update frontend API adapter and frontend tests in a separate FE pass.
9. Browser-smoke the real progress path once BE and FE are wired together.

## Acceptance Criteria

- BE responses remain safe and contain no raw sensitive content.
- Existing request lifecycle statuses remain backward compatible.
- Queue capacity remains 40 and max wait remains 20 seconds under the current
  VPS profile.
- Uvicorn worker count remains 1.
- SSE and polling expose the same status/stage snapshot.
- FE handoff docs exist before FE implementation begins.
- Focused BE tests pass.

Implementation result:

- Added SQLite progress fields and safe stage fallback.
- Kept lifecycle `status` separate from UI `stage`.
- Added queued admission metadata, worker stage updates, polling parity, and
  `event: status` SSE snapshots.
- Added frontend handoff docs at
  `frontend/docs/backend-progress-contract.md`.
- Verified with focused production tests on 2026-07-02.

## Risks and Mitigations

- Risk: frontend keeps listening to per-stage event names and misses backend
  progress.
  - Mitigation: document and implement `event: status` with `stage` in data.
- Risk: progress stages are stored as lifecycle statuses and break worker
  transitions.
  - Mitigation: keep `status` and `stage` separate.
- Risk: queue wait estimate becomes misleading.
  - Mitigation: allow null estimate; call it approximate in docs.
- Risk: SSE misses terminal result after reconnect.
  - Mitigation: send current snapshot immediately on connect.
- Risk: multi-worker deployment makes in-memory queue state inconsistent.
  - Mitigation: preserve `uvicorn_workers=1` until an external queue exists.
