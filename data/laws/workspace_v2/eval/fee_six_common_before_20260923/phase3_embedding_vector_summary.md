# Phase 3 embedding/vector/hybrid summary

- Chunk count: `5088`
- Gold cases: `76`
- Corpus hash: `e4f7a156b045655f`
- Top-k: `10`
- Best overall variant: `bm25_full`
- Best Phase 3 candidate: `hybrid_bm25_full_e5_base_structural_anchor_rrf`
- Phase 3 gate passed: `False`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 3334.777 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_full` | 0.868 | 0.789 | 0.829 | 0.658 | 0.673 | 0.000 | 96.635 | 151.242 |
| `bm25_safe_router` | 0.724 | 0.671 | 0.700 | 0.645 | 0.614 | 0.000 | 40.764 | 148.381 |
| `dense_e5_base` | 0.855 | 0.697 | 0.781 | 0.671 | 0.538 | 0.000 | 47.199 | 84.429 |
| `dense_e5_base_doc_topic_filter` | 0.711 | 0.579 | 0.647 | 0.645 | 0.460 | 0.000 | 36.893 | 56.295 |
| `dense_e5_base_safe_router` | 0.724 | 0.592 | 0.660 | 0.645 | 0.474 | 0.000 | 30.787 | 45.994 |
| `hybrid_bm25_e5_base_bm25_1p5x_rrf` | 0.750 | 0.684 | 0.719 | 0.645 | 0.587 | 0.000 | 89.896 | 181.733 |
| `hybrid_bm25_e5_base_bm25_2x_rrf` | 0.750 | 0.684 | 0.719 | 0.645 | 0.588 | 0.000 | 71.597 | 124.790 |
| `hybrid_bm25_e5_base_rrf` | 0.855 | 0.763 | 0.809 | 0.671 | 0.617 | 0.000 | 86.418 | 166.748 |
| `hybrid_bm25_e5_base_safe_router` | 0.737 | 0.658 | 0.700 | 0.645 | 0.584 | 0.000 | 84.488 | 183.087 |
| `hybrid_bm25_full_e5_base_rrf` | 0.882 | 0.763 | 0.820 | 0.671 | 0.671 | 0.000 | 178.108 | 265.120 |
| `hybrid_bm25_full_e5_base_structural_anchor_rrf` | 0.882 | 0.763 | 0.820 | 0.671 | 0.671 | 0.000 | 155.958 | 234.631 |
| `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` | 0.868 | 0.750 | 0.807 | 0.671 | 0.669 | 0.000 | 177.844 | 278.452 |

## By Dataset

### bm25_full

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `gold` | 76 | 0.789 | 0.829 | 0.658 | 0.673 |

## Gate

| Gate | Passed |
|---|---:|
| `baseline_variant` | `bm25_full` |
| `candidate_variant` | `hybrid_bm25_full_e5_base_structural_anchor_rrf` |
| `passes_all_recall_gate` | `False` |
| `passes_chunk_recall_gate` | `False` |
| `passes_doc_recall_gate` | `True` |
| `passes_mrr_gate` | `False` |
| `phase3_passed` | `False` |

## Decision

- If `phase3_passed` is `true`, the best hybrid/vector variant is a candidate for the default retriever.
- If `phase3_passed` is `false`, keep `bm25_safe_router` as the default and use this report to decide whether Phase 4 should focus on reranking, graph-guided retrieval, or better neural embeddings.
- E5-base is an optional neural candidate and does not change the default retriever unless it passes the gate.
