# Phase 5 graph/validity summary

- Gold cases: `87`
- Phase 5 candidates: `8`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_baseline`
- Best candidate variant: `routed_rankdepth_typed_budget2`
- Phase 5 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.736 | 0.803 | 0.977 | 0.666 | 40.848 | 55.073 |
| `bm25_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 13.695 | 46.715 |
| `routed_rankdepth_typed_budget2` | 0.621 | 0.684 | 0.828 | 0.441 | 26.523 | 91.253 |

## Phase 5 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 6 | 0.000 | 0.000 | 0.833 | 0.000 |
| `bm25_safe_router` | 6 | 0.000 | 0.000 | 0.500 | 0.000 |
| `routed_rankdepth_typed_budget2` | 6 | 0.000 | 0.000 | 0.500 | 0.000 |

## Gate

| Gate | Value |
|---|---:|
| `baseline_variant` | `bm25_safe_router` |
| `research_reference_variant` | `bm25_baseline` |
| `candidate_variant` | `routed_rankdepth_typed_budget2` |
| `selection_split` | `validation` |
| `candidate_subset_cases` | `8` |
| `candidate_subset_improved` | `False` |
| `candidate_subset_chunk_recall_gain` | `0.0` |
| `candidate_subset_gain_gate` | `False` |
| `newly_fixed_count` | `0` |
| `newly_fixed_cases` | `[]` |
| `candidate_fix_gate` | `False` |
| `overall_all_recall_not_lower` | `False` |
| `overall_chunk_recall_not_lower` | `False` |
| `overall_doc_recall_not_lower` | `True` |
| `overall_mrr_not_lower` | `False` |
| `overall_empty_result_not_higher` | `True` |
| `new_regression_count` | `3` |
| `zero_new_regressions` | `False` |
| `noise_mean_within_budget` | `True` |
| `noise_p95_within_budget` | `True` |
| `expansion_provenance_complete` | `True` |
| `latency_p95_ms` | `91.25269996002316` |
| `latency_p95_ratio` | `1.9533834825250622` |
| `latency_gate` | `True` |
| `phase5_passed` | `False` |
