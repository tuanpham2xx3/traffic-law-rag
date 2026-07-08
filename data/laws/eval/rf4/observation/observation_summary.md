# RF4 Controlled Canary Observation Gate

Decision: `rf4_observation_pass`

## Checks

- `preflight_pass`: `True`
- `live_logs_exist`: `True`
- `live_evidence_count_gt_zero`: `True`
- `live_runtime_capture_mode_pass`: `True`
- `candidate_observation_count_min_pass`: `True`
- `control_observation_count_min_pass`: `True`
- `observation_schema_valid`: `True`
- `router_access_schema_valid`: `True`
- `router_access_join_pass`: `True`
- `route_policy_pass`: `True`
- `served_retriever_match_pass`: `True`
- `config_fingerprint_match_pass`: `True`
- `protected_route_bypass_pass`: `True`
- `safety_counters_zero`: `True`
- `redaction_scan_pass`: `True`
- `latency_budget_pass`: `True`
