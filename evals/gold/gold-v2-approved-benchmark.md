# Gold Question v2 approved benchmark

- Benchmark date: `2026-06-26`
- Dataset version: `2.0`
- Dataset status: `gold_v2_approved`
- Retrieval-eligible cases: `105`
- Decision: `keep_bm25_baseline`

## Retrieval decision

The approved benchmark keeps `bm25_baseline`. The best Phase 4 candidate is `graph_bm25_e5_safe_full_top20`, but it does not beat the true baseline on the required recall/MRR gates.

| Metric | bm25_baseline | Best Phase 4 candidate | Phase 4 passes |
|---|---:|---:|---|
| All Recall@10 | 0.752 | 0.724 | False |
| Mean Chunk Recall@10 | 0.808 | 0.787 | False |
| Supporting Doc Recall@10 | 0.971 | 0.919 | False |
| MRR@10 | 0.673 | 0.595 | False |
| Avg latency ms | 48.741 | 261.541 | informational |

## Artifacts

- Baseline: `data/laws/eval/research/gold_v2_approved_baseline/`
- Phase 4 E5: `data/laws/eval/research/gold_v2_approved_phase4_e5/`
- Decision: `data/laws/eval/research/gold_v2_approved_decision/`

## Caveat

The test split was consumed for this approved decision. Replace or refresh the sealed test split before future tuning/release cycles.
