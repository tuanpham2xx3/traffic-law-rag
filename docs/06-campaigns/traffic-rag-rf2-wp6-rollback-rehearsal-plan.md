# RF2 WP6 Rollback Rehearsal Plan

Status: `ready_for_wp6_decision_gate`

## Scope

This is a rehearsal plan only. It does not start canary traffic and does not
change production defaults.

Candidate: `framework_scenario_candidate`

Rollback target: `bm25_safe_router`

## Rollback Command Contract

For any canary package derived from RF2, rollback means restoring the serving
retriever to:

```text
RETRIEVER_VARIANT=bm25_safe_router
```

Production defaults must remain:

```text
default retriever = bm25_safe_router
rollback retriever = bm25_safe_router
live canary enabled = false
```

## Kill Switch

The canary package must include a kill switch that stops candidate exposure
without a code deploy. The kill switch target is `bm25_safe_router`.

## Abort Criteria

Abort and rollback on any of these observations:

- exact citation regression;
- validity/date error;
- unsupported issue answer;
- cross-issue citation reuse;
- redaction violation;
- answer hygiene leak;
- p95 latency over approved threshold.

## Owner Confirmation

Before any later canary campaign starts, the owner must confirm:

- the RF2 owner-reviewed gold set is still the active basis;
- canary traffic remains disabled before launch;
- rollback target is `bm25_safe_router`;
- kill switch has been rehearsed in a non-production setting.

## Legal RAG Constraint

Each answered issue must keep its own evidence. A citation for issue A must not
be used to conclude issue B.
