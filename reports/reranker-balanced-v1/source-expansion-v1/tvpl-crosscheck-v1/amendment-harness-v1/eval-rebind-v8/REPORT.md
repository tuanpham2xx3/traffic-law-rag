# Evaluation candidates v8

Gate: **PASS_EVAL_CANDIDATES**

- 50/50 cases: 38 evidence rerank cases, 12 no-evidence controls.
- 500 candidates (10/case): 60 positives, 100 Codex-reviewed easy negatives, 340 unlabeled retrieval candidates.
- Every mined distractor family is distinct and disjoint from positive families. Multiple exact positives may legitimately share the same canonical article family.
- All required facts are bound; no TRAIN family is used.
- Pair384/tokenizer-v2: 60/60 positive passages expose every exact quote.
- `train_admitted=false`: held-out evaluation only.
