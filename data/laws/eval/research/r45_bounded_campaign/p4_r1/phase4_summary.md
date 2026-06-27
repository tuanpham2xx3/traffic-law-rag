# Phase 4 targeted rerank summary

- Gold cases: `87`
- Phase 4 candidates: `5`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_baseline`
- Best candidate variant: `routed_phrase_rerank`
- Phase 4 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.736 | 0.803 | 0.977 | 0.666 | 46.560 | 70.645 |
| `bm25_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 13.816 | 47.387 |
| `routed_phrase_rerank` | 0.655 | 0.722 | 0.828 | 0.595 | 41.331 | 132.791 |
| `routed_location_rerank` | 0.621 | 0.699 | 0.828 | 0.561 | 30.044 | 63.835 |
| `routed_hybrid_rerank` | 0.644 | 0.711 | 0.828 | 0.587 | 46.344 | 142.299 |

## Phase 4 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 4 | 0.000 | 0.000 | 1.000 | 0.000 |
| `bm25_safe_router` | 4 | 0.250 | 0.250 | 1.000 | 0.036 |
| `routed_phrase_rerank` | 4 | 0.750 | 0.750 | 1.000 | 0.542 |
| `routed_location_rerank` | 4 | 0.750 | 0.750 | 1.000 | 0.111 |
| `routed_hybrid_rerank` | 4 | 0.750 | 0.750 | 1.000 | 0.292 |
