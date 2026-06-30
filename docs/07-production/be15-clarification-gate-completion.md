# BE-15 Clarification Gate Completion Report

Date: 2026-06-30

## Status

BE-15 is implemented and locally verified.

This closes the first backend release of the pre-RAG clarification gate:

- deterministic intent/slot catalog for high-impact traffic-law intents;
- backend-owned `needs_clarification` API response before final RAG quota and
  queue admission;
- encrypted durable pending clarification state;
- owner-scoped Supabase repository and migration;
- resolved-query admission after a clarification reply;
- safe clarification counters in ops metrics;
- rollback flag with existing BE-11/BE-14 path preserved.

The optional external classifier remains disabled by default and is deferred.

## Verification evidence

Automated tests:

```text
py -3 -m pytest -q tests/production/test_clarification_gate.py tests/production/test_production_config.py tests/production/test_p10_15_monitoring.py
37 passed

py -3 -m pytest -q tests/production
213 passed

py -3 -m pytest -q
527 passed in 85.33s (0:01:25)
```

Docker PostgreSQL database gate:

```text
Docker server: 28.3.0
Migrations 001-006: applied cleanly
BE-15 RPC probe: pending -> ready -> completed
Migration 006 reapply: MIGRATION_006_REAPPLY_OK
```

## Delivered artifacts

- `config/clarification_intents.yaml`
- `supabase/migrations/202606300006_be15_clarification_gate.sql`
- `traffic_rag/intake/*.py`
- `traffic_rag/repositories/clarification.py`
- `traffic_rag/api/app.py`
- `traffic_rag/config.py`
- `traffic_rag/monitoring/__init__.py`
- `tests/production/test_clarification_gate.py`
- `tests/production/test_clarification_repository.py`

## Key behavior

- A cataloged request with missing user facts returns `needs_clarification`.
- That branch does not call the final-answer provider and does not admit the
  RAG queue.
- A clarification reply merges normalized user facts and admits exactly one
  resolved query to the existing answer pipeline.
- Pending slot state is encrypted and owner-scoped.
- Deterministic clarification can run even when the final-answer provider
  breaker is open; the ready branch still checks the breaker before admission.

## Rollback

Set:

```text
TRAFFIC_RAG_CLARIFICATION_ENABLED=false
```

Rollback bypasses the intake gate and preserves the existing backend-owned
context path. Pending clarification rows must not be reinterpreted as legal
answers.

## Remaining out of scope

- Managed Supabase production migration execution.
- Optional external classifier and classifier cache.
- Full frontend UX polish for choice buttons and cancel/new-question actions.
