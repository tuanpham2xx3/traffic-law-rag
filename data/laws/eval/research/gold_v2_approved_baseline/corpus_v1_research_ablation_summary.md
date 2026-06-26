# Corpus v1 research ablation summary

- Chunk count: `4076`
- Gold cases: `105`
- Top-k: `10`
- Best local variant: `bm25_baseline`

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.857 | 0.752 | 0.808 | 0.971 | 0.673 | 0.000 | 48.741 | 69.629 |
| `bm25_doc_hint_filter` | 0.829 | 0.752 | 0.794 | 0.895 | 0.658 | 0.000 | 35.172 | 74.139 |
| `bm25_doc_topic_filter` | 0.771 | 0.686 | 0.732 | 0.838 | 0.628 | 0.000 | 17.376 | 53.222 |
| `bm25_expansion_doc_topic_filter` | 0.752 | 0.648 | 0.708 | 0.833 | 0.617 | 0.000 | 17.669 | 53.178 |
| `bm25_filter_rrf_full` | 0.857 | 0.752 | 0.808 | 0.971 | 0.673 | 0.000 | 66.249 | 112.125 |
| `bm25_query_expansion` | 0.838 | 0.705 | 0.778 | 0.957 | 0.657 | 0.000 | 52.446 | 71.809 |
| `bm25_rrf_original_expanded` | 0.829 | 0.705 | 0.770 | 0.957 | 0.608 | 0.000 | 101.058 | 136.580 |
| `bm25_safe_router` | 0.781 | 0.695 | 0.741 | 0.848 | 0.633 | 0.000 | 18.719 | 54.388 |
| `bm25_topic_filter` | 0.790 | 0.695 | 0.746 | 0.895 | 0.626 | 0.000 | 25.761 | 64.772 |

## By Dataset

### bm25_baseline

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.791 | 0.823 | 0.978 | 0.650 |
| `test` | 18 | 0.833 | 0.833 | 0.944 | 0.708 |
| `validation` | 20 | 0.550 | 0.733 | 0.975 | 0.719 |

### bm25_doc_hint_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.791 | 0.816 | 0.918 | 0.638 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.714 |
| `validation` | 20 | 0.500 | 0.633 | 0.775 | 0.675 |

### bm25_doc_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.731 | 0.764 | 0.873 | 0.636 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.714 |
| `validation` | 20 | 0.350 | 0.483 | 0.625 | 0.525 |

### bm25_expansion_doc_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.672 | 0.726 | 0.866 | 0.615 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.727 |
| `validation` | 20 | 0.350 | 0.483 | 0.625 | 0.525 |

### bm25_filter_rrf_full

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.791 | 0.823 | 0.978 | 0.650 |
| `test` | 18 | 0.833 | 0.833 | 0.944 | 0.708 |
| `validation` | 20 | 0.550 | 0.733 | 0.975 | 0.719 |

### bm25_query_expansion

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.701 | 0.761 | 0.955 | 0.624 |
| `test` | 18 | 0.833 | 0.833 | 0.944 | 0.708 |
| `validation` | 20 | 0.600 | 0.783 | 0.975 | 0.720 |

### bm25_rrf_original_expanded

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.701 | 0.749 | 0.955 | 0.542 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.715 |
| `validation` | 20 | 0.550 | 0.733 | 0.975 | 0.729 |

### bm25_safe_router

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.731 | 0.764 | 0.873 | 0.636 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.714 |
| `validation` | 20 | 0.400 | 0.533 | 0.675 | 0.550 |

### bm25_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.746 | 0.771 | 0.903 | 0.621 |
| `test` | 18 | 0.833 | 0.833 | 0.944 | 0.708 |
| `validation` | 20 | 0.400 | 0.583 | 0.825 | 0.569 |

## Decision

- Local zero-dependency winner: `bm25_baseline`.
- Dense retrieval, vector DB, neural reranker, LLM rewrite/HyDE and GraphRAG are not marked as production-ready by this run because they require separate model/service experiments.
- Use this report as the regression baseline before adding external embedding or reranking dependencies.
