# RF8.2 LangGraph Controlled Canary Decision

Decision: `langgraph_controlled_canary_observed_pass`

## Checks

- `rf8_1_freeze_valid`: `True`
- `owner_approval_valid`: `True`
- `preflight_pass`: `True`
- `observation_pass`: `True`
- `live_canary_started`: `True`
- `live_canary_window_closed`: `True`
- `candidate_observation_count_min_pass`: `True`
- `control_observation_count_min_pass`: `True`
- `router_access_join_pass`: `True`
- `node_trace_join_pass`: `True`
- `route_mismatch_count_zero`: `True`
- `served_retriever_mismatch_count_zero`: `True`
- `trace_redaction_violation_count_zero`: `True`
- `unsupported_issue_answer_count_zero`: `True`
- `cross_issue_citation_count_zero`: `True`
- `answer_hygiene_leak_count_zero`: `True`
- `hard_reject_violation_count_zero`: `True`
- `validity_case_failure_count_zero`: `True`
- `exact_citation_set_mismatch_count_zero`: `True`
- `node_error_count_zero`: `True`
- `latency_budget_pass`: `True`
- `kill_switch_test_pass`: `True`
- `rollback_rehearsal_pass`: `True`
- `post_langgraph_disable_route`: `True`
- `safe_router_rollback_probe_pass`: `True`
- `exact_validity_route_preserved`: `True`
- `baseline_default_unchanged`: `True`
- `rollback_route_unchanged`: `True`
- `exact_validity_route_unchanged`: `True`
- `graphiti_not_enabled`: `True`
- `langgraph_not_promoted`: `True`
- `default_not_changed`: `True`
