# Phase 4 reranker/graph retrieval summary

- Chunk count: `4076`
- Gold cases: `105`
- Corpus hash: `e0821e5fc1d2a500`
- Metadata documents: `4`
- Metadata chunks: `14`
- Top-k: `10`
- Candidate-k: `50`
- Graph seed-k: `20`
- Include E5: `True`
- Best overall variant: `bm25_baseline`
- Best Phase 4 candidate: `graph_bm25_e5_safe_full_top20`
- Phase 4 gate passed: `False`

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.848 | 0.743 | 0.802 | 0.933 | 0.622 | 0.000 | 56.560 | 80.930 |
| `bm25_safe_router` | 0.762 | 0.667 | 0.721 | 0.848 | 0.580 | 0.000 | 19.432 | 62.099 |
| `graph_bm25_e5_safe_full_top20` | 0.838 | 0.724 | 0.787 | 0.919 | 0.595 | 0.000 | 261.541 | 389.423 |
| `graph_bm25_safe_full_top20` | 0.819 | 0.695 | 0.763 | 0.924 | 0.585 | 0.000 | 180.832 | 288.898 |
| `rerank_bm25_e5_safe_full_top50` | 0.838 | 0.724 | 0.787 | 0.919 | 0.594 | 0.000 | 277.979 | 373.702 |
| `rerank_bm25_safe_full_top50` | 0.838 | 0.714 | 0.783 | 0.929 | 0.592 | 0.000 | 165.658 | 231.006 |
| `rerank_bm25_safe_top50` | 0.790 | 0.695 | 0.749 | 0.848 | 0.575 | 0.000 | 80.298 | 131.250 |

## Gate

| Gate | Passed |
|---|---:|
| `baseline_variant` | `bm25_baseline` |
| `candidate_variant` | `graph_bm25_e5_safe_full_top20` |
| `passes_all_recall_gate` | `False` |
| `passes_chunk_recall_gate` | `False` |
| `passes_doc_recall_gate` | `False` |
| `passes_mrr_gate` | `False` |
| `passes_empty_result_gate` | `True` |
| `phase4_passed` | `False` |

## Decision

- Keep `bm25_baseline` as the evaluated baseline unless `phase4_passed` is true.
- Treat reranker/graph variants as research candidates until they pass the gate and have regression tests.
