# Question-pool controller plan

## Objective

Move the pinned 100-question source-relative pool through exact source, bounded-unit, label, pair-length, split-witness, and protected-scope gates. Admit only rows that pass every gate. Do not call this whole-corpus coverage, current-law certification, or model-training completion.

## Latest checkpoint: merged100-r6

- Current pointer: `reports/question-pool-controller-v2/current-controller.json` -> `current-merged100-r6`.
- All 50 remaining questions were reviewed against pinned source text and 35 cited PDF page images. PDF pages were rendered for visual verification only; OCR was not rerun and source Markdown/PDF bytes were not edited.
- 48/50 passed unit, semantic-label, 384-token, exact split-witness, and protected-scope gates. Current total: **98/100 TRAIN questions**, **455 pairs** (98 positive, 357 negative), maximum pair length **376/384 tokens**.
- 2/50 remain source-reviewed but blocked: `unified37-b02-b-006` (no bounded Silver unit; gap proposal only) and `unified37-b02-a-031` (ND-156 Appendix I family mismatch; Article 29 witness cannot be reused).
- Controller verifier PASS; targeted regression tests: 27 passed. Provider calls: 0. Gold/test text: unopened. No model was trained or promoted.
- Immutable r5 artifacts and the 100-question parent were byte-checked unchanged.

## Next steps for the two blocked rows

1. For `unified37-b02-b-006`, prepare a hash-pinned, question-scoped source-unit revision proposal from the existing source quote; do not mutate the pinned Silver ledger. Rejudge the fact/unit mapping, then rerun exact split and protected-scope admission.
2. For `unified37-b02-a-031`, use a corrected Appendix I family/source-group candidate, create an exact split witness and protected-scope binding, and rejudge the candidate labels. Never reuse the Article 29 witness. This is a parser-family correction, not an OCR correction.
3. Publish a new controller revision only if all gates for a row pass. Otherwise preserve the row as blocked and keep current r6 authoritative.
4. After this pool is stable, evaluate the separate train-readiness gates: independent validation/test, source-family coverage, and training/parity/resource checks. Admission to TRAIN is not evidence that training has run.

## Target size and split policy

- Do not cap the project at 200 questions. Working target: **200–250 distinct TRAIN questions** after source and label gates. Since r6 has 98 TRAIN rows, this means roughly 102–152 additional admitted questions if the eligible source propositions support them; do not fabricate questions to hit the count.
- Count validation and test separately from TRAIN. Keep the existing independent validation set and protected Gold/test data out of training; verify their exact hashes and current split status before use. Create a separate locked test set only from source groups not used by TRAIN or validation.
- Assign each `source_group_id` and relation component to exactly one split before authoring questions. Keep amendment-connected instruments together. Do not random-split individual questions, passages, paraphrases, or chunks across TRAIN/validation/test.
- Audit coverage at three levels: physical PDF part, legal instrument/relation group, and distinct answer proposition. The 24 PDFs with no direct question are not an automatic quota: prioritize substantive road-law sources, amendment sources, then fees/procedures; treat form-only/appendix material only when it contains useful answerable rules. Report eligible versus excluded PDFs and why.
- Reassess the 200–250 TRAIN target after proposition inventory and split feasibility. If there are not enough independent source groups for leakage-safe validation/test, reduce the target or report the gate as unmet; never relax group separation to reach a headline count.

## Stop condition

This r6 review batch is complete at **48 admitted + 2 explicitly blocked**. Do not claim 50/50 admission. The two blockers can move only through the source-unit and appendix-family revisions above; do not remove their gates to reach a round number.
