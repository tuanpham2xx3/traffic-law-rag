# Phase 4 reranker/graph retrieval summary

- Chunk count: `4076`
- Gold cases: `105`
- Corpus hash: `e0821e5fc1d2a500`
- Metadata documents: `4`
- Metadata chunks: `14`
- Top-k: `10`
- Candidate-k: `50`
- Graph seed-k: `20`
- Include E5: `False`
- Best overall variant: `bm25_baseline`
- Best Phase 4 candidate: `rerank_bm25_safe_full_top50`
- Phase 4 gate passed: `False`

## Overall

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_baseline` | 0.838 | 0.743 | 0.790 | 0.933 | 0.603 | 0.000 | 40.466 | 56.391 |
| `bm25_safe_router` | 0.762 | 0.676 | 0.719 | 0.848 | 0.563 | 0.000 | 15.572 | 49.825 |
| `graph_bm25_safe_full_top20` | 0.819 | 0.705 | 0.762 | 0.924 | 0.568 | 0.000 | 132.852 | 199.839 |
| `rerank_bm25_safe_full_top50` | 0.838 | 0.724 | 0.781 | 0.929 | 0.575 | 0.000 | 117.811 | 165.097 |
| `rerank_bm25_safe_top50` | 0.790 | 0.705 | 0.748 | 0.848 | 0.559 | 0.000 | 56.475 | 98.547 |

## Gate

| Gate | Passed |
|---|---:|
| `baseline_variant` | `bm25_baseline` |
| `candidate_variant` | `rerank_bm25_safe_full_top50` |
| `passes_all_recall_gate` | `False` |
| `passes_chunk_recall_gate` | `False` |
| `passes_doc_recall_gate` | `False` |
| `passes_mrr_gate` | `False` |
| `passes_empty_result_gate` | `True` |
| `phase4_passed` | `False` |

## Decision

- Keep `bm25_baseline` as the evaluated baseline unless `phase4_passed` is true.
- Treat reranker/graph variants as research candidates until they pass the gate and have regression tests.
