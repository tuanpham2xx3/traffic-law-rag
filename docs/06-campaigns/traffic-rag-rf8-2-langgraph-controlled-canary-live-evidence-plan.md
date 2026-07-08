# RF8.2 Plan - LangGraph Controlled Canary Live Evidence

## Campaign Goal

RF8.2 runs a bounded controlled canary for `langgraph_scenario_candidate` after RF8.1 produced `ready_for_controlled_canary`.

Allowed:

- Start a bounded controlled canary window.
- Capture live/staging runtime evidence for candidate and control paths.
- Rehearse kill switch and rollback.

Not allowed:

- Promote LangGraph.
- Replace `framework_scenario_candidate` as the current natural-scenario default.
- Change exact/validity routing.
- Change rollback routing.
- Enable Graphiti.
- Rebuild corpus/index or loosen redaction/answer hygiene.

Final decision must be one of:

- `langgraph_controlled_canary_observed_pass`
- `langgraph_controlled_canary_keep_shadow`
- `langgraph_controlled_canary_blocked`

## Current Baseline

- control route: `framework_scenario_candidate`
- candidate route: `langgraph_scenario_candidate`
- exact/validity route: `bm25_validity_location_locked_candidate`
- safe rollback route: `bm25_safe_router`
- Graphiti: not enabled

## Required Artifacts

```txt
data/laws/eval/rf8_2/freeze/rf8_1_artifact_manifest.json
data/laws/eval/rf8_2/freeze/rf8_1_decision_snapshot.json
data/laws/eval/rf8_2/owner_approval/langgraph_controlled_canary_owner_approval.json
data/laws/eval/rf8_2/canary_config/langgraph_controlled_canary_config.json
data/laws/eval/rf8_2/canary_config/config_fingerprint.json
data/laws/eval/rf8_2/preflight/preflight_report.json
data/laws/eval/rf8_2/preflight/preflight_summary.md
data/laws/eval/rf8_2/live_capture/live_observation_log.jsonl
data/laws/eval/rf8_2/live_capture/router_access_log.jsonl
data/laws/eval/rf8_2/live_capture/node_trace_log.jsonl
data/laws/eval/rf8_2/live_capture/live_rollback_log.json
data/laws/eval/rf8_2/observation/observation_report.json
data/laws/eval/rf8_2/observation/observation_summary.md
data/laws/eval/rf8_2/observation/observation_failures.jsonl
data/laws/eval/rf8_2/rollback/rollback_rehearsal_report.json
data/laws/eval/rf8_2/decision/report.json
data/laws/eval/rf8_2/decision/summary.md
data/laws/eval/rf8_2/decision/decision.md
data/laws/eval/rf8_2/decision/failures.jsonl
```

## Work Packages

WP0 freezes RF8.1 artifacts and validates the RF8.1 decision is `ready_for_controlled_canary`.

WP1 records owner approval for bounded controlled canary only. The approval excludes LangGraph promotion, production default change, framework replacement, Graphiti enablement, and unbounded rollout.

WP2 defines a controlled canary config. It is default-off in static config, and the execution window uses a bounded staging/allowlist config with max candidate percent `5`.

WP3 verifies routing policy:

- Natural scenario traffic may be assigned to candidate or control.
- Exact and validity traffic always bypass LangGraph.
- Ambiguous and low-confidence traffic fail closed to `bm25_safe_router`.
- Kill switch routes natural scenario traffic back to `framework_scenario_candidate`.

WP4 captures sanitized live/staging evidence:

- observation log
- router access log
- node trace log for LangGraph candidate traffic
- rollback log

WP5 runs preflight gate.

WP6 runs controlled canary evidence generation.

WP7 runs observation gate.

WP8 validates kill switch and rollback rehearsal.

WP9 runs final decision gate.

WP10 writes the run report.

## Gates

```txt
traffic_eval/gates/rf8_2_preflight_gate.py
traffic_eval/gates/rf8_2_langgraph_observation_gate.py
traffic_eval/gates/rf8_2_langgraph_controlled_canary_decision_gate.py
```

## Required Checks For Observed Pass

- `rf8_1_freeze_valid`
- `owner_approval_valid`
- `preflight_pass`
- `live_canary_started`
- `live_canary_window_closed`
- `candidate_observation_count_min_pass`
- `control_observation_count_min_pass`
- `router_access_join_pass`
- `node_trace_join_pass`
- `route_mismatch_count == 0`
- `served_retriever_mismatch_count == 0`
- `trace_redaction_violation_count == 0`
- `unsupported_issue_answer_count == 0`
- `cross_issue_citation_count == 0`
- `answer_hygiene_leak_count == 0`
- `hard_reject_violation_count == 0`
- `validity_case_failure_count == 0`
- `exact_citation_set_mismatch_count == 0`
- `node_error_count == 0`
- `latency_budget_pass`
- `kill_switch_test_pass`
- `rollback_rehearsal_pass`
- `post_langgraph_disable_route == framework_scenario_candidate`
- `safe_router_rollback_probe_pass`
- `baseline_default_unchanged`
- `rollback_route_unchanged`
- `exact_validity_route_unchanged`
- `graphiti_not_enabled`
- `langgraph_not_promoted`

## Verification

```powershell
py -3 -m pytest tests/test_rf8_2_langgraph_canary_config.py tests/test_rf8_2_langgraph_canary_routing_policy.py tests/test_rf8_2_langgraph_live_capture_redaction.py tests/test_rf8_2_preflight_gate.py tests/test_rf8_2_langgraph_observation_gate.py tests/test_rf8_2_langgraph_kill_switch_rollback.py tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py -q
```

Full suite status must be reported honestly. Do not claim clean full suite unless it actually passes.
