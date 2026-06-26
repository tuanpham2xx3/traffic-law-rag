# Phase 5 graph/validity summary

- Gold cases: `105`
- Phase 5 candidates: `9`
- Top-k: `10`
- Candidate-k: `50`
- Best overall variant: `bm25_baseline`
- Best candidate variant: `bm25_graph_validity_combo`
- Phase 5 gate passed: `False`

## Overall

| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.743 | 0.802 | 0.933 | 0.622 | 48.652 | 70.739 |
| `bm25_plus_same_article_neighbors` | 0.381 | 0.419 | 0.824 | 0.351 | 119.547 | 172.459 |
| `bm25_plus_cross_ref_regex` | 0.648 | 0.725 | 0.914 | 0.532 | 115.670 | 201.044 |
| `bm25_plus_validity_effective` | 0.467 | 0.525 | 0.838 | 0.402 | 117.193 | 175.070 |
| `bm25_plus_doc_role_validity` | 0.457 | 0.514 | 0.838 | 0.389 | 140.072 | 270.198 |
| `bm25_graph_validity_combo` | 0.343 | 0.384 | 0.881 | 0.283 | 159.050 | 251.020 |

## Phase 5 Candidate Subset

| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `bm25_baseline` | 9 | 0.000 | 0.000 | 0.667 | 0.000 |
| `bm25_plus_same_article_neighbors` | 9 | 0.000 | 0.000 | 0.500 | 0.000 |
| `bm25_plus_cross_ref_regex` | 9 | 0.000 | 0.000 | 0.611 | 0.000 |
| `bm25_plus_validity_effective` | 9 | 0.111 | 0.111 | 0.722 | 0.111 |
| `bm25_plus_doc_role_validity` | 9 | 0.111 | 0.148 | 0.722 | 0.123 |
| `bm25_graph_validity_combo` | 9 | 0.111 | 0.148 | 0.833 | 0.123 |

## Gate

| Gate | Value |
|---|---:|
| `baseline_variant` | `bm25_baseline` |
| `candidate_variant` | `bm25_graph_validity_combo` |
| `candidate_subset_cases` | `9` |
| `candidate_subset_improved` | `True` |
| `overall_all_recall_not_lower` | `False` |
| `overall_chunk_recall_not_lower` | `False` |
| `overall_doc_recall_not_lower` | `False` |
| `phase5_passed` | `False` |
