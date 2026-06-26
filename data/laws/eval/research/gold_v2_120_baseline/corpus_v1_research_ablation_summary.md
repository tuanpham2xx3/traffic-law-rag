# Corpus v1 research ablation summary

- Chunk count: `4076`
- Gold cases: `105`
- Top-k: `10`
- Best local variant: `bm25_baseline`

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.848 | 0.743 | 0.795 | 0.971 | 0.655 | 0.000 | 37.315 | 52.632 |
| `bm25_doc_hint_filter` | 0.819 | 0.743 | 0.781 | 0.895 | 0.639 | 0.000 | 26.456 | 50.189 |
| `bm25_doc_topic_filter` | 0.771 | 0.686 | 0.729 | 0.838 | 0.612 | 0.000 | 12.562 | 39.898 |
| `bm25_expansion_doc_topic_filter` | 0.752 | 0.657 | 0.706 | 0.833 | 0.605 | 0.000 | 13.420 | 42.798 |
| `bm25_filter_rrf_full` | 0.848 | 0.743 | 0.795 | 0.971 | 0.655 | 0.000 | 48.313 | 82.748 |
| `bm25_query_expansion` | 0.829 | 0.705 | 0.768 | 0.957 | 0.633 | 0.000 | 40.924 | 57.359 |
| `bm25_rrf_original_expanded` | 0.800 | 0.686 | 0.748 | 0.952 | 0.567 | 0.000 | 76.681 | 105.873 |
| `bm25_safe_router` | 0.781 | 0.695 | 0.738 | 0.848 | 0.617 | 0.000 | 13.973 | 44.897 |
| `bm25_topic_filter` | 0.790 | 0.695 | 0.743 | 0.895 | 0.610 | 0.000 | 19.475 | 45.523 |

## By Dataset

### bm25_baseline

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.776 | 0.803 | 0.978 | 0.621 |
| `test` | 18 | 0.833 | 0.833 | 0.944 | 0.708 |
| `validation` | 20 | 0.550 | 0.733 | 0.975 | 0.719 |

### bm25_doc_hint_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.776 | 0.796 | 0.918 | 0.609 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.714 |
| `validation` | 20 | 0.500 | 0.633 | 0.775 | 0.675 |

### bm25_doc_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.731 | 0.759 | 0.873 | 0.611 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.714 |
| `validation` | 20 | 0.350 | 0.483 | 0.625 | 0.525 |

### bm25_expansion_doc_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.687 | 0.724 | 0.866 | 0.595 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.727 |
| `validation` | 20 | 0.350 | 0.483 | 0.625 | 0.525 |

### bm25_filter_rrf_full

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.776 | 0.803 | 0.978 | 0.621 |
| `test` | 18 | 0.833 | 0.833 | 0.944 | 0.708 |
| `validation` | 20 | 0.550 | 0.733 | 0.975 | 0.719 |

### bm25_query_expansion

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.701 | 0.746 | 0.955 | 0.586 |
| `test` | 18 | 0.833 | 0.833 | 0.944 | 0.708 |
| `validation` | 20 | 0.600 | 0.783 | 0.975 | 0.720 |

### bm25_rrf_original_expanded

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.672 | 0.714 | 0.948 | 0.478 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.715 |
| `validation` | 20 | 0.550 | 0.733 | 0.975 | 0.729 |

### bm25_safe_router

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.731 | 0.759 | 0.873 | 0.611 |
| `test` | 18 | 0.889 | 0.889 | 0.944 | 0.714 |
| `validation` | 20 | 0.400 | 0.533 | 0.675 | 0.550 |

### bm25_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.746 | 0.766 | 0.903 | 0.596 |
| `test` | 18 | 0.833 | 0.833 | 0.944 | 0.708 |
| `validation` | 20 | 0.400 | 0.583 | 0.825 | 0.569 |

## Decision

- Local zero-dependency winner: `bm25_baseline`.
- Dense retrieval, vector DB, neural reranker, LLM rewrite/HyDE and GraphRAG are not marked as production-ready by this run because they require separate model/service experiments.
- Use this report as the regression baseline before adding external embedding or reranking dependencies.
