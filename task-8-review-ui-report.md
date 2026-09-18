# Task 8 sealed holdout v2 review UI adaptation

Updated `scripts/build_sealed_holdout_v2_review.py` to retain the Task 8 queue and Task 5 decision contract while presenting all 60 provisional cases in the established Gold150 review format.

- All 60 cases are rendered; 31 required reviews are visibly split into 19 audit-flagged cases and 12 deterministic samples.
- Sticky controls provide all, pending, flagged, sample, risk, and reject filters plus required-review progress.
- Review state persists in `localStorage` under a candidate-ID-specific key.
- Cards include question, expected answer, required facts, complete citation evidence, safe PDF/page links, OCR excerpts, and both audit-pass verdicts/reasons.
- Decisions support approve, risk, reject, and edit. Edit requires non-empty `corrected_fields`; every required decision requires a note before export.
- Export remains compatible with `validate_decisions` (`case_id`, `verdict`, `note`, `corrected_fields`, `requires_revalidation`). Optional-case reviews remain local and do not weaken the required-ID export gate.

Verification:

- Focused TDD: `pytest -q tests/test_build_sealed_holdout_v2_review.py` → 10 passed.
- Integrated holdout checks: `python -m pytest tests/test_audit_sealed_holdout_v2.py tests/test_build_sealed_holdout_v2_review.py tests/test_holdout_v2_validation.py -q` → 31 passed.
- Real artifact: 60 cards, 31 required, 19 flagged, 12 sampled, and zero `file%3A` links.
- No candidate YAML or audit JSONL content was changed.

## Round 1 review fixes

- Persistence is now namespaced by a deterministic SHA-256 fingerprint of the full candidate cases and sorted required-review IDs. A regenerated or different review cannot restore decisions written by an older page merely because it reuses a case ID.
- A single client-side `decisionValidity` predicate now controls both progress and export. A required review counts as valid only when it has a verdict, a nonblank note, and, for edits, valid non-array, nonempty `corrected_fields` JSON. The progress text explicitly reports invalid/incomplete cases.
- Added regressions proving candidate variants generate distinct storage namespaces and that progress/export share the complete validity predicate. Optional cards remain visible, filterable, and locally persistent without entering the required export.
