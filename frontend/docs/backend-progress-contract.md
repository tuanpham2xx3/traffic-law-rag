# Backend Progress Contract

Date: 2026-07-02

This document describes the BE-16 request progress contract for the frontend.
The backend does not stream partial legal answers or raw provider tokens.
Progress events only carry safe metadata.

## Ask Admission

`POST /v1/ask` returns `202 Accepted` after a request is admitted to the
backend queue.

Example:

```json
{
  "request_id": "uuid",
  "event_url": "/v1/requests/uuid/events",
  "conversation_id": "uuid-or-null",
  "status": "accepted",
  "stage": "queued",
  "queue": {
    "position": 1,
    "estimated_wait_seconds": 0
  }
}
```

`estimated_wait_seconds` is nullable and approximate. Treat it as a hint, not a
promise.

## Polling Snapshot

`GET /v1/requests/{request_id}` returns the same safe snapshot shape used by
SSE.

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

Use polling as the fallback when EventSource is unavailable, disconnected, or
the browser reloads.

## SSE Stream

`GET /v1/requests/{request_id}/events` uses Server-Sent Events.

Important: the event name is always `status`.

```text
event: status
data: {"request_id":"uuid","status":"processing","stage":"generating","queue":{"position":null,"estimated_wait_seconds":null},"updated_at":1780000000.0}
```

The backend sends the current snapshot immediately on connect. On reconnect,
the frontend can open the same `event_url` and receive the latest known state,
including terminal results if the request has already finished.

## Status Enum

`status` is the stable backend lifecycle state:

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

Do not use `status` for UI progress labels beyond coarse lifecycle handling.

## Stage Enum

`stage` is the frontend progress state:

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

Suggested UI labels:

```text
queued: Dang xep hang
retrieving: Dang truy xuat nguon
verifying_sources: Dang kiem tra nguon
generating: Dang tao cau tra loi
verifying_answer: Dang kiem tra cau tra loi
needs_clarification: Can bo sung thong tin
completed: Da hoan tat
refused: Khong the tra loi an toan
failed: Xu ly that bai
expired: Yeu cau het han
cancelled: Yeu cau da huy
rejected: Yeu cau bi tu choi
```

## Terminal Payloads

Terminal statuses:

```text
completed
refused
failed
expired
cancelled
rejected
```

Terminal SSE events include `result`.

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

Only display final answer text after `status === "completed"`. Do not display
partial legal claims just because `stage === "generating"`.

## Retry Behavior

Queue full:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3

{"detail":"queue full"}
```

Rate or quota limit:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 60

{"detail":"rate limited"}
```

Provider unavailable:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 300

{"detail":"provider unavailable"}
```

For `429`, `503`, and network/SSE errors, preserve the composer text and show a
retry affordance using `Retry-After` when present.

## Safety Rules

Progress responses must not include user question text, prompt text, raw
retrieved chunks, provider payloads, provider traces, stack traces, API keys,
session cookies, or CSRF tokens.

The frontend should treat missing `stage` as an older-backend fallback and may
derive synthetic progress from `status`, but new deployments should prefer
backend-provided `stage`.
