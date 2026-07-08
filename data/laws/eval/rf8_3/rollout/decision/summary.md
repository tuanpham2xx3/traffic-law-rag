# RF8.3 default_readiness

Decision: `langgraph_default_promotion_ready`

## Checks

- `rf8_2_freeze_valid`: `True`
- `rf8_2_decision_is_controlled_canary_observed_pass`: `True`
- `owner_approval_valid`: `True`
- `rollout_policy_valid`: `True`
- `candidate_observation_count_min_pass`: `True`
- `control_observation_count_min_pass`: `True`
- `router_access_join_pass`: `True`
- `node_trace_join_pass`: `True`
- `route_mismatch_count_zero`: `True`
- `redaction_violation_count_zero`: `True`
- `safety_counter_total_zero`: `True`
- `node_error_count_zero`: `True`
- `latency_budget_pass`: `True`
- `baseline_default_unchanged`: `True`
- `rollback_route_unchanged`: `True`
- `exact_validity_route_unchanged`: `True`
- `graphiti_not_enabled`: `True`
