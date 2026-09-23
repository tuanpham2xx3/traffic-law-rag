# Phase 3 embedding/vector/hybrid summary

- Chunk count: `5612`
- Gold cases: `76`
- Corpus hash: `c0355adab35788e0`
- Top-k: `10`
- Best overall variant: `bm25_full`
- Best Phase 3 candidate: `hybrid_bm25_full_e5_base_rrf`
- Phase 3 gate passed: `False`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 3238.589 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_full` | 0.868 | 0.789 | 0.829 | 0.658 | 0.667 | 0.000 | 100.678 | 162.658 |
| `bm25_safe_router` | 0.724 | 0.671 | 0.700 | 0.645 | 0.614 | 0.000 | 39.864 | 102.737 |
| `dense_e5_base` | 0.829 | 0.671 | 0.754 | 0.671 | 0.517 | 0.000 | 40.611 | 76.912 |
| `dense_e5_base_doc_topic_filter` | 0.711 | 0.579 | 0.647 | 0.645 | 0.444 | 0.000 | 38.080 | 64.893 |
| `dense_e5_base_safe_router` | 0.724 | 0.592 | 0.660 | 0.645 | 0.457 | 0.000 | 37.318 | 66.451 |
| `hybrid_bm25_e5_base_bm25_1p5x_rrf` | 0.763 | 0.684 | 0.724 | 0.645 | 0.587 | 0.000 | 98.641 | 178.104 |
| `hybrid_bm25_e5_base_bm25_2x_rrf` | 0.763 | 0.684 | 0.724 | 0.645 | 0.583 | 0.000 | 89.540 | 175.797 |
| `hybrid_bm25_e5_base_rrf` | 0.855 | 0.750 | 0.800 | 0.658 | 0.595 | 0.000 | 99.534 | 226.160 |
| `hybrid_bm25_e5_base_safe_router` | 0.750 | 0.671 | 0.711 | 0.645 | 0.573 | 0.000 | 67.521 | 144.507 |
| `hybrid_bm25_full_e5_base_rrf` | 0.895 | 0.763 | 0.827 | 0.671 | 0.670 | 0.000 | 191.189 | 284.808 |
| `hybrid_bm25_full_e5_base_structural_anchor_rrf` | 0.895 | 0.763 | 0.827 | 0.671 | 0.670 | 0.000 | 210.725 | 324.458 |
| `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` | 0.882 | 0.750 | 0.814 | 0.671 | 0.668 | 0.000 | 209.755 | 323.493 |

## By Dataset

### bm25_full

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `gold` | 76 | 0.789 | 0.829 | 0.658 | 0.667 |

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
