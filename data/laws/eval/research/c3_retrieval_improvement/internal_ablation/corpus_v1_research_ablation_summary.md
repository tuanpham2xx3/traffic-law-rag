# Corpus v1 research ablation summary

- Chunk count: `4076`
- Gold cases: `87`
- Top-k: `10`
- Best local variant: `bm25_filter_rrf_full`

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.862 | 0.736 | 0.803 | 0.977 | 0.666 | 0.000 | 68.683 | 142.050 |
| `bm25_doc_hint_filter` | 0.816 | 0.724 | 0.774 | 0.885 | 0.646 | 0.000 | 35.092 | 70.636 |
| `bm25_doc_topic_filter` | 0.747 | 0.644 | 0.699 | 0.816 | 0.611 | 0.000 | 15.790 | 56.802 |
| `bm25_expansion_doc_topic_filter` | 0.724 | 0.598 | 0.670 | 0.810 | 0.594 | 0.000 | 18.034 | 59.441 |
| `bm25_filter_rrf_full` | 0.862 | 0.736 | 0.803 | 0.977 | 0.666 | 0.000 | 65.629 | 107.614 |
| `bm25_query_expansion` | 0.839 | 0.678 | 0.766 | 0.960 | 0.646 | 0.000 | 64.815 | 124.285 |
| `bm25_rrf_original_expanded` | 0.816 | 0.667 | 0.745 | 0.960 | 0.585 | 0.000 | 105.801 | 142.738 |
| `bm25_safe_router` | 0.759 | 0.655 | 0.711 | 0.828 | 0.616 | 0.000 | 17.739 | 59.706 |
| `bm25_topic_filter` | 0.782 | 0.667 | 0.728 | 0.885 | 0.609 | 0.000 | 24.389 | 63.015 |

## By Dataset

### bm25_baseline

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.791 | 0.823 | 0.978 | 0.650 |
| `validation` | 20 | 0.550 | 0.733 | 0.975 | 0.719 |

### bm25_doc_hint_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.791 | 0.816 | 0.918 | 0.638 |
| `validation` | 20 | 0.500 | 0.633 | 0.775 | 0.675 |

### bm25_doc_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.731 | 0.764 | 0.873 | 0.636 |
| `validation` | 20 | 0.350 | 0.483 | 0.625 | 0.525 |

### bm25_expansion_doc_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.672 | 0.726 | 0.866 | 0.615 |
| `validation` | 20 | 0.350 | 0.483 | 0.625 | 0.525 |

### bm25_filter_rrf_full

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.791 | 0.823 | 0.978 | 0.650 |
| `validation` | 20 | 0.550 | 0.733 | 0.975 | 0.719 |

### bm25_query_expansion

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.701 | 0.761 | 0.955 | 0.624 |
| `validation` | 20 | 0.600 | 0.783 | 0.975 | 0.720 |

### bm25_rrf_original_expanded

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.701 | 0.749 | 0.955 | 0.542 |
| `validation` | 20 | 0.550 | 0.733 | 0.975 | 0.729 |

### bm25_safe_router

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.731 | 0.764 | 0.873 | 0.636 |
| `validation` | 20 | 0.400 | 0.533 | 0.675 | 0.550 |

### bm25_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.746 | 0.771 | 0.903 | 0.621 |
| `validation` | 20 | 0.400 | 0.583 | 0.825 | 0.569 |

## Decision

- Local zero-dependency winner: `bm25_filter_rrf_full`.
- Dense retrieval, vector DB, neural reranker, LLM rewrite/HyDE and GraphRAG are not marked as production-ready by this run because they require separate model/service experiments.
- Use this report as the regression baseline before adding external embedding or reranking dependencies.
