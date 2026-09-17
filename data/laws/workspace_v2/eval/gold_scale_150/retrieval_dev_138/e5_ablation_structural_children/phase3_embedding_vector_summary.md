# Phase 3 embedding/vector/hybrid summary

- Chunk count: `5088`
- Gold cases: `138`
- Corpus hash: `e4f7a156b045655f`
- Top-k: `10`
- Best overall variant: `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf`
- Best Phase 3 candidate: `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf`
- Phase 3 gate passed: `True`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 2993.069 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_full` | 0.949 | 0.710 | 0.833 | 0.993 | 0.783 | 0.000 | 92.878 | 130.486 |
| `bm25_safe_router` | 0.855 | 0.674 | 0.770 | 0.884 | 0.745 | 0.000 | 47.637 | 113.217 |
| `dense_e5_base` | 0.920 | 0.667 | 0.802 | 0.993 | 0.723 | 0.000 | 33.578 | 39.434 |
| `dense_e5_base_doc_topic_filter` | 0.812 | 0.601 | 0.714 | 0.884 | 0.646 | 0.000 | 24.594 | 40.534 |
| `dense_e5_base_safe_router` | 0.812 | 0.601 | 0.714 | 0.884 | 0.646 | 0.000 | 23.987 | 39.871 |
| `hybrid_bm25_e5_base_bm25_1p5x_rrf` | 0.862 | 0.652 | 0.771 | 0.884 | 0.750 | 0.000 | 94.365 | 165.733 |
| `hybrid_bm25_e5_base_bm25_2x_rrf` | 0.862 | 0.652 | 0.771 | 0.884 | 0.751 | 0.000 | 96.666 | 166.986 |
| `hybrid_bm25_e5_base_rrf` | 0.942 | 0.681 | 0.828 | 0.978 | 0.807 | 0.000 | 84.708 | 142.210 |
| `hybrid_bm25_e5_base_safe_router` | 0.855 | 0.645 | 0.768 | 0.884 | 0.757 | 0.000 | 82.260 | 153.311 |
| `hybrid_bm25_full_e5_base_rrf` | 0.964 | 0.696 | 0.852 | 0.993 | 0.837 | 0.000 | 155.563 | 207.415 |
| `hybrid_bm25_full_e5_base_structural_anchor_rrf` | 0.978 | 0.703 | 0.863 | 0.993 | 0.838 | 0.000 | 170.030 | 236.850 |
| `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` | 0.993 | 0.717 | 0.877 | 0.993 | 0.840 | 0.000 | 169.131 | 222.232 |

## By Dataset

### hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `gold_retrieval` | 138 | 0.717 | 0.877 | 0.993 | 0.840 |

## Gate

| Gate | Passed |
|---|---:|
| `baseline_variant` | `bm25_full` |
| `candidate_variant` | `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` |
| `passes_all_recall_gate` | `True` |
| `passes_chunk_recall_gate` | `True` |
| `passes_doc_recall_gate` | `True` |
| `passes_mrr_gate` | `True` |
| `phase3_passed` | `True` |

## Decision

- If `phase3_passed` is `true`, the best hybrid/vector variant is a candidate for the default retriever.
- If `phase3_passed` is `false`, keep `bm25_safe_router` as the default and use this report to decide whether Phase 4 should focus on reranking, graph-guided retrieval, or better neural embeddings.
- E5-base is an optional neural candidate and does not change the default retriever unless it passes the gate.
