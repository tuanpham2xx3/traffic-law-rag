# BM25 Location-Lock Owner Approval Request

Status:

```text
phase17_approval_validated / controlled_canary_ready / production_default_not_promoted
```

Candidate:

```text
bm25_validity_location_locked_candidate
```

Control, production default, and rollback:

```text
bm25_safe_router
```

## Decision Requested

Approve planning and implementation of a controlled canary for `bm25_validity_location_locked_candidate`.

This approval request does not approve:

- production default promotion.
- 100% traffic.
- hybrid/vector rollout.
- replacing `bm25_safe_router` as rollback.

## Phase 15 Evidence

Compared with `bm25_safe_router`:

- Overall R@10: `0.829 -> 0.973`.
- Exact citation R@10: `0.815 -> 1.000`.
- Validity R@10: `0.882 -> 0.971`.
- Wrong top-1 exact citation: `78 -> 0`.
- Pass-to-fail regressions: `0`.
- Validity regressions: `0`.
- Source verification proxy: `1.0`.
- Shadow warm p95 ratio: `0.989`.
- Shadow warm p99 ratio: `1.065`.
- Answer hygiene decision: `candidate_answer_hygiene_pass`.

Frozen evidence artifacts:

```text
data/laws/eval/bm25_validity_location_locked_ablation/
data/laws/eval/bm25_validity_shadow_gate_location_locked/
data/laws/eval/bm25_validity_answer_hygiene_gate_location_locked/
```

## Canary Scope

Initial canary scope is intentionally narrow:

- exact citation queries.
- validity/effectivity queries.
- queries that mention a legal document plus article/clause/point signals.

Do not include the full natural-scenario population until the candidate-specific canary gate passes and the owner approves a wider scope.

## Required Approval Fields

Owner approval must explicitly include:

- candidate: `bm25_validity_location_locked_candidate`.
- approval type: `canary_only`.
- maximum traffic percentage for this approval.
- observation window and minimum eligible request count.
- rollback route: `bm25_safe_router`.
- rollback owner.
- approved Phase 15 artifact fingerprints or commit hash.
- approved canary config fingerprint once the candidate-specific config exists.

Generic Phase 10 `--owner-approved` or deployment evidence with `runtime_default_candidate=true` is not valid approval for this BM25 candidate.

## Blockers Before Live Canary

Live canary remains blocked until owner approval is supplied and the gate remains passing.

Implemented and passing:

- candidate-specific canary config supports `bm25_validity_location_locked_candidate`.
- feature flag or kill switch can route immediately back to `bm25_safe_router`.
- candidate-specific canary gate verifies retrieval shadow, answer-shadow, redaction, latency, and rollback.
- answer-shadow uses `ProductionRuntime.answer()` with real or replayed contexts.
- artifact/log redaction scan is real, not hardcoded.
- latency gate includes warm p95/p99 absolute values and p95/p99 control ratios.

Approval artifact:

```text
data/laws/eval/bm25_location_locked_canary/controlled_canary_owner_approval.json
```

Approved canary config fingerprint:

```text
27e0fb116397bfc8809372978c08d25d88d2b6e1ce170a79d3ff882c693f7b5c
```

Phase 16 gate output:

```text
data/laws/eval/bm25_location_locked_canary/
```

Current gate decision:

```text
phase16_location_locked_ready_for_controlled_canary
```

Current approval check:

```text
owner_approval_valid=True
```

All Phase 17 gate checks pass. This approval is canary-only and does not approve production default promotion.

## Planned Runtime Flags

Suggested names for the canary implementation:

```text
RAG_RETRIEVER_DEFAULT=bm25_safe_router
RAG_RETRIEVER_CANARY=bm25_validity_location_locked_candidate
RAG_CANARY_ENABLED=true
RAG_CANARY_PERCENT=5
RAG_CANARY_SCOPE=exact_citation,validity,legal_citation
RAG_CANARY_KILL_SWITCH=false
```

If there is no eligible live traffic yet, run in shadow mode:

```text
served_retriever=bm25_safe_router
candidate_shadow_retriever=bm25_validity_location_locked_candidate
```

## Stop Conditions

Pause or rollback immediately if any occur:

- wrong top-1 exact citation count exceeds `0`.
- pass-to-fail regression count exceeds `0`.
- validity regression count exceeds `0`.
- answer hygiene fails.
- internal terms leak on response surface.
- citation outside context or unsupported claim appears.
- warm p99 ratio exceeds the approved budget.
- fallback/ambiguous citation handling silently returns a confident legal answer.
- kill switch or rollback rehearsal fails.

## Next Decision

The next valid decision is controlled canary observation using the bounded canary config. Production default promotion remains a later, separate owner decision after successful canary evidence.
