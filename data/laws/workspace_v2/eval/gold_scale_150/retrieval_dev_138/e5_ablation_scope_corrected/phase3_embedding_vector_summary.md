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
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 5108.294 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_full` | 0.949 | 0.710 | 0.833 | 0.993 | 0.779 | 0.000 | 126.825 | 256.969 |
| `bm25_safe_router` | 0.855 | 0.674 | 0.770 | 0.884 | 0.741 | 0.000 | 66.178 | 174.738 |
| `dense_e5_base` | 0.920 | 0.667 | 0.802 | 0.993 | 0.719 | 0.000 | 52.583 | 80.305 |
| `dense_e5_base_doc_topic_filter` | 0.812 | 0.601 | 0.714 | 0.884 | 0.643 | 0.000 | 36.897 | 72.309 |
| `dense_e5_base_safe_router` | 0.812 | 0.601 | 0.714 | 0.884 | 0.643 | 0.000 | 35.648 | 64.796 |
| `hybrid_bm25_e5_base_bm25_1p5x_rrf` | 0.862 | 0.652 | 0.771 | 0.884 | 0.746 | 0.000 | 116.698 | 204.698 |
| `hybrid_bm25_e5_base_bm25_2x_rrf` | 0.862 | 0.652 | 0.771 | 0.884 | 0.747 | 0.000 | 132.474 | 278.642 |
| `hybrid_bm25_e5_base_rrf` | 0.942 | 0.681 | 0.828 | 0.978 | 0.803 | 0.000 | 123.207 | 248.812 |
| `hybrid_bm25_e5_base_safe_router` | 0.855 | 0.645 | 0.768 | 0.884 | 0.753 | 0.000 | 116.196 | 255.517 |
| `hybrid_bm25_full_e5_base_rrf` | 0.964 | 0.696 | 0.852 | 0.993 | 0.833 | 0.000 | 211.243 | 313.853 |
| `hybrid_bm25_full_e5_base_structural_anchor_rrf` | 0.978 | 0.703 | 0.863 | 0.993 | 0.835 | 0.000 | 205.382 | 258.880 |
| `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` | 0.993 | 0.717 | 0.877 | 0.993 | 0.836 | 0.000 | 199.915 | 256.081 |

## By Dataset

### hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `gold_retrieval` | 138 | 0.717 | 0.877 | 0.993 | 0.836 |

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
