# Phase 3 embedding/vector/hybrid summary

- Chunk count: `5088`
- Gold cases: `12`
- Corpus hash: `e4f7a156b045655f`
- Top-k: `10`
- Best overall variant: `hybrid_bm25_full_e5_base_rrf`
- Best Phase 3 candidate: `hybrid_bm25_full_e5_base_rrf`
- Phase 3 gate passed: `False`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 4609.409 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_full` | 0.917 | 0.917 | 0.917 | 1.000 | 0.618 | 0.000 | 138.689 | 199.081 |
| `bm25_safe_router` | 0.667 | 0.667 | 0.667 | 0.750 | 0.410 | 0.000 | 75.710 | 103.418 |
| `dense_e5_base` | 0.750 | 0.750 | 0.750 | 1.000 | 0.521 | 0.000 | 61.842 | 50.864 |
| `dense_e5_base_doc_topic_filter` | 0.583 | 0.583 | 0.583 | 0.750 | 0.354 | 0.000 | 40.265 | 58.060 |
| `dense_e5_base_safe_router` | 0.583 | 0.583 | 0.583 | 0.750 | 0.354 | 0.000 | 31.464 | 40.524 |
| `hybrid_bm25_e5_base_bm25_1p5x_rrf` | 0.667 | 0.667 | 0.667 | 0.750 | 0.562 | 0.000 | 138.388 | 200.486 |
| `hybrid_bm25_e5_base_bm25_2x_rrf` | 0.667 | 0.667 | 0.667 | 0.750 | 0.562 | 0.000 | 111.375 | 147.026 |
| `hybrid_bm25_e5_base_rrf` | 0.833 | 0.833 | 0.833 | 1.000 | 0.688 | 0.000 | 93.036 | 143.264 |
| `hybrid_bm25_e5_base_safe_router` | 0.667 | 0.667 | 0.667 | 0.750 | 0.521 | 0.000 | 129.078 | 206.731 |
| `hybrid_bm25_full_e5_base_rrf` | 0.917 | 0.917 | 0.917 | 1.000 | 0.699 | 0.000 | 152.513 | 235.133 |
| `hybrid_bm25_full_e5_base_structural_anchor_rrf` | 0.917 | 0.917 | 0.917 | 1.000 | 0.699 | 0.000 | 181.969 | 229.126 |
| `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` | 0.917 | 0.917 | 0.917 | 1.000 | 0.699 | 0.000 | 220.356 | 285.634 |

## By Dataset

### hybrid_bm25_full_e5_base_rrf

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `gold_retrieval` | 12 | 0.917 | 0.917 | 1.000 | 0.699 |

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
