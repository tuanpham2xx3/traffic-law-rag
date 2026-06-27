# Phase 5 graph/validity summary

- Gold cases: `87`
- Phase 5 candidates: `8`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_baseline`
- Best candidate variant: `bm25_plus_cross_ref_regex`
- Phase 5 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.736 | 0.803 | 0.977 | 0.666 | 41.352 | 57.564 |
| `bm25_safe_router` | 0.655 | 0.711 | 0.828 | 0.616 | 14.938 | 48.436 |
| `bm25_plus_same_article_neighbors` | 0.368 | 0.408 | 0.753 | 0.324 | 65.120 | 116.265 |
| `bm25_plus_cross_ref_regex` | 0.609 | 0.672 | 0.799 | 0.478 | 51.678 | 100.601 |
| `bm25_plus_validity_effective` | 0.448 | 0.494 | 0.799 | 0.378 | 55.354 | 113.979 |
| `bm25_plus_doc_role_validity` | 0.460 | 0.510 | 0.833 | 0.391 | 57.718 | 123.117 |
| `bm25_graph_validity_combo` | 0.310 | 0.354 | 0.822 | 0.268 | 72.111 | 136.965 |

## Phase 5 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 6 | 0.000 | 0.000 | 0.833 | 0.000 |
| `bm25_safe_router` | 6 | 0.000 | 0.000 | 0.500 | 0.000 |
| `bm25_plus_same_article_neighbors` | 6 | 0.000 | 0.000 | 0.250 | 0.000 |
| `bm25_plus_cross_ref_regex` | 6 | 0.000 | 0.000 | 0.250 | 0.000 |
| `bm25_plus_validity_effective` | 6 | 0.000 | 0.000 | 0.417 | 0.000 |
| `bm25_plus_doc_role_validity` | 6 | 0.000 | 0.056 | 0.583 | 0.017 |
| `bm25_graph_validity_combo` | 6 | 0.000 | 0.056 | 0.583 | 0.017 |

## Gate

| Gate | Value |
|---|---:|
| `baseline_variant` | `bm25_safe_router` |
| `research_reference_variant` | `bm25_baseline` |
| `candidate_variant` | `bm25_plus_cross_ref_regex` |
| `selection_split` | `validation` |
| `candidate_subset_cases` | `8` |
| `candidate_subset_improved` | `False` |
| `overall_all_recall_not_lower` | `False` |
| `overall_chunk_recall_not_lower` | `False` |
| `overall_doc_recall_not_lower` | `False` |
| `overall_mrr_not_lower` | `False` |
| `overall_empty_result_not_higher` | `True` |
| `new_regression_count` | `7` |
| `zero_new_regressions` | `False` |
| `noise_mean_within_budget` | `False` |
| `noise_p95_within_budget` | `False` |
| `expansion_provenance_complete` | `True` |
| `phase5_passed` | `False` |
