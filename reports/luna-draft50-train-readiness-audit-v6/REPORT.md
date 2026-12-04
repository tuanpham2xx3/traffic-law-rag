# TRAIN readiness audit — corrected 50-question draft, checkpoint v6

**Status: NOT_TRAIN_READY.** The 50 questions are source-bound, pass schema/token validation, and pass independent question/fact wording review. They are not admitted because all33 prerequisite gates and the positive/negative runtime-pair work are still incomplete.

## Draft batch

- Current questions: `reports/luna-draft50-output-v11/questions.jsonl`.
- Source-slot/hash/page binding: 50/50. Shape/token check: 50/50.
- Independent question/fact wording review: 50/50 pass; reviewer did not inspect Gold, validation, or test.
- Twelve literal `?` character substitutions found in the earlier v7 wording were corrected in later derivatives. The shape checker alone had not caught them.
- Runtime-chunk alignment is not certified for this revision. Reviewed zero-fact negatives: 0/100. New TRAIN admissions: 0.

## Actual preflight

`py -3.12 -m tools.data.all33_wave_authoring_preflight --count 50` returns `STOP_PREREQUISITE_GATE_FAILED`, with **0 authorized slots**. Baseline lineage passes. Atomic-unit completeness, semantic component closure, allocation/coverage, and split freeze remain false. TRAIN332 remains unchanged at 332 queries / 1,041 pairs; no model was retrained or promoted.

## Semantic source-review progress

Latest derivative: `reports/all33-slot-semantic-review-batch-v10/`.

- 166 / 7,827 structural candidate spans have a self-review disposition (2.12%).
- 109 eligible, 29 need atomization, 5 need context, 2 need table review, 1 needs relation context, 3 relation-quarantined, 7 source-quality quarantined, 10 excluded.
- 373 candidates remain in the current manually screened queue; 7,661 structural spans have no manual semantic receipt.
- Independent review covered only the first 94 receipts and only checked packet/hash consistency and semantic labels; pinned Markdown/PDF files were unavailable to that reviewer. The subsequent 72 dispositions are Codex self-review.
- TT40 scope overlap is explicitly grouped for component closure. TT73 rows carry an instrument-level lock. Neither change authorizes admission.
- 340 unresolved global relation records remain.

## Next gates

1. Complete and independently verify unit dispositions and semantic atomization.
2. Close exact amendment, duplicate-fact, and overlapping-span components; quarantine unresolved effects.
3. Recompute allocation and freeze the new split before authoring.
4. Bind positives to intended runtime chunks; create and independently review 100 zero-fact negatives.
5. Admit only if the real admission harness passes every gate.
