# Phase 3 embedding/vector/hybrid summary

- Chunk count: `5088`
- Gold cases: `140`
- Corpus hash: `e4f7a156b045655f`
- Top-k: `10`
- Best overall variant: `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf`
- Best Phase 3 candidate: `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf`
- Phase 3 gate passed: `True`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 3376.937 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_full` | 0.950 | 0.714 | 0.836 | 0.993 | 0.782 | 0.000 | 115.779 | 165.351 |
| `bm25_safe_router` | 0.850 | 0.671 | 0.766 | 0.879 | 0.738 | 0.000 | 58.901 | 145.390 |
| `dense_e5_base` | 0.921 | 0.671 | 0.805 | 0.993 | 0.719 | 0.000 | 40.207 | 52.569 |
| `dense_e5_base_doc_topic_filter` | 0.807 | 0.600 | 0.711 | 0.879 | 0.637 | 0.000 | 48.591 | 73.999 |
| `dense_e5_base_safe_router` | 0.807 | 0.600 | 0.711 | 0.879 | 0.637 | 0.000 | 35.513 | 63.700 |
| `hybrid_bm25_e5_base_bm25_1p5x_rrf` | 0.857 | 0.650 | 0.767 | 0.879 | 0.742 | 0.000 | 97.601 | 166.068 |
| `hybrid_bm25_e5_base_bm25_2x_rrf` | 0.857 | 0.650 | 0.767 | 0.879 | 0.744 | 0.000 | 129.386 | 293.424 |
| `hybrid_bm25_e5_base_rrf` | 0.943 | 0.686 | 0.830 | 0.979 | 0.803 | 0.000 | 119.816 | 243.703 |
| `hybrid_bm25_e5_base_safe_router` | 0.850 | 0.643 | 0.764 | 0.879 | 0.746 | 0.000 | 101.257 | 200.440 |
| `hybrid_bm25_full_e5_base_rrf` | 0.964 | 0.700 | 0.854 | 0.993 | 0.832 | 0.000 | 172.130 | 244.348 |
| `hybrid_bm25_full_e5_base_structural_anchor_rrf` | 0.979 | 0.707 | 0.865 | 0.993 | 0.833 | 0.000 | 174.000 | 235.033 |
| `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` | 0.993 | 0.721 | 0.879 | 0.993 | 0.835 | 0.000 | 180.145 | 281.521 |

## By Dataset

### hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `gold_retrieval` | 140 | 0.721 | 0.879 | 0.993 | 0.835 |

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
