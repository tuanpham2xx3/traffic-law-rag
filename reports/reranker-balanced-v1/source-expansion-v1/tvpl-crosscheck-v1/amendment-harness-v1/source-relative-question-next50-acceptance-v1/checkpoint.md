# Next 50 question checkpoint — status after TRAIN admission v2

Source-relative question review: **50/50 PASS**; 50 unique source families; overlap with the 74 earlier authored families: 0. Provider calls: 0; reviewer: Codex `/root`.

The exact P1 core split did not contain the new-source rows (0/50), but the complete `train-split-v2` and its source-relative expansion had exact source/chunk witnesses. These rows were initially quarantined pending labels, then promoted in the separate source-relative admission v2 after exact-source, eligibility, protected-scope, pair384, positive, and negative reviews passed.

## Current source-relative reranker TRAIN package

- New questions admitted: **50**.
- New verified positives: **50**.
- New independently reviewed zero-fact negatives: **100** (two per question).
- Prior train queries preserved: **132**; combined: **182 queries / 591 pairs**.
- Exact source chunk rows promoted: **595** across 50 new families.
- Pair384: 150 new candidates; truncation: 0.
- Gold / heldout / validation / test overlap: **0 / 0 / 0 / 0**.
- V72 active question controller updated: **no**; rows added: **0**.

Admission package: [`source-relative-question-next50-train-admission-v2`](../source-relative-question-next50-train-admission-v2/report.md).

## Limits and next step

Topic coverage remains **6/9** planned buckets, with licensing and transport overrepresented. Do not present this batch as balanced. Negatives are verified cross-question passages, not production-retriever hard negatives. The dataset is admitted; the reranker model has **not** been retrained or promoted. Current-law validity is **not** certified. Next, freeze this data revision and run the controlled train/validation learning-curve experiment without touching locked evaluation data.


## New source-relative 50-question draft checkpoint (2026-11-03)

This is a separate draft wave built from nine pinned source editions; it does not alter the previously admitted 50-query package or the V72 controller.

- Draft packet: `../source-relative-question-wave-v6-question-review-v6/`; review UI: `../source-relative-question-wave-v6-question-review-v6/review.html`.
- 50 distinct family candidates were drafted; 17 out-of-domain/unresolved raw drafts were invalidated and replaced. Full Vietnamese diacritics pass; max query-passage pair is 211/384 tokens.
- Source/runtime transcript exact alignment: 30/50. The other 20 remain blocked; do not admit them based on paraphrase or metadata.
- PDF check: 50 rows reviewed, 48 quote/fact passes, 2 blocked; 49 rendered pages and 7 text-layer rows have hash-pinned evidence under `../source-relative-question-wave-v6-pdf-verification-v2/`. Both manifests verify with zero integrity errors.
- Q016 citation corrected to TT-14-2025-BXD in this derivative. Q017 is blocked pending an OCR/source revision (`thiết kể` vs PDF p.37 `thiết kế`); Q050 is blocked because its fact/quote is from a different provision than the cited passage.
- No negatives, split assignment, or TRAIN admission. New admissions=0; V72 remains 66. All nine source editions remain unapproved and quarantined. Provider calls=0; reviewer Codex.

**Gate: STOP_NOT_MET for source alignment and TRAIN admission.** Next action is a new hash-pinned source/chunk correction for the 20 alignment mismatches and Q017, then rejudge affected rows; Q050 needs a corrected fact/query mapping. Do not train or count this batch as ready-to-train until exact source, label, protected-scope, negative, and split gates pass.
