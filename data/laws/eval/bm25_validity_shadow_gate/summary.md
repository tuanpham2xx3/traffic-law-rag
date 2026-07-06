# BM25 validity shadow gate

Decision: `bm25_validity_shadow_blocked`

## Checks

- `release_warm_ok`: `True`
- `control_served_in_shadow`: `True`
- `candidate_is_bm25_validity`: `True`
- `candidate_is_requested_variant`: `True`
- `rollback_is_bm25_safe_router`: `True`
- `candidate_text_mode_text_only`: `True`
- `candidate_strategy_normalized_rerank`: `True`
- `query_date_applied`: `True`
- `location_lock_telemetry_present`: `True`
- `exact_location_lock_applied`: `True`
- `exact_citation_included`: `True`
- `exact_no_wrong_top1`: `False`
- `exact_recall_at_10_gate`: `False`
- `no_pass_to_fail_regressions`: `False`
- `validity_not_below_control`: `True`
- `source_verification_100`: `True`
- `safety_counts_zero`: `True`
- `latency_p95_gate`: `True`
- `latency_ratio_gate`: `False`
- `latency_p99_gate`: `True`
- `latency_p99_ratio_gate`: `False`
- `rollback_rehearsal_pass`: `True`
- `owner_approval_present`: `False`

## Metrics

- `candidate_recall_at_10`: `0.3738738738738739`
- `control_recall_at_10`: `0.8288288288288288`
- `pass_to_fail_regression_count`: `107`
- `wrong_top1_exact_citation_count`: `135`
- `validity_regression_count`: `0`
- `source_verification_pass_rate`: `1.0`
- `candidate_p95_control_ratio`: `2.2416903308483658`
- `candidate_p99_control_ratio`: `2.3346459604651257`
- `wrong_top1_triage_rows`: `135`
