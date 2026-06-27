# Phase 5 graph/validity summary

- Gold cases: `87`
- Phase 5 candidates: `9`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_baseline`
- Best candidate variant: `routed_article_budget2`
- Phase 5 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.736 | 0.803 | 0.977 | 0.666 | 61.229 | 80.638 |
| `bm25_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 21.075 | 72.995 |
| `bm25_plus_same_article_neighbors` | 0.368 | 0.408 | 0.753 | 0.324 | 100.021 | 193.068 |
| `bm25_plus_cross_ref_regex` | 0.609 | 0.672 | 0.799 | 0.478 | 78.621 | 136.223 |
| `bm25_plus_validity_effective` | 0.448 | 0.494 | 0.799 | 0.378 | 82.260 | 151.945 |
| `bm25_plus_doc_role_validity` | 0.460 | 0.510 | 0.833 | 0.391 | 87.382 | 182.417 |
| `bm25_graph_validity_combo` | 0.310 | 0.354 | 0.822 | 0.268 | 113.023 | 227.066 |
| `routed_validity_budget2` | 0.621 | 0.686 | 0.828 | 0.435 | 26.472 | 89.722 |
| `routed_article_budget2` | 0.632 | 0.697 | 0.828 | 0.534 | 22.143 | 69.826 |
| `routed_typed_budget2` | 0.632 | 0.697 | 0.851 | 0.436 | 31.358 | 113.923 |
| `routed_rankdepth_typed_budget2` | 0.621 | 0.684 | 0.828 | 0.441 | 41.154 | 151.100 |

## Phase 5 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 7 | 0.000 | 0.000 | 0.857 | 0.000 |
| `bm25_safe_router` | 7 | 0.143 | 0.143 | 0.571 | 0.071 |
| `bm25_plus_same_article_neighbors` | 7 | 0.143 | 0.143 | 0.357 | 0.143 |
| `bm25_plus_cross_ref_regex` | 7 | 0.143 | 0.143 | 0.357 | 0.036 |
| `bm25_plus_validity_effective` | 7 | 0.143 | 0.143 | 0.500 | 0.143 |
| `bm25_plus_doc_role_validity` | 7 | 0.143 | 0.190 | 0.643 | 0.157 |
| `bm25_graph_validity_combo` | 7 | 0.143 | 0.190 | 0.643 | 0.157 |
| `routed_validity_budget2` | 7 | 0.000 | 0.000 | 0.571 | 0.000 |
| `routed_article_budget2` | 7 | 0.000 | 0.000 | 0.571 | 0.000 |
| `routed_typed_budget2` | 7 | 0.000 | 0.000 | 0.714 | 0.000 |
| `routed_rankdepth_typed_budget2` | 7 | 0.000 | 0.000 | 0.571 | 0.000 |

## Gate

| Gate | Value |
|---|---:|
| `baseline_variant` | `bm25_safe_router` |
| `research_reference_variant` | `bm25_baseline` |
| `candidate_variant` | `routed_article_budget2` |
| `selection_split` | `validation` |
| `candidate_subset_cases` | `9` |
| `candidate_subset_improved` | `False` |
| `candidate_subset_chunk_recall_gain` | `-0.14285714285714285` |
| `candidate_subset_gain_gate` | `False` |
| `newly_fixed_count` | `0` |
| `newly_fixed_cases` | `[]` |
| `candidate_fix_gate` | `False` |
| `overall_all_recall_not_lower` | `False` |
| `overall_chunk_recall_not_lower` | `False` |
| `overall_doc_recall_not_lower` | `True` |
| `overall_mrr_not_lower` | `False` |
| `overall_empty_result_not_higher` | `True` |
| `new_regression_count` | `2` |
| `zero_new_regressions` | `False` |
| `noise_mean_within_budget` | `True` |
| `noise_p95_within_budget` | `True` |
| `expansion_provenance_complete` | `True` |
| `latency_p95_ms` | `69.82590002007782` |
| `latency_p95_ratio` | `0.9565794552297402` |
| `latency_gate` | `True` |
| `phase5_passed` | `False` |
