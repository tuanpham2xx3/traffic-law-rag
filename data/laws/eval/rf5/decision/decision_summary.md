# RF5 Default Readiness Decision

Decision: `default_promotion_ready`

## Checks

- `preflight_pass`: `True`
- `observation_pass`: `True`
- `rollback_log_valid`: `True`
- `rollback_probe_router_join_pass`: `True`
- `runtime_default_config_guard_pass`: `True`
- `no_default_route_change`: `True`
- `redaction_scan_pass`: `True`
- `no_safety_counter_violations`: `True`
- `no_route_mismatches`: `True`
- `no_config_fingerprint_mismatch`: `True`
- `candidate_and_control_observed`: `True`
- `rf5_regression_pass`: `True`
- `full_suite_clean_or_waived`: `True`
- `production_default_not_promoted_during_rf5`: `True`
