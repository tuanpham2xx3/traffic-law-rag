# Phase 3 embedding/vector/hybrid summary

- Chunk count: `4076`
- Gold cases: `40`
- Corpus hash: `ca95ef726e661952`
- Top-k: `10`
- Best overall variant: `bm25_safe_router`
- Best Phase 3 candidate: `hybrid_bm25_e5_base_safe_router`
- Phase 3 gate passed: `False`

## Build Stats

| Method | Vectorizer | Dim | Build ms |
|---|---|---:|---:|
| `e5_base` | `SentenceTransformer(intfloat/multilingual-e5-base, max_seq_length=512)` | 768 | 2657.134 |

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 10.594 | 37.284 |
| `dense_e5_base` | 0.675 | 0.575 | 0.610 | 0.875 | 0.413 | 0.000 | 23.921 | 22.719 |
| `dense_e5_base_doc_topic_filter` | 0.800 | 0.675 | 0.719 | 0.875 | 0.469 | 0.000 | 14.763 | 16.403 |
| `dense_e5_base_safe_router` | 0.750 | 0.700 | 0.717 | 0.875 | 0.452 | 0.000 | 16.466 | 23.710 |
| `hybrid_bm25_e5_base_rrf` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 33.983 | 63.654 |
| `hybrid_bm25_e5_base_safe_router` | 0.875 | 0.775 | 0.817 | 0.950 | 0.654 | 0.000 | 27.615 | 58.336 |

## By Dataset

### bm25_safe_router

| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |
|---|---:|---:|---:|---:|---:|
| `multihop-gold-set` | 8 | 0.375 | 0.542 | 0.812 | 0.562 |
| `rag-answer-gold-set` | 8 | 1.000 | 1.000 | 1.000 | 0.688 |
| `retrieval-gold-set` | 16 | 0.875 | 0.875 | 1.000 | 0.665 |
| `validity-gold-set` | 8 | 0.750 | 0.792 | 0.938 | 0.688 |

## Gate

| Gate | Passed |
|---|---:|
| `baseline_variant` | `bm25_safe_router` |
| `candidate_variant` | `hybrid_bm25_e5_base_safe_router` |
| `passes_all_recall_gate` | `False` |
| `passes_chunk_recall_gate` | `False` |
| `passes_doc_recall_gate` | `True` |
| `passes_mrr_gate` | `True` |
| `phase3_passed` | `False` |

## Decision

- If `phase3_passed` is `true`, the best hybrid/vector variant is a candidate for the default retriever.
- If `phase3_passed` is `false`, keep `bm25_safe_router` as the default and use this report to decide whether Phase 4 should focus on reranking, graph-guided retrieval, or better neural embeddings.
- E5-base is an optional neural candidate and does not change the default retriever unless it passes the gate.
