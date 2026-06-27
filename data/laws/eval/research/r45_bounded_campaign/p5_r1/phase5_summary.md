# Phase 5 graph/validity summary

- Gold cases: `87`
- Phase 5 candidates: `8`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_baseline`
- Best candidate variant: `routed_typed_budget2`
- Phase 5 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.736 | 0.803 | 0.977 | 0.666 | 42.029 | 59.571 |
| `bm25_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 14.591 | 49.440 |
| `routed_validity_budget2` | 0.621 | 0.686 | 0.828 | 0.435 | 16.898 | 56.395 |
| `routed_article_budget2` | 0.632 | 0.697 | 0.828 | 0.534 | 15.828 | 51.269 |
| `routed_typed_budget2` | 0.632 | 0.697 | 0.851 | 0.436 | 23.022 | 72.739 |

## Phase 5 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 6 | 0.000 | 0.000 | 0.833 | 0.000 |
| `bm25_safe_router` | 6 | 0.000 | 0.000 | 0.500 | 0.000 |
| `routed_validity_budget2` | 6 | 0.000 | 0.000 | 0.500 | 0.000 |
| `routed_article_budget2` | 6 | 0.000 | 0.000 | 0.500 | 0.000 |
| `routed_typed_budget2` | 6 | 0.000 | 0.000 | 0.667 | 0.000 |

## Gate

| Gate | Value |
|---|---:|
| `baseline_variant` | `bm25_safe_router` |
| `research_reference_variant` | `bm25_baseline` |
| `candidate_variant` | `routed_typed_budget2` |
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
| `latency_p95_ms` | `72.73910008370876` |
| `latency_p95_ratio` | `1.4712660675221771` |
| `latency_gate` | `True` |
| `phase5_passed` | `False` |
