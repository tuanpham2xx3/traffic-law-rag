# Luna draft 50 TRAIN readiness audit v10

## Decision

**NOT_TRAIN_READY; 0/50 admitted.** The existing Luna questions remain drafts authored before the all33 split freeze. Runtime positive alignment and the required reviewed negatives are also incomplete.

## Progress in this checkpoint

- Independent semantic review completed 50 new source-bound candidate rows across 31 unprotected instruments. All 50 source hashes, quote hashes and exact source offsets matched; integrity errors: 0.
- New dispositions: 30 eligible narrow facts, 17 requiring relation context, and 3 excluded.
- A separate independent audit of prior receipts corrected five overstrict `needs_context` labels and clarified one reason.
- Cumulative review receipts: **597/7,827**. Remaining without manual semantic receipt: **7,230**. Effective dispositions after overlays: eligible462; needs_context26; needs_atomization42; quarantine_relation5; quarantine_source_quality7; needs_source_quality5; needs_table_review2; needs_relation_context21; exclude27.

## Gate

Latest preflight remains `STOP_PREREQUISITE_GATE_FAILED`, with **0 authorized TRAIN slots**. Allocation/coverage targets, complete semantic denominator, semantic relation closure, and a frozen authoring split remain absent. **340 relation records remain unresolved.**

TRAIN332 remains unchanged. No questions were generated or admitted, no model training/promotion occurred, and no provider was called. Current-law validity is not certified.
