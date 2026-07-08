# RF5 Preflight Gate

Decision: `rf5_preflight_pass`

## Checks

- `rf4_freeze_valid`: `True`
- `rf4_decision_is_controlled_canary_observed_pass`: `True`
- `owner_approval_valid`: `True`
- `bounded_exposure_valid`: `True`
- `rollout_config_exists`: `True`
- `rollout_config_fingerprint_valid`: `True`
- `config_fail_closed`: `True`
- `feature_flag_currently_off_before_window`: `True`
- `log_dir_writable`: `True`
- `allowlist_valid_for_mode`: `True`
- `redaction_scan_pass`: `True`
- `kill_switch_initially_false`: `True`
- `scenario_candidate_assignment_dry_run_pass`: `True`
- `scenario_control_assignment_dry_run_pass`: `True`
- `exact_citation_bypass_dry_run_pass`: `True`
- `validity_route_dry_run_pass`: `True`
- `low_confidence_fallback_dry_run_pass`: `True`
- `rollback_route_reachable`: `True`
- `runtime_default_config_guard_pass`: `True`
- `no_default_route_change`: `True`
