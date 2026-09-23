# Phase 3 embedding/vector/hybrid summary

- Chunk count: `5612`
- Gold cases: `24`
- Corpus hash: `c0355adab35788e0`
- Top-k: `10`
- Best overall variant: `hybrid_bm25_e5_base_bm25_2x_rrf`
- Best Phase 3 candidate: `hybrid_bm25_e5_base_bm25_2x_rrf`
- Phase 3 gate passed: `False`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 2890.914 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_full` | 0.875 | 0.875 | 0.875 | 0.958 | 0.693 | 0.000 | 98.015 | 130.106 |
| `bm25_safe_router` | 0.917 | 0.917 | 0.917 | 1.000 | 0.735 | 0.000 | 15.411 | 22.381 |
| `dense_e5_base` | 0.833 | 0.833 | 0.833 | 0.917 | 0.472 | 0.000 | 45.985 | 48.234 |
| `dense_e5_base_doc_topic_filter` | 0.875 | 0.875 | 0.875 | 0.958 | 0.488 | 0.000 | 22.166 | 28.952 |
| `dense_e5_base_safe_router` | 0.875 | 0.875 | 0.875 | 0.958 | 0.488 | 0.000 | 23.129 | 28.454 |
| `hybrid_bm25_e5_base_bm25_1p5x_rrf` | 0.958 | 0.958 | 0.958 | 1.000 | 0.659 | 0.000 | 57.395 | 67.622 |
| `hybrid_bm25_e5_base_bm25_2x_rrf` | 0.958 | 0.958 | 0.958 | 1.000 | 0.680 | 0.000 | 53.190 | 71.947 |
| `hybrid_bm25_e5_base_rrf` | 0.875 | 0.875 | 0.875 | 1.000 | 0.684 | 0.000 | 52.311 | 64.571 |
| `hybrid_bm25_e5_base_safe_router` | 0.875 | 0.875 | 0.875 | 1.000 | 0.711 | 0.000 | 73.732 | 98.983 |
| `hybrid_bm25_full_e5_base_rrf` | 0.833 | 0.833 | 0.833 | 0.958 | 0.670 | 0.000 | 113.488 | 157.470 |
| `hybrid_bm25_full_e5_base_structural_anchor_rrf` | 0.833 | 0.833 | 0.833 | 0.958 | 0.670 | 0.000 | 146.929 | 217.721 |
| `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf` | 0.833 | 0.833 | 0.833 | 0.958 | 0.670 | 0.000 | 116.980 | 144.597 |

## By Dataset

### hybrid_bm25_e5_base_bm25_2x_rrf

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `gold` | 24 | 0.958 | 0.958 | 1.000 | 0.680 |

## Gate

| Gate | Passed |
|---|---:|
| `baseline_variant` | `bm25_safe_router` |
| `candidate_variant` | `hybrid_bm25_e5_base_bm25_2x_rrf` |
| `passes_all_recall_gate` | `True` |
| `passes_chunk_recall_gate` | `True` |
| `passes_doc_recall_gate` | `True` |
| `passes_mrr_gate` | `False` |
| `phase3_passed` | `False` |

## Decision

- If `phase3_passed` is `true`, the best hybrid/vector variant is a candidate for the default retriever.
- If `phase3_passed` is `false`, keep `bm25_safe_router` as the default and use this report to decide whether Phase 4 should focus on reranking, graph-guided retrieval, or better neural embeddings.
- E5-base is an optional neural candidate and does not change the default retriever unless it passes the gate.
