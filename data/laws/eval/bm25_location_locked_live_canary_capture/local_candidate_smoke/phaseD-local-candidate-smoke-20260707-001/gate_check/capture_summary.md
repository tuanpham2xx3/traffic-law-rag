# BM25 location-locked live canary capture

Decision: `phase20_live_canary_capture_waiting_for_live_logs`

- Production default remains `bm25_safe_router`.
- Candidate remains `bm25_validity_location_locked_candidate`.
- Hybrid/vector retrieval remains design-only.
- This gate does not synthesize live evidence.

## Metrics

- `candidate_served_count`: `1`
- `control_served_count`: `0`
- `eligible_requests`: `1`
- `observation_minutes`: `0.0`
- `actual_candidate_percent`: `100.0`
- `phase18_candidate_served_count`: `1`
- `phase18_control_served_count`: `0`
- `phase18_decision`: `phase18_location_locked_canary_observation_incomplete`
- `phase18_exit_code`: `0`

## Checks

- `live_inputs_present`: `True`
- `phase18_gate_passed`: `False`
- `phase18_observation_mode_live`: `True`
- `live_canary_started`: `True`
- `candidate_rows_present`: `True`
- `control_rows_present`: `False`
- `candidate_route_exact`: `True`
- `default_not_promoted`: `True`
- `default_retriever_safe`: `True`
- `rollback_retriever_safe`: `True`
- `phase18_redaction_pass`: `True`
- `phase18_schema_valid`: `True`
- `phase18_live_rollback_pass`: `True`
- `phase18_no_default_promotion_evidence`: `True`
- `router_access_log_present`: `True`
- `router_access_join_pass`: `True`
- `router_access_log_redaction_pass`: `True`
- `phase20_output_redaction_pass`: `True`
