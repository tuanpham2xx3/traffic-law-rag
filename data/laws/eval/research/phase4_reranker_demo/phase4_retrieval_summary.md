# Phase 4 reranker/graph retrieval summary

- Chunk count: `4076`
- Gold cases: `40`
- Corpus hash: `d80d610e9898f33e`
- Metadata documents: `3`
- Metadata chunks: `8`
- Top-k: `10`
- Candidate-k: `50`
- Graph seed-k: `20`
- Include E5: `True`
- Best overall variant: `graph_bm25_e5_safe_full_top20`
- Best Phase 4 candidate: `graph_bm25_e5_safe_full_top20`
- Phase 4 gate passed: `True`

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.900 | 0.775 | 0.825 | 0.950 | 0.673 | 0.000 | 12.855 | 41.824 |
| `graph_bm25_e5_safe_full_top20` | 0.950 | 0.825 | 0.875 | 0.950 | 0.684 | 0.000 | 138.638 | 208.368 |
| `graph_bm25_safe_full_top20` | 0.900 | 0.775 | 0.825 | 0.950 | 0.673 | 0.000 | 97.548 | 157.407 |
| `rerank_bm25_e5_safe_full_top50` | 0.925 | 0.800 | 0.850 | 0.950 | 0.682 | 0.000 | 164.289 | 246.797 |
| `rerank_bm25_safe_full_top50` | 0.925 | 0.800 | 0.850 | 0.950 | 0.677 | 0.000 | 87.495 | 134.687 |
| `rerank_bm25_safe_top50` | 0.925 | 0.800 | 0.850 | 0.950 | 0.678 | 0.000 | 44.880 | 100.074 |

## Gate

| Gate | Passed |
|---|---:|
| `baseline_variant` | `bm25_safe_router` |
| `candidate_variant` | `graph_bm25_e5_safe_full_top20` |
| `passes_all_recall_gate` | `True` |
| `passes_chunk_recall_gate` | `True` |
| `passes_doc_recall_gate` | `True` |
| `passes_mrr_gate` | `True` |
| `passes_empty_result_gate` | `True` |
| `phase4_passed` | `True` |

## Decision

- Keep `bm25_safe_router` as default unless `phase4_passed` is true.
- Treat reranker/graph variants as research candidates until they pass the gate and have regression tests.
