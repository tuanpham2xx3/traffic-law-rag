# Source-relative next50 V4 — TRAIN admission

## Result

- New questions admitted: **50**; prior questions preserved: **132**; combined: **182**.
- New pairs: **50 positive + 100 verified negative = 150**; combined pairs: **591**.
- Exact source-family chunk rows promoted: **595** across **50** new families.
- Split isolation: Gold 0, heldout 0, validation 0, test 0 overlap.
- Provider calls: 0. Reviewer: Codex `/root`.

## Scope limits

- This is a source-relative reranker training-data admission, not model training or model promotion.
- This does not add active question rows to the V72 question controller.
- Current-law validity is not certified.
- Topic allocation remains concentrated in 6/9 planned buckets; do not present this batch as topic-balanced.
- Negatives are verified cross-question passages and are not claimed to be hard negatives from production retrieval.

## Receipts

- `question-independent-reviews.jsonl`: exact question/fact/source re-review.
- `domain-reviews.jsonl`: road-traffic scope review.
- `negative-independent-reviews.jsonl`: 100 fact-by-fact negative verdicts.
- `protected-scope-audit.json` and `split-isolation-audit.json`: protected-family and exact split checks.
- `train.jsonl` and `training-pairs.jsonl`: current 182-query/591-pair derived training package.
