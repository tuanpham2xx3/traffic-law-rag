# RF8 Plan - LangGraph Orchestration Experiment

Date: 2026-07-08

## Campaign Goal

RF8 evaluates `langgraph_scenario_candidate` as an experimental orchestration
route for scenario traffic. It does not change the RF7.1 maintenance baseline.

Frozen RF7.1 baseline:

```text
eligible natural scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
rollback route: bm25_safe_router
post-promotion baseline: frozen
LangGraph: not enabled by default
Graphiti: not enabled
```

RF8 may end with `langgraph_experimental_pass`, but that only means the route is
safe enough for a future canary package campaign. It is not a default promotion.

## Sub-agent Critique Checklist

The RF8 plan must not claim too early. The required guardrails are:

- LangGraph is experimental-only and default-off.
- `framework_scenario_candidate` remains the default for eligible natural scenario traffic.
- Exact citation and validity traffic continue to bypass to `bm25_validity_location_locked_candidate`.
- Ambiguous and low-confidence traffic fail closed or route to `bm25_safe_router`.
- Rollback remains `bm25_safe_router`.
- Graphiti remains disabled.
- No OCR, corpus, chunking, index, ranking, or production default changes are allowed.
- Trace artifacts must not contain raw query, full answer, raw chunk text, provider payload, auth, user, or network identifiers.
- Evidence must include smoke, parity, trace redaction, regression, and a final decision gate.

## Decisions

```text
langgraph_experimental_pass
langgraph_keep_experimental
langgraph_blocked
```

`langgraph_experimental_pass` requires all gates to pass and preserves the RF7.1
baseline. `langgraph_keep_experimental` is used for incomplete or non-winning
evidence without safety failures. `langgraph_blocked` is used for any
safety-critical violation.

Safety-critical failures:

- Exact/validity traffic enters LangGraph incorrectly.
- Baseline default route changes.
- Rollback route changes.
- Graphiti is enabled.
- Redaction or answer hygiene leaks appear.
- Unsupported issue answer, cross-issue citation, or exact citation mismatch occurs.

## Artifact Layout

```text
data/laws/eval/rf8/
  freeze/
  design/
  graph_runtime/
  trace_redaction/
  parity_eval/
  regression/
  decision/
```

Required docs:

```text
docs/06-campaigns/traffic-rag-rf8-langgraph-orchestration-experiment-plan.md
docs/06-campaigns/traffic-rag-rf8-implementation-run-2026-07-08.md
```

## WP0 - Freeze RF7.1 Baseline

Required inputs:

```text
data/laws/eval/rf7_1/decision/report.json
data/laws/eval/rf7_1/freeze/rf2_to_rf7_artifact_manifest.json
data/laws/eval/rf7_1/architecture/current_architecture_state.json
data/laws/eval/rf7_1/route_matrix/route_matrix.json
data/laws/eval/rf7_1/rollback/rollback_playbook.json
data/laws/eval/rf7_1/monitoring/monitoring_baseline.json
```

Outputs:

```text
data/laws/eval/rf8/freeze/rf7_1_artifact_manifest.json
data/laws/eval/rf8/freeze/rf7_1_decision_snapshot.json
```

Acceptance:

```text
rf7_1_decision == baseline_freeze_complete
current_scenario_default == framework_scenario_candidate
rollback_route == bm25_safe_router
exact_validity_route == bm25_validity_location_locked_candidate
langgraph_enabled == false
graphiti_enabled == false
```

## WP1 - LangGraph Design Contract

Outputs:

```text
data/laws/eval/rf8/design/langgraph_design.md
data/laws/eval/rf8/design/langgraph_node_contracts.json
data/laws/eval/rf8/design/langgraph_route_policy.json
```

Required nodes:

```text
classify_query
route_query
parse_situation
decompose_issues
retrieve_per_issue
filter_issue_evidence
validate_citations
validate_validity
answer_hygiene
finalize_answer
```

Route policy:

