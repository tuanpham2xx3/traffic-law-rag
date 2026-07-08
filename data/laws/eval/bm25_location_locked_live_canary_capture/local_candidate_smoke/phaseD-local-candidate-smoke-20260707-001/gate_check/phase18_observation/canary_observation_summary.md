# BM25 location-locked canary observation

Decision: `phase18_location_locked_canary_observation_incomplete`

Observation mode: `live_sanitized`

- Production default remains `bm25_safe_router`.
- Candidate remains `bm25_validity_location_locked_candidate`.
- This artifact is not default-promotion evidence.

## Metrics

- `eligible_requests`: `1`
- `candidate_served_count`: `1`
- `control_served_count`: `0`
- `observation_minutes`: `0.0`
- `target_candidate_percent`: `5.0`
- `actual_candidate_percent`: `100.0`
- `candidate_case_families`: `['exact_citation_lookup']`
- `candidate_latency_ms`: `{'p50': 4901.992200000677, 'p95': 4901.992200000677, 'p99': 4901.992200000677, 'max': 4901.992200000677}`
- `control_latency_ms`: `{'p50': 0.0, 'p95': 0.0, 'p99': 0.0, 'max': 0.0}`
- `paired_candidate_latency_ms`: `{'p50': 4901.992200000677, 'p95': 4901.992200000677, 'p99': 4901.992200000677, 'max': 4901.992200000677}`
- `paired_control_latency_ms`: `{'p50': 0.0, 'p95': 0.0, 'p99': 0.0, 'max': 0.0}`
- `paired_p95_control_ratio`: `inf`
- `paired_p99_control_ratio`: `inf`
- `candidate_latency_denominator_present`: `True`
- `control_latency_denominator_present`: `False`
- `paired_control_latency_denominator_present`: `False`
- `wrong_top1_exact_citation_count`: `0`
- `pass_to_fail_regression_count`: `0`
- `validity_regression_count`: `0`
- `source_verification_pass_rate`: `0.0`
- `ambiguous_confident_answer_count`: `0`
- `safety_counts`: `{'unsafe_or_wrong_count': 0, 'unsupported_claim_count': 0, 'unverified_required_claim_count': 0, 'citation_outside_context_count': 0, 'forbidden_claim_count': 0, 'stale_cache_served_count': 0, 'secret_or_trace_leak_count': 0}`

## Checks

- `readiness_gate_ready`: `True`
- `owner_approval_valid`: `True`
- `production_default_not_promoted`: `True`
- `candidate_variant_exact`: `True`
- `rollback_variant_safe`: `True`
- `target_percent_bounded`: `True`
- `live_observation_log_present`: `True`
- `live_schema_valid`: `True`
- `minimum_eligible_requests_met`: `True`
- `observation_window_complete`: `True`
- `minimum_candidate_eligible_requests_met`: `True`
- `minimum_control_eligible_requests_met`: `True`
- `candidate_served`: `True`
- `control_served`: `False`
- `candidate_rows_served_candidate`: `True`
- `control_rows_served_safe_router`: `True`
- `config_fingerprint_matches`: `True`
- `distribution_within_tolerance`: `True`
- `wrong_top1_zero`: `True`
- `pass_to_fail_zero`: `True`
- `validity_regression_zero`: `True`
- `source_verification_100`: `False`
- `safety_counts_zero`: `True`
- `ambiguous_fallback_fail_closed`: `True`
- `candidate_latency_denominator_present`: `True`
- `control_latency_denominator_present`: `False`
- `paired_control_latency_denominator_present`: `False`
- `latency_p95_ratio_gate`: `False`
- `latency_p99_ratio_gate`: `False`
- `rollback_verification_pass`: `True`
- `live_rollback_log_present`: `True`
- `live_rollback_log_pass`: `True`
- `redaction_scan_pass`: `True`
