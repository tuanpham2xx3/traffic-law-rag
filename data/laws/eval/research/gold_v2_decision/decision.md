# Gold v2 retrieval decision

- Retrieval-eligible cases: `105`
- True best baseline: `bm25_baseline`
- Best Phase 4 candidate: `graph_bm25_e5_safe_full_top20`
- Decision: `keep_bm25_baseline`

| Metric | True baseline | Phase 4 candidate | Candidate passes |
|---|---:|---:|---|
| All Recall@10 | 0.743 | 0.733 | False |
| Mean Chunk Recall@10 | 0.795 | 0.786 | False |
| Supporting Doc Recall@10 | 0.971 | 0.919 | False |
| MRR@10 | 0.655 | 0.579 | False |
| Avg latency ms | 37.315 | 209.141 | informational |

> Phase 4 internal gate and cross-report decision both use the true best baseline.
