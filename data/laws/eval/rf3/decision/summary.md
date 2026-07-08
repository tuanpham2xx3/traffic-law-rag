# RF3 Canary Package Gate

Decision: `ready_for_controlled_canary`

RF3 prepares the framework_scenario_candidate for a future controlled canary. It does not start canary traffic and does not change the production default router.

## Scope

- Production default remains `bm25_safe_router`.
- Rollback remains `bm25_safe_router`.
- Exact/validity route remains `bm25_validity_location_locked_candidate`.
- Live canary is not started by RF3.

## Checks

- `rf2_freeze_valid`: `True`
- `rf2_decision_prepare_canary_package`: `True`
- `canary_config_exists`: `True`
- `canary_config_fingerprint_valid`: `True`
- `owner_approval_valid`: `True`
- `feature_flag_default_off`: `True`
- `config_fail_closed`: `True`
- `exact_citation_bypass_pass`: `True`
- `validity_route_preserved`: `True`
- `scenario_candidate_assignment_pass`: `True`
- `low_confidence_fallback_pass`: `True`
- `observation_schema_valid`: `True`
- `router_access_schema_valid`: `True`
- `router_access_join_pass`: `True`
- `redaction_scan_pass`: `True`
- `kill_switch_test_pass`: `True`
- `rollback_rehearsal_pass`: `True`
- `latency_budget_pass`: `True`
- `no_default_route_change`: `True`
- `capture_mode_local_rehearsal`: `True`
- `live_canary_not_started`: `True`
- `production_default_not_promoted`: `True`

## Metrics

- `observation_row_count`: `4`
- `router_access_row_count`: `4`
- `router_access_joined_count`: `4`
- `canary_config_exists`: `True`
- `route_mismatch_count`: `0`
- `redaction_scan_violation_count`: `0`
- `latency_p95_ms`: `93.4`
- `latency_budget_ms`: `500.0`
- `live_canary_evidence_count`: `0`
- `exact_route_rows`: `1`
- `validity_route_rows`: `1`
- `scenario_route_rows`: `1`
- `ambiguous_route_rows`: `1`
