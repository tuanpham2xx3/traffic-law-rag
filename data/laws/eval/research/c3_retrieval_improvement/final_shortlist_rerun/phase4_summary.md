# Phase 4 targeted rerank summary

- Gold cases: `87`
- Phase 4 candidates: `6`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_baseline`
- Best candidate variant: `routed_intent_rerank`
- Phase 4 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.736 | 0.803 | 0.977 | 0.666 | 45.336 | 63.336 |
| `bm25_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 14.990 | 50.649 |
| `bm25_top50_no_rerank` | 0.655 | 0.711 | 0.828 | 0.616 | 15.339 | 53.009 |
| `lexical_overlap_rerank` | 0.563 | 0.638 | 0.799 | 0.440 | 40.750 | 88.576 |
| `phrase_overlap_rerank` | 0.644 | 0.716 | 0.828 | 0.586 | 81.908 | 168.140 |
| `location_field_boost_rerank` | 0.563 | 0.655 | 0.810 | 0.479 | 51.923 | 99.544 |
| `hybrid_lexical_location_rerank` | 0.586 | 0.665 | 0.816 | 0.516 | 92.700 | 181.147 |
| `routed_phrase_rerank` | 0.655 | 0.722 | 0.828 | 0.595 | 44.637 | 127.016 |
| `routed_location_rerank` | 0.621 | 0.699 | 0.828 | 0.561 | 31.238 | 67.462 |
| `routed_hybrid_rerank` | 0.644 | 0.711 | 0.828 | 0.587 | 49.647 | 148.309 |
| `routed_intent_rerank` | 0.678 | 0.734 | 0.828 | 0.630 | 17.869 | 54.152 |

## Phase 4 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 5 | 0.000 | 0.000 | 1.000 | 0.000 |
| `bm25_safe_router` | 5 | 0.200 | 0.200 | 1.000 | 0.029 |
| `bm25_top50_no_rerank` | 5 | 0.200 | 0.200 | 1.000 | 0.029 |
| `lexical_overlap_rerank` | 5 | 0.400 | 0.400 | 1.000 | 0.090 |
| `phrase_overlap_rerank` | 5 | 0.600 | 0.600 | 1.000 | 0.433 |
| `location_field_boost_rerank` | 5 | 0.600 | 0.600 | 1.000 | 0.089 |
| `hybrid_lexical_location_rerank` | 5 | 0.600 | 0.600 | 1.000 | 0.233 |
| `routed_phrase_rerank` | 5 | 0.600 | 0.600 | 1.000 | 0.433 |
| `routed_location_rerank` | 5 | 0.600 | 0.600 | 1.000 | 0.089 |
| `routed_hybrid_rerank` | 5 | 0.600 | 0.600 | 1.000 | 0.233 |
| `routed_intent_rerank` | 5 | 0.600 | 0.600 | 1.000 | 0.262 |
