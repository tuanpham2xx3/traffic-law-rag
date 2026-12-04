# Luna 50 TRAIN readiness audit ? v8

## Decision

**NOT_TRAIN_READY; 0/50 admitted.** The user asked to continue until the batch meets the actual training gate. The current gate is still closed.

## Current evidence

- Luna v11: 50/50 source/shape/token checks and independent question-to-fact wording review pass. Runtime chunk-positive alignment is uncertified; reviewed zero-fact negatives are 0/100; admissions are 0.
- Preflight: `STOP_PREREQUISITE_GATE_FAILED`; authorized TRAIN slots: 0.
- Semantic review: 530/7,827 structural candidates have manual receipts. Current disposition counts include 420 eligible, 42 atomization, 28 context, 2 table, 1 relation-context, 3 relation quarantine, 12 source-quality quarantine/hold, and 22 excluded. 7,297 candidates remain without a manual receipt.
- The 364-item pre-screened candidate queue is empty; that queue was a subset and does not close the full denominator.
- 340 relation records remain unresolved; split remains unfrozen for authoring.
- Latest v24 artifact/input hash check errors: 0.
- TRAIN332 unchanged; no model retrain/promotion; provider calls: 0.

## Why not admitted

The 50 questions were drafted before the all33 split freeze and cannot be backdated into TRAIN. Even if they had been drafted after a freeze, they still lack exact runtime positive witnesses and reviewed negatives. The all33 preflight requires certified answer-unit denominator, semantic relation closure, passing allocation/coverage, and split frozen before authoring; it currently grants zero slots.

## Next step

Continue semantic review of the remaining 7,297 candidates; independently close or quarantine relation-affected scopes; derive allocation and freeze a new split. Then author a new batch only from authorized TRAIN slots, validate runtime positives and two reviewed zero-fact negatives per question, and run the admission verifier. No quota padding or protected-scope bypass.
