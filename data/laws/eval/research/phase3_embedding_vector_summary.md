# Phase 3 embedding/vector/hybrid summary

- Chunk count: `4076`
- Gold cases: `40`
- Corpus hash: `ca95ef726e661952`
- Top-k: `10`
- Best overall variant: `bm25_safe_router`
- Best Phase 3 candidate: `hybrid_bm25_tfidf_char_safe_router`
- Phase 3 gate passed: `False`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `lsa_char` | `TfidfVectorizer(char_wb) + TruncatedSVD(256)` | 256 | 12053.247 |
| `tfidf_char` | `TfidfVectorizer(char_wb, ngram_range=(3,5))` | 49742 | 4277.889 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 11.984 | 44.472 |
| `dense_lsa_char` | 0.550 | 0.475 | 0.504 | 0.838 | 0.398 | 0.000 | 29.955 | 32.573 |
| `dense_lsa_char_doc_topic_filter` | 0.750 | 0.675 | 0.704 | 0.863 | 0.467 | 0.000 | 27.471 | 29.225 |
| `dense_lsa_char_safe_router` | 0.775 | 0.675 | 0.721 | 0.887 | 0.479 | 0.000 | 28.866 | 33.168 |
| `dense_tfidf_char` | 0.675 | 0.550 | 0.608 | 0.875 | 0.384 | 0.000 | 13.353 | 15.445 |
| `dense_tfidf_char_doc_topic_filter` | 0.775 | 0.625 | 0.688 | 0.887 | 0.513 | 0.000 | 12.074 | 13.605 |
| `dense_tfidf_char_safe_router` | 0.775 | 0.625 | 0.696 | 0.912 | 0.550 | 0.000 | 11.528 | 16.139 |
| `hybrid_bm25_lsa_char_rrf` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 41.519 | 69.550 |
| `hybrid_bm25_lsa_char_safe_router` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 42.014 | 75.573 |
| `hybrid_bm25_tfidf_char_rrf` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 24.365 | 52.131 |
| `hybrid_bm25_tfidf_char_safe_router` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 23.396 | 61.749 |

## By Dataset

### bm25_safe_router

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.375 | 0.542 | 0.812 | 0.562 |
| `rag-answer-gold-set` | 8 | 1.000 | 1.000 | 1.000 | 0.688 |
| `retrieval-gold-set` | 16 | 0.875 | 0.875 | 1.000 | 0.665 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.688 |

## Gate

| Gate | Passed |
|---|---:|
| `baseline_variant` | `bm25_safe_router` |
| `candidate_variant` | `hybrid_bm25_tfidf_char_safe_router` |
| `passes_all_recall_gate` | `False` |
| `passes_chunk_recall_gate` | `False` |
| `passes_doc_recall_gate` | `True` |
| `passes_mrr_gate` | `True` |
| `phase3_passed` | `False` |

## Decision

- If `phase3_passed` is `true`, the best hybrid/vector variant is a candidate for the default retriever.
- If `phase3_passed` is `false`, keep `bm25_safe_router` as the default and use this report to decide whether Phase 4 should focus on reranking, graph-guided retrieval, or better neural embeddings.
- Local TF-IDF/LSA methods are vector baselines, not final neural embedding choices.
