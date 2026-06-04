# Corpus v1 research ablation summary

- Chunk count: `4076`
- Gold cases: `40`
- Top-k: `10`
- Best local variant: `bm25_safe_router`

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.825 | 0.675 | 0.750 | 0.950 | 0.621 | 0.000 | 28.007 | 35.338 |
| `bm25_doc_hint_filter` | 0.850 | 0.700 | 0.775 | 0.950 | 0.624 | 0.000 | 21.159 | 33.064 |
| `bm25_doc_topic_filter` | 0.900 | 0.725 | 0.808 | 0.925 | 0.652 | 0.000 | 5.590 | 14.422 |
| `bm25_expansion_doc_topic_filter` | 0.850 | 0.700 | 0.775 | 0.925 | 0.640 | 0.000 | 7.495 | 23.673 |
| `bm25_filter_rrf_full` | 0.825 | 0.675 | 0.750 | 0.950 | 0.621 | 0.000 | 33.315 | 45.506 |
| `bm25_query_expansion` | 0.800 | 0.700 | 0.742 | 0.950 | 0.574 | 0.000 | 34.205 | 45.597 |
| `bm25_rrf_original_expanded` | 0.675 | 0.550 | 0.625 | 0.912 | 0.350 | 0.000 | 62.920 | 81.907 |
| `bm25_safe_router` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 13.013 | 47.193 |
| `bm25_topic_filter` | 0.900 | 0.725 | 0.808 | 0.925 | 0.652 | 0.000 | 8.532 | 24.557 |

## By Dataset

### bm25_baseline

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.125 | 0.458 | 0.812 | 0.510 |
| `rag-answer-gold-set` | 8 | 0.875 | 0.875 | 1.000 | 0.656 |
| `retrieval-gold-set` | 16 | 0.812 | 0.812 | 1.000 | 0.625 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.688 |

### bm25_doc_hint_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.125 | 0.458 | 0.812 | 0.510 |
| `rag-answer-gold-set` | 8 | 0.875 | 0.875 | 1.000 | 0.656 |
| `retrieval-gold-set` | 16 | 0.875 | 0.875 | 1.000 | 0.634 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.688 |

### bm25_doc_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.125 | 0.500 | 0.688 | 0.556 |
| `rag-answer-gold-set` | 8 | 1.000 | 1.000 | 1.000 | 0.688 |
| `retrieval-gold-set` | 16 | 0.875 | 0.875 | 1.000 | 0.665 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.688 |

### bm25_expansion_doc_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.125 | 0.458 | 0.688 | 0.625 |
| `rag-answer-gold-set` | 8 | 1.000 | 1.000 | 1.000 | 0.641 |
| `retrieval-gold-set` | 16 | 0.812 | 0.812 | 1.000 | 0.629 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.677 |

### bm25_filter_rrf_full

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.125 | 0.458 | 0.812 | 0.510 |
| `rag-answer-gold-set` | 8 | 0.875 | 0.875 | 1.000 | 0.656 |
| `retrieval-gold-set` | 16 | 0.812 | 0.812 | 1.000 | 0.625 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.688 |

### bm25_query_expansion

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.375 | 0.542 | 0.812 | 0.625 |
| `rag-answer-gold-set` | 8 | 0.875 | 0.875 | 1.000 | 0.545 |
| `retrieval-gold-set` | 16 | 0.750 | 0.750 | 1.000 | 0.510 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.677 |

### bm25_rrf_original_expanded

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.000 | 0.375 | 0.875 | 0.270 |
| `rag-answer-gold-set` | 8 | 0.750 | 0.750 | 1.000 | 0.438 |
| `retrieval-gold-set` | 16 | 0.625 | 0.625 | 0.875 | 0.302 |
| `validity-gold-set` | 8 | 0.750 | 0.750 | 0.938 | 0.438 |

### bm25_safe_router

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.375 | 0.542 | 0.812 | 0.562 |
| `rag-answer-gold-set` | 8 | 1.000 | 1.000 | 1.000 | 0.688 |
| `retrieval-gold-set` | 16 | 0.875 | 0.875 | 1.000 | 0.665 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.688 |

### bm25_topic_filter

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.125 | 0.500 | 0.688 | 0.556 |
| `rag-answer-gold-set` | 8 | 1.000 | 1.000 | 1.000 | 0.688 |
| `retrieval-gold-set` | 16 | 0.875 | 0.875 | 1.000 | 0.665 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.688 |

## Decision

- Local zero-dependency winner: `bm25_safe_router`.
- Dense retrieval, vector DB, neural reranker, LLM rewrite/HyDE and GraphRAG are not marked as production-ready by this run because they require separate model/service experiments.
- Use this report as the regression baseline before adding external embedding or reranking dependencies.
