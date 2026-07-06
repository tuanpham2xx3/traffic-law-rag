# BM25 validity candidate smoke

Decision: `candidate_smoke_pass`

## Checks

- `release_warm_ok`: `True`
- `exact_citation_skipped_by_design`: `True`
- `candidate_variant_used`: `True`
- `rollback_variant_used`: `True`
- `candidate_text_mode_used`: `True`
- `candidate_returns_chunks`: `True`
- `rollback_returns_chunks`: `True`
- `query_strategy_normalized_rerank`: `True`
- `query_date_applied`: `True`
- `observability_present`: `True`
- `raw_query_redacted`: `True`
- `exact_recall_at_10_gate`: `True`
- `candidate_recall_at_10_gate`: `True`
- `validity_recall_at_10_gate`: `True`
- `candidate_not_below_control`: `True`
- `candidate_empty_result_zero`: `True`
- `candidate_latency_gate`: `True`

## Metrics

### control
- variant: `bm25_safe_router`
- bm25_text_mode: `enriched_text_lite`
- recall_at_1: `0.552`
- recall_at_10: `0.851`
- mrr_at_10: `0.644`
- empty_result_rate: `0.000`
- latency_ms_p95: `106.062`

### candidate
- variant: `bm25_validity_candidate`
- bm25_text_mode: `text_only`
- recall_at_1: `0.563`
- recall_at_10: `0.897`
- mrr_at_10: `0.678`
- empty_result_rate: `0.000`
- latency_ms_p95: `281.435`
