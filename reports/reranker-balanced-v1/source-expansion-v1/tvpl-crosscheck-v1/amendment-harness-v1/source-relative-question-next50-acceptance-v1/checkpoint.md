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