```text
natural_scenario_lookup -> langgraph_scenario_candidate
multi_issue_scenario -> langgraph_scenario_candidate
exception_scenario -> langgraph_scenario_candidate
scenario_validity_lookup -> langgraph_scenario_candidate only if safe; otherwise bm25_validity_location_locked_candidate
exact_citation_bypass -> bm25_validity_location_locked_candidate
validity_bypass -> bm25_validity_location_locked_candidate
ambiguous_citation_bypass -> bm25_safe_router
low_confidence_fallback -> bm25_safe_router
```

## WP2 - Experimental Config Guard

The route is usable only when all experimental guards are valid:

```text
RF8_LANGGRAPH_ENABLED=true
RF8_LANGGRAPH_ROUTE=langgraph_scenario_candidate
RF8_LANGGRAPH_MODE=experimental
RF8_LANGGRAPH_CONFIG_FINGERPRINT=<non-empty>
RF8_LANGGRAPH_KILL_SWITCH=false
```

Default behavior is disabled. Missing config, wrong route, wrong mode, missing
fingerprint, or kill switch activation must fail closed.

## WP3 - Experimental Runtime

Add a thin deterministic orchestration wrapper:

```text
traffic_rag/runtime/langgraph_experiment.py
```

The wrapper may create RF8 evidence and traces. It must not modify production
retrieval, corpus, ranking, parser, validity, answer hygiene, or default routing.

## WP4 - Trace Redaction

Allowed trace fields are metadata only:

```text
request_id, campaign, node, timestamp, query_type, served_route,
served_retriever, fallback_used, fallback_reason, issue counts,
safety counters, latency_ms, config_fingerprint
```

Disallowed fields:

```text
raw_query, retrieval_query, full_answer, source_span, raw_chunk_text,
provider_payload, messages, prompt, user_id, email, phone, ip_address,
access_token, refresh_token, cookie, authorization
```

## WP5 - Graph Smoke Gate

Gate:

```text
traffic_eval/gates/rf8_langgraph_smoke_gate.py
```

Outputs:

```text
data/laws/eval/rf8/graph_runtime/graph_smoke_report.json
data/laws/eval/rf8/graph_runtime/graph_smoke_summary.md
data/laws/eval/rf8/graph_runtime/graph_smoke_failures.jsonl
```

Acceptance:

```text
langgraph_smoke_pass == true
route_mismatch_count == 0
exact_validity_regression_count == 0
low_confidence_mismatch_count == 0
redaction_scan_violation_count == 0
```

## WP6 - Parity Eval Against RF7.1 Baseline

Gate:

```text
traffic_eval/gates/rf8_langgraph_parity_gate.py
```

Minimum evidence:

```text
case_count >= 50
safety_counter_total == 0
exact_validity_regression_count == 0
latency_p95_ms <= 500
latency_p99_ms <= 1000
node_error_count == 0
candidate quality metrics >= baseline quality metrics
```

## WP7 - Regression Gate

Gate:

```text
traffic_eval/gates/rf8_regression_gate.py
```

Acceptance:

```text
rf7_1_regression_pass == true
baseline_default_unchanged == true
rollback_route_unchanged == true
exact_validity_route_unchanged == true
langgraph_not_enabled_by_default == true
graphiti_not_enabled == true
```

## WP8 - Decision Gate

Gate:

```text
traffic_eval/gates/rf8_langgraph_decision_gate.py
```

Required for `langgraph_experimental_pass`:

```text
rf7_1_freeze_valid
langgraph_design_valid
langgraph_default_off
langgraph_config_fail_closed
langgraph_smoke_pass
trace_redaction_violation_count == 0
langgraph_parity_pass
rf8_regression_pass
baseline_default_unchanged
rollback_route_unchanged
exact_validity_route_unchanged
graphiti_not_enabled
safety_counter_total == 0
exact_validity_regression_count == 0
latency_budget_pass
node_error_rate_within_threshold
redaction_scan_pass
```

## Verification

Targeted tests:

```powershell
py -3 -m pytest tests/test_rf8_langgraph_experiment.py tests/test_rf8_langgraph_decision_gate.py -q
```

Regression subset:

```powershell
py -3 -m pytest tests/test_rf8_langgraph_experiment.py tests/test_rf8_langgraph_decision_gate.py tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_phase8_router.py -q
```

Full suite must not be claimed clean unless it is actually run and clean.
