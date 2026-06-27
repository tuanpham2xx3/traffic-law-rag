# Phase 4 targeted rerank summary

- Gold cases: `87`
- Phase 4 candidates: `5`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_baseline`
- Best candidate variant: `routed_intent_rerank`
- Phase 4 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.736 | 0.803 | 0.977 | 0.666 | 40.549 | 54.875 |
| `bm25_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 14.495 | 51.458 |
| `routed_intent_rerank` | 0.678 | 0.734 | 0.828 | 0.630 | 16.766 | 51.347 |

## Phase 4 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 4 | 0.000 | 0.000 | 1.000 | 0.000 |
| `bm25_safe_router` | 4 | 0.250 | 0.250 | 1.000 | 0.036 |
| `routed_intent_rerank` | 4 | 0.750 | 0.750 | 1.000 | 0.327 |
