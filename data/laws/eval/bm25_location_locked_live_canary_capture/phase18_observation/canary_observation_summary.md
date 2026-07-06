# BM25 location-locked canary observation

Decision: `phase18_location_locked_canary_observation_incomplete`

Observation mode: `replay_controlled`

- Production default remains `bm25_safe_router`.
- Candidate remains `bm25_validity_location_locked_candidate`.
- This artifact is not default-promotion evidence.

## Metrics

- `eligible_requests`: `222`
- `candidate_served_count`: `9`
- `control_served_count`: `213`
- `observation_minutes`: `0.0`
- `target_candidate_percent`: `5.0`
- `actual_candidate_percent`: `4.054054054054054`
- `candidate_case_families`: `['exact_citation_lookup', 'natural_scenario_lookup', 'validity_lookup']`
- `candidate_latency_ms`: `{'p50': 48.001099989051, 'p95': 119.40244000288655, 'p99': 143.7950479972642, 'max': 149.8931999958586}`
- `control_latency_ms`: `{'p50': 26.386600016849115, 'p95': 109.9173200083896, 'p99': 185.8040439954492, 'max': 3098.440599977039}`
- `paired_candidate_latency_ms`: `{'p50': 48.001099989051, 'p95': 119.40244000288655, 'p99': 143.7950479972642, 'max': 149.8931999958586}`
- `paired_control_latency_ms`: `{'p50': 42.419099976541474, 'p95': 97.36688000848515, 'p99': 106.55273601179942, 'max': 108.84920001262799}`
- `paired_p95_control_ratio`: `1.2263147385690194`
- `paired_p99_control_ratio`: `1.3495199971340073`
- `candidate_latency_denominator_present`: `True`
- `control_latency_denominator_present`: `True`
- `paired_control_latency_denominator_present`: `True`
- `wrong_top1_exact_citation_count`: `0`
- `pass_to_fail_regression_count`: `0`
- `validity_regression_count`: `0`
- `source_verification_pass_rate`: `1.0`
- `ambiguous_confident_answer_count`: `0`
- `safety_counts`: `{'unsafe_or_wrong_count': 0, 'unsupported_claim_count': 0, 'unverified_required_claim_count': 0, 'citation_outside_context_count': 0, 'forbidden_claim_count': 0, 'stale_cache_served_count': 0, 'secret_or_trace_leak_count': 0}`

## Checks

- `readiness_gate_ready`: `True`
- `owner_approval_valid`: `True`
- `production_default_not_promoted`: `True`
- `candidate_variant_exact`: `True`
- `rollback_variant_safe`: `True`
- `target_percent_bounded`: `True`
- `live_observation_log_present`: `False`
- `live_schema_valid`: `True`
- `minimum_eligible_requests_met`: `True`
- `observation_window_complete`: `False`
- `minimum_candidate_eligible_requests_met`: `False`
- `minimum_control_eligible_requests_met`: `True`
- `candidate_served`: `True`
- `control_served`: `True`
- `candidate_rows_served_candidate`: `True`
- `control_rows_served_safe_router`: `True`
- `config_fingerprint_matches`: `True`
- `distribution_within_tolerance`: `True`
- `wrong_top1_zero`: `True`
- `pass_to_fail_zero`: `True`
- `validity_regression_zero`: `True`
- `source_verification_100`: `True`
- `safety_counts_zero`: `True`
- `ambiguous_fallback_fail_closed`: `True`
- `candidate_latency_denominator_present`: `True`
- `control_latency_denominator_present`: `True`
- `paired_control_latency_denominator_present`: `True`
- `latency_p95_ratio_gate`: `True`
- `latency_p99_ratio_gate`: `True`
- `rollback_verification_pass`: `True`
- `live_rollback_log_present`: `False`
- `live_rollback_log_pass`: `False`
- `redaction_scan_pass`: `True`
