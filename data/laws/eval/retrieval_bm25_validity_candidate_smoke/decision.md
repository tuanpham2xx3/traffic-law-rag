# BM25 validity candidate decision

Decision: `candidate_smoke_pass`

- Rollback retriever remains `bm25_safe_router`.
- Candidate retriever remains feature-flagged as `bm25_validity_candidate`.
- Raw query text is not written to per-case run artifacts.

## Gate result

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
