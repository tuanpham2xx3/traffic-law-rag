# TRAIN readiness audit — corrected 50-question draft, checkpoint v5

**Status: NOT_TRAIN_READY.** Question/fact review is complete for this bounded draft. The global all33 denominator, semantic relation closure, authoring split, runtime positives, and zero-fact negatives are not complete.

## 50-question draft

- Latest package: `reports/luna-draft50-output-v11/`.
- 50/50 source-slot bindings and draft schema/token checks pass.
- Independent question/fact review: 50/50 pass. Gold/validation/test were not inspected.
- The previous v7 file contained 12 literal `?` substitutions inside Vietnamese words. Derivatives v9–v11 correct the text. The old shape checker did not detect those substitutions; shape PASS is not semantic acceptance.
- Runtime chunk alignment for this question revision is not certified. Previously observed alignment remains 6 exact / 5 manual / 39 absent from the then-current runtime corpus.
- Reviewed zero-fact negatives: 0/100. New TRAIN admissions: 0.

## Fail-closed preflight

The latest `all33_wave_authoring_preflight --count 50` remains `STOP_PREREQUISITE_GATE_FAILED`; authorized slots: **0**. Baseline lineage passes. Atomic answer-unit completeness, semantic component closure, allocation/coverage, and split freeze remain false. Do not change these flags or use the bounded-draft release as admission authority.

TRAIN332 is unchanged at 332 queries / 1,041 pairs. No model was retrained or promoted.

## Source-unit review and audit

Latest self-review derivative: `reports/all33-slot-semantic-review-batch-v7/`.

- 130/7,827 structural candidate spans received a Codex semantic receipt.
- Current receipts: 80 eligible, 26 need atomization, 4 need context, 2 need table review, 1 needs relation context, 3 relation-quarantined, 5 source-quality quarantined, 9 excluded.
- 409 additional candidates remain in the manually screened queue; 7,697 structural candidates have no manual semantic receipt. This is not a completed denominator.
- An independent reviewer audited 94 earlier receipt/packet bindings and raised two atomization disagreements plus two uncertain cases. The adjudication is recorded in `reports/all33-slot-semantic-review-batch-v6/`; the auditor could not re-open the underlying Markdown/PDF at the pinned paths, so this does not certify raw-source fidelity.
- TT40 Articles 1 and 2 are recorded as an overlapping semantic component; TT73 rows carry an explicit instrument-level allocation lock. Neither is admitted.
- 340 unresolved relation records remain in the global component artifact.

## Next gates

1. Complete the semantic denominator and independently review source-unit dispositions.
2. Close exact amendment, duplicate-fact, and overlap components; unresolved effects remain quarantined.
3. Recompute allocation and freeze the new split.
4. Bind positives to intended runtime chunks; create and independently review 100 zero-fact negatives.
5. Admit only when the actual admission harness passes every gate.
