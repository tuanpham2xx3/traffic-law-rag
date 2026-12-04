# TRAIN readiness audit — corrected 50-question draft

**Status: NOT_TRAIN_READY.** This derivative has corrected and independently reviewed question wording, but it is still a draft and is not admitted to TRAIN.

## What passed

- 50/50 rows bind to the pinned source slot and required fact.
- 50/50 pass the draft schema and tokenizer/pair-length check.
- Independent question-to-fact review: 50/50 pass. The reviewer did not inspect Gold, validation, or test.
- Literal `?` substitutions in Vietnamese words were found in 12 questions in the earlier v7 derivative, despite its prior report claiming diacritics were complete. The latest derivative corrects those 12 and has no malformed internal question marks.
- The corrected query file is `reports/luna-draft50-output-v11/questions.jsonl`; its SHA-256 is `d59377d82f3d44e7600a349663cacf94b4d89a03d43c0907148132365a67cf39`.

## Still blocking TRAIN

- The real all33 preflight still returns `STOP_PREREQUISITE_GATE_FAILED`, with **0 authorized TRAIN slots**.
- Atomic answer-unit denominator review is incomplete; semantic component closure is incomplete; allocation/coverage gates do not pass; the new split is not frozen.
- Reviewed zero-fact negatives: 0/100. No negative candidate set has been admitted.
- Runtime-chunk alignment is not certified for this revision. The earlier runtime audit found only 6 exact quote matches, 5 requiring manual alignment, and 39 source instruments/documents absent from the then-current runtime corpus.
- Independent review covered question/fact wording only. It did not certify source PDF authenticity, current legal validity, negatives, split safety, or TRAIN admission.

TRAIN332 remains unchanged at 332 queries / 1,041 pairs. No model was retrained or promoted.

## Current all33 semantic review progress

The latest bounded source-unit review is `reports/all33-slot-semantic-review-batch-v3/`:

- 94 of 7,827 structural candidate spans have a Codex self-review receipt.
- 60 are currently judged atomic/eligible; 18 need atomization; 3 need context; 1 needs table review; 1 needs relation context; 3 are relation-quarantined; 3 are source-quality quarantined; 5 are excluded.
- 445 additional manually screened candidates remain in the current screening queue. These figures do not certify the 7,827-span denominator.
- Review receipts are self-review, not independent legal certification. All rows remain `train_admitted=false`.

There are 340 unresolved relation records in the existing component closure. Protected or unresolved effects remain quarantined; do not promote rows by changing status flags.

## Next required sequence

1. Complete and independently verify semantic unit dispositions, including table/form context.
2. Close exact amendment, duplicate-fact, and overlap components; quarantine unresolved effects.
3. Recompute allocation and coverage from that reviewed denominator.
4. Freeze a new leakage-safe split before any new question authoring/admission.
5. Align positive passages to the intended training chunks, mine and independently review 100 zero-fact negatives for this batch, then run the admission harness.
6. Admit only if every real gate passes; otherwise retain the draft and report the exact blocker.
