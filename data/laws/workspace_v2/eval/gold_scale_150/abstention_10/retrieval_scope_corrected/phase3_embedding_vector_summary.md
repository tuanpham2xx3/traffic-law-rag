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
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 5473.557 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_full` | 1.000 | 1.000 | 1.000 | 1.000 | 0.575 | 0.000 | 103.223 | 131.372 |
| `bm25_safe_router` | 0.800 | 0.800 | 0.800 | 0.800 | 0.425 | 0.000 | 64.562 | 114.338 |
| `dense_e5_base` | 0.800 | 0.800 | 0.800 | 1.000 | 0.500 | 0.000 | 90.397 | 577.310 |
| `dense_e5_base_doc_topic_filter` | 0.700 | 0.700 | 0.700 | 0.800 | 0.400 | 0.000 | 37.677 | 80.147 |
| `dense_e5_base_safe_router` | 0.700 | 0.700 | 0.700 | 0.800 | 0.400 | 0.000 | 33.389 | 69.773 |
| `hybrid_bm25_e5_base_bm25_1p5x_rrf` | 0.800 | 0.800 | 0.800 | 0.800 | 0.675 | 0.000 | 119.318 | 198.919 |
| `hybrid_bm25_e5_base_bm25_2x_rrf` | 0.800 | 0.800 | 0.800 | 0.800 | 0.675 | 0.000 | 103.076 | 150.688 |
| `hybrid_bm25_e5_base_rrf` | 0.900 | 0.900 | 0.900 | 1.000 | 0.775 | 0.000 | 101.868 | 142.858 |
| `hybrid_bm25_e5_base_safe_router` | 0.800 | 0.800 | 0.800 | 0.800 | 0.675 | 0.000 | 121.998 | 259.649 |
| `hybrid_bm25_full_e5_base_rrf` | 1.000 | 1.000 | 1.000 | 1.000 | 0.789 | 0.000 | 135.940 | 175.889 |
| `hybrid_bm25_full_e5_base_structural_anchor_rrf` | 1.000 | 1.000 | 1.000 | 1.000 | 0.789 | 0.000 | 151.568 | 228.753 |
| `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` | 1.000 | 1.000 | 1.000 | 1.000 | 0.789 | 0.000 | 179.126 | 379.318 |

## By Dataset

### hybrid_bm25_full_e5_base_rrf

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `gold_retrieval` | 10 | 1.000 | 1.000 | 1.000 | 0.789 |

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
