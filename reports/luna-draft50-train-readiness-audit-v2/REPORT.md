# TRAIN readiness audit ? Luna draft 50

**Status: NOT_TRAIN_READY.** The 50 question rows pass only the draft shape/token contract. They are not admitted.

## Current counts

- Draft questions: 50
- Exact source units: 50
- Article families represented: 41 (a diversity concern, not a standalone admission gate; 50 source units are distinct)
- Instruments represented: 13
- Source hash/span/PDF-page binding: 50/50 pass
- Output schema/token gate: 50/50 pass
- Expected answer text exactly matches its required fact: 50/50
- Semantic question review and negative review: not complete (0 reviewed negatives)
- New TRAIN admissions: 0
- Authorized TRAIN slots from all33 preflight: 0

## Blocking gates

The all33 preflight remains `STOP_PREREQUISITE_GATE_FAILED`: the atomic answer-unit denominator is not semantically reviewed; semantic component closure is incomplete; coverage allocation is not passed; and the proposed split is not frozen for authoring. Existing inventory counts are structural spans, not certified atomic facts. Do not bypass these gates by relabeling the current draft batch.

## Required sequence

1. Review the answer-unit denominator and table/form scope.
2. Close amendment, duplicate-fact, and overlapping-span relations; quarantine unresolved effects.
3. Recompute coverage allocation from the reviewed units.
4. Freeze the new leakage-safe split.
5. Re-review this batch against exact sources, then review 100 zero-fact negatives and run admission.

TRAIN332 remains unchanged at 332 queries / 1,041 pairs. The draft batch does not certify current law and has not been trained or promoted. No 9Router calls were made.
