# Luna draft 50 TRAIN readiness audit v9

## Decision

**NOT_TRAIN_READY; 0/50 admitted.** The 50 rows remain source-bound drafts only. They were authored before the all33 split freeze and cannot be backdated into a new split. They also still lack certified runtime positive chunk alignment and two reviewed zero-fact negatives per question.

## Progress since v8

- Independent audit checked 90 receipts in batches v22-v24 and verified all source, quote, offset, and packet hashes. An immutable adjudication overlay narrows 5 `needs_context` items to `eligible` facts and clarifies one reason.
- Added 17 source-bound semantic reviews from 17 previously uncovered unprotected instruments. Cumulative receipts: **547/7,827**. At least one receipt now exists in all 32 unprotected instruments, which is document presence only.
- Effective disposition counts after the adjudication overlay: 432 eligible, 26 needs_context, 42 needs_atomization, 5 quarantine_relation, 7 quarantine_source_quality, 5 needs_source_quality, 2 needs_table_review, 4 needs_relation_context, 24 exclude. Self-review remains non-independent.
- Remaining without manual receipt: **7,280**. Unresolved relation records: **340**.

## Gate

The read-only preflight remains `STOP_PREREQUISITE_GATE_FAILED` with **0 authorized TRAIN slots**. Split proposal/audit and baseline lineage integrity pass; allocation/coverage targets, complete semantic denominator, relation closure, and frozen authoring split do not.

TRAIN332 remains unchanged. No model training/promotion, question admissions, or provider calls occurred. No current-law validity is certified. Continue reviewing exact source units and relation targets; do not generate another question batch until preflight grants explicit slots.
