# BM25 validity shadow decision

Decision: `bm25_validity_shadow_blocked`

- Served path remains `bm25_safe_router`.
- Candidate path is evaluated only in shadow.
- Production default is not changed.
- Hybrid/vector remains design-only.

## Gate result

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
