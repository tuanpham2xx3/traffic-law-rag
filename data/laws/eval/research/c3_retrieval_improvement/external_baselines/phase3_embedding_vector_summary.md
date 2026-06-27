# Phase 3 embedding/vector/hybrid summary

- Chunk count: `4076`
- Gold cases: `87`
- Corpus hash: `ca95ef726e661952`
- Top-k: `10`
- Best overall variant: `bm25_safe_router`
- Best Phase 3 candidate: `hybrid_bm25_tfidf_char_safe_router`
- Phase 3 gate passed: `False`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `lsa_char` | `TfidfVectorizer(char_wb) + TruncatedSVD(256)` | 256 | 22032.307 |
| `tfidf_char` | `TfidfVectorizer(char_wb, ngram_range=(3,5))` | 49742 | 6000.197 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.759 | 0.655 | 0.711 | 0.828 | 0.616 | 0.000 | 18.386 | 56.925 |
| `dense_lsa_char` | 0.644 | 0.506 | 0.577 | 0.943 | 0.427 | 0.000 | 42.773 | 51.723 |
| `dense_lsa_char_doc_topic_filter` | 0.586 | 0.483 | 0.534 | 0.793 | 0.393 | 0.000 | 39.794 | 46.696 |
| `dense_lsa_char_safe_router` | 0.598 | 0.494 | 0.546 | 0.805 | 0.399 | 0.000 | 49.782 | 80.301 |
| `dense_tfidf_char` | 0.747 | 0.586 | 0.667 | 0.954 | 0.530 | 0.000 | 22.470 | 32.006 |
| `dense_tfidf_char_doc_topic_filter` | 0.655 | 0.517 | 0.586 | 0.805 | 0.479 | 0.000 | 19.900 | 31.096 |
| `dense_tfidf_char_safe_router` | 0.667 | 0.529 | 0.598 | 0.816 | 0.499 | 0.000 | 19.245 | 27.766 |
| `hybrid_bm25_lsa_char_rrf` | 0.759 | 0.655 | 0.711 | 0.828 | 0.616 | 0.000 | 59.959 | 105.183 |
| `hybrid_bm25_lsa_char_safe_router` | 0.759 | 0.655 | 0.711 | 0.828 | 0.616 | 0.000 | 56.854 | 105.289 |
| `hybrid_bm25_tfidf_char_rrf` | 0.759 | 0.655 | 0.711 | 0.828 | 0.616 | 0.000 | 41.923 | 87.261 |
| `hybrid_bm25_tfidf_char_safe_router` | 0.759 | 0.655 | 0.711 | 0.828 | 0.616 | 0.000 | 37.672 | 88.874 |

## By Dataset

### bm25_safe_router

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `dev` | 67 | 0.731 | 0.764 | 0.873 | 0.636 |
| `validation` | 20 | 0.400 | 0.533 | 0.675 | 0.550 |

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
