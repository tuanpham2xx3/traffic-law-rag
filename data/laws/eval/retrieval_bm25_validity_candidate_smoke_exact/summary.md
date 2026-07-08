# BM25 validity candidate smoke

Decision: `candidate_smoke_blocked`

## Checks

- `release_warm_ok`: `True`
- `exact_citation_skipped_by_design`: `False`
- `candidate_variant_used`: `True`
- `rollback_variant_used`: `True`
- `candidate_text_mode_used`: `True`
- `candidate_returns_chunks`: `True`
- `rollback_returns_chunks`: `True`
- `query_strategy_normalized_rerank`: `True`
- `query_date_applied`: `True`
- `observability_present`: `True`
- `raw_query_redacted`: `True`
- `exact_recall_at_10_gate`: `False`
- `candidate_recall_at_10_gate`: `False`
- `validity_recall_at_10_gate`: `True`
- `candidate_not_below_control`: `False`
- `candidate_empty_result_zero`: `True`
- `candidate_latency_gate`: `True`

## Metrics

### control
- variant: `bm25_safe_router`
- bm25_text_mode: `enriched_text_lite`
- recall_at_1: `0.473`
- recall_at_10: `0.829`
- mrr_at_10: `0.587`
- empty_result_rate: `0.000`
- latency_ms_p95: `129.677`

### candidate
- variant: `bm25_validity_candidate`
- bm25_text_mode: `text_only`
- recall_at_1: `0.221`
- recall_at_10: `0.374`
- mrr_at_10: `0.272`
- empty_result_rate: `0.000`
- latency_ms_p95: `231.285`
