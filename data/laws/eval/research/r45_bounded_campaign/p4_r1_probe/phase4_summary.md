# Phase 4 targeted rerank summary

- Gold cases: `87`
- Phase 4 candidates: `5`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_baseline`
- Best candidate variant: `bm25_top50_no_rerank`
- Phase 4 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.736 | 0.803 | 0.977 | 0.666 | 41.492 | 56.525 |
| `bm25_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 13.585 | 45.118 |
| `bm25_top50_no_rerank` | 0.655 | 0.711 | 0.828 | 0.616 | 13.734 | 45.746 |
| `lexical_overlap_rerank` | 0.563 | 0.638 | 0.799 | 0.440 | 37.456 | 82.176 |
| `phrase_overlap_rerank` | 0.644 | 0.716 | 0.828 | 0.586 | 75.546 | 148.422 |
| `location_field_boost_rerank` | 0.563 | 0.655 | 0.810 | 0.479 | 47.951 | 96.869 |
| `hybrid_lexical_location_rerank` | 0.586 | 0.665 | 0.816 | 0.516 | 86.706 | 170.791 |

## Phase 4 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 4 | 0.000 | 0.000 | 1.000 | 0.000 |
| `bm25_safe_router` | 4 | 0.250 | 0.250 | 1.000 | 0.036 |
| `bm25_top50_no_rerank` | 4 | 0.250 | 0.250 | 1.000 | 0.036 |
| `lexical_overlap_rerank` | 4 | 0.500 | 0.500 | 1.000 | 0.113 |
| `phrase_overlap_rerank` | 4 | 0.750 | 0.750 | 1.000 | 0.542 |
| `location_field_boost_rerank` | 4 | 0.750 | 0.750 | 1.000 | 0.111 |
| `hybrid_lexical_location_rerank` | 4 | 0.750 | 0.750 | 1.000 | 0.292 |
