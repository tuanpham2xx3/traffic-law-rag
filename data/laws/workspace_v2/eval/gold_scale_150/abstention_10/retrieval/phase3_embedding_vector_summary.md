# Phase 3 embedding/vector/hybrid summary

- Chunk count: `5088`
- Gold cases: `10`
- Corpus hash: `e4f7a156b045655f`
- Top-k: `10`
- Best overall variant: `hybrid_bm25_full_e5_base_rrf`
- Best Phase 3 candidate: `hybrid_bm25_full_e5_base_rrf`
- Phase 3 gate passed: `False`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 4949.287 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_full` | 0.900 | 0.900 | 0.900 | 1.000 | 0.542 | 0.000 | 110.130 | 154.331 |
| `bm25_safe_router` | 0.700 | 0.700 | 0.700 | 0.800 | 0.392 | 0.000 | 60.638 | 109.290 |
| `dense_e5_base` | 0.700 | 0.700 | 0.700 | 1.000 | 0.475 | 0.000 | 79.726 | 388.585 |
| `dense_e5_base_doc_topic_filter` | 0.600 | 0.600 | 0.600 | 0.800 | 0.375 | 0.000 | 37.916 | 57.671 |
| `dense_e5_base_safe_router` | 0.600 | 0.600 | 0.600 | 0.800 | 0.375 | 0.000 | 36.797 | 65.391 |
| `hybrid_bm25_e5_base_bm25_1p5x_rrf` | 0.700 | 0.700 | 0.700 | 0.800 | 0.575 | 0.000 | 123.515 | 227.837 |
| `hybrid_bm25_e5_base_bm25_2x_rrf` | 0.700 | 0.700 | 0.700 | 0.800 | 0.575 | 0.000 | 112.127 | 185.942 |
| `hybrid_bm25_e5_base_rrf` | 0.800 | 0.800 | 0.800 | 1.000 | 0.675 | 0.000 | 101.124 | 156.041 |
| `hybrid_bm25_e5_base_safe_router` | 0.700 | 0.700 | 0.700 | 0.800 | 0.575 | 0.000 | 109.626 | 202.830 |
| `hybrid_bm25_full_e5_base_rrf` | 0.900 | 0.900 | 0.900 | 1.000 | 0.689 | 0.000 | 143.232 | 177.605 |
| `hybrid_bm25_full_e5_base_structural_anchor_rrf` | 0.900 | 0.900 | 0.900 | 1.000 | 0.689 | 0.000 | 150.251 | 185.495 |
| `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` | 0.900 | 0.900 | 0.900 | 1.000 | 0.689 | 0.000 | 178.183 | 447.542 |

## By Dataset

### hybrid_bm25_full_e5_base_rrf

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `gold_retrieval` | 10 | 0.900 | 0.900 | 1.000 | 0.689 |

## Gate

| Gate | Passed |
|---|---:|
| `baseline_variant` | `bm25_full` |
| `candidate_variant` | `hybrid_bm25_full_e5_base_rrf` |
| `passes_all_recall_gate` | `False` |
| `passes_chunk_recall_gate` | `False` |
| `passes_doc_recall_gate` | `True` |
| `passes_mrr_gate` | `True` |
| `phase3_passed` | `False` |

## Decision

- If `phase3_passed` is `true`, the best hybrid/vector variant is a candidate for the default retriever.
- If `phase3_passed` is `false`, keep `bm25_safe_router` as the default and use this report to decide whether Phase 4 should focus on reranking, graph-guided retrieval, or better neural embeddings.
- E5-base is an optional neural candidate and does not change the default retriever unless it passes the gate.
