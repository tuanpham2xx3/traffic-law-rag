# Question-pool controller plan

## Objective

Build a source-relative TRAIN pool through exact source, bounded-unit, semantic-label, runtime-token, split-witness, and protected-scope gates. Keep Gold/validation/test isolated. TRAIN admission does not certify current legal validity, whole-corpus coverage, or model-training completion.

## Latest checkpoint: merged150-r7

- Current pointer: `reports/question-pool-controller-v2/current-controller.json` -> `current-merged150-r7`.
- The r7 wave added **50/50 TRAIN questions**. Current total: **148 TRAIN questions / 150 lifecycle rows**, with the 2 reviewed r6 blockers preserved; **755 pairs** (148 positive, 607 negative), maximum pair **268/384 tokens**.
- New questions cover **4 PDFs and 12 articles**: ND-166 (32), Law TTATGTDB part 2 (12), TT-11 (4), and Law Đường bộ (2). This is not broad coverage of all 37 source PDFs; ND-166 is 64% of this batch.
- Every new question has one required fact, one positive, and five distinct cross-topic negatives. Positive source-unit overlap and normalized passage overlap with current TRAIN are both 0. Exact split/protected checks covered 54 source units in 5 source groups; no exact Gold-family overlap or validation/test conflict was found.
- Source checks bind each row to the admitted source unit, base corpus chunk, Markdown hash, PDF hash, and physical page bounds. Physical PDF counts: ND-166 40, Law TTATGTDB part 2 61, Law Đường bộ 69, TT-11 4. Images were **not** visually re-reviewed; do not claim page-image verification.
- 19 queries were narrowly rewritten because the authored wording named a subject supplied only by an implied heading. Original wording and reason are retained on each derivative row; facts and source text were not rewritten. One point d/đ candidate was kept out of this batch for manual locator review.
- Two earlier r6 rows remain blocked: `unified37-b02-b-006` (bounded Silver-unit gap) and `unified37-b02-a-031` (Appendix I family mismatch). Neither was reused or silently promoted.
- Preflight and publish simulation passed; actual current-controller verifier passed with one current registry entry and no issues. Targeted tests: **16 passed**. Provider calls: 0; Gold/test text unopened; no OCR rerun, model training, or model promotion.
- Review artifact: `reports/question-pool-controller-v2/merged150-r7/review.html`. Machine-readable receipt: `reports/question-pool-controller-v2/merged150-r7/run-result.json`.

## Next work

1. Before authoring the next questions, inventory the unselected source-authored questions and all admitted source units by document, article, and distinct proposition. Do not use question count or chunk count as semantic coverage.
2. The current source-authored pool contains only 93 drafts; r7 used 50. Check the remaining candidates for source-unit uniqueness, document balance, Gold/heldout overlap, and exact split witnesses. If fewer than 52 additional eligible propositions remain, author new questions from other admitted source groups rather than paraphrasing or reusing the same passages.
3. Keep the 200–250 TRAIN count as a working target, not a quota. There are 52 more admissions to reach 200; add only independently supported propositions. Current r7 covers four PDFs, so broaden source-group/document coverage before another concentrated ND-166 wave.
4. Preserve source-group isolation. Do not use Gold/test text or move an amendment-connected component between splits. Maintain at least two verified negatives per question; five is the current batch target, not a reason to label partial evidence negative.
5. Keep the two r6 blockers separate. For `unified37-b02-b-006`, prepare a hash-pinned question-scoped source-unit revision without mutating the Silver ledger. For `unified37-b02-a-031`, correct the Appendix I family mapping and rejudge with a new exact witness; never reuse the Article 29 witness.
6. After TRAIN coverage is stable, run separate train-readiness gates: independent validation/test, baseline/learning curve, export parity, and resource checks. Do not call the current pool train-ready or claim a trained model.

## Target and split policy

- Working target: **200–250 distinct source-supported TRAIN questions**, subject to proposition inventory and leakage-safe split feasibility. Never fabricate or paraphrase only to reach the count.
- Count TRAIN, validation, and test separately. Keep Gold and heldout protected; verify exact hashes and split membership before any use.
- Assign source groups and relation components to one split before question authoring. Keep amendment-connected instruments together. Never split individual questions, passages, chunks, or paraphrases from the same source group across TRAIN/validation/test.
- Report coverage at physical PDF part, legal instrument/relation group, and distinct answer proposition levels. Classify form-only appendices separately; do not force them into the train pool.
- LLM-generated/judged data, if ever reintroduced by a later user decision, remains Silver until its raw response, actual model wire, packet hashes, and independent source/label gates pass. Current r7 provenance is Codex-only.

## Stop condition

The r7 batch is complete at **50 newly admitted + 2 previously blocked**, with the current pointer verified at **148 TRAIN / 150 lifecycle / 755 pairs**. The next batch may publish only after its own exact source, labels, runtime pair, split, protected-scope, duplicate, and manifest gates pass. Admission alone is not model training or full project completion.
