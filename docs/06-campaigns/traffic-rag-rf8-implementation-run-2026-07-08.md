# RF8 Implementation Run - LangGraph Orchestration Experiment

Date: 2026-07-08

## Result

Decision: `langgraph_experimental_pass`

RF8 evaluates LangGraph as an experimental orchestration layer only. RF8 does
not change the stable RF7.1 baseline, does not replace
`framework_scenario_candidate` as the current natural-scenario default, does not
change rollback routing, and does not enable Graphiti.

## RF7.1 Baseline

Frozen baseline before RF8:

```text
RF7.1 decision: baseline_freeze_complete
eligible natural scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
rollback route: bm25_safe_router
post-promotion baseline: frozen
LangGraph: not enabled
Graphiti: not enabled
```

## Implementation

- Added `traffic_rag/orchestration/__init__.py`.
- Added `traffic_rag/orchestration/langgraph_runtime.py`.
- Added `traffic_rag/orchestration/langgraph_state.py`.
- Added `traffic_rag/orchestration/langgraph_nodes.py`.
- Added `traffic_rag/orchestration/langgraph_trace.py`.
- Added `traffic_eval/gates/rf8_langgraph_smoke_gate.py`.
- Added `traffic_eval/gates/rf8_trace_redaction_gate.py`.
- Added `traffic_eval/gates/rf8_langgraph_parity_gate.py`.
- Added `traffic_eval/gates/rf8_regression_gate.py`.
- Added `traffic_eval/gates/rf8_langgraph_decision_gate.py`.
- Added RF8 tests under `tests/test_rf8_*.py`.

RF8 implements a deterministic experimental orchestration harness with strict
node contracts and redacted traces. It does not add
`langgraph_scenario_candidate` to the production retriever variant list and does
not change production default behavior.

## Design

Experimental route:

```text
langgraph_scenario_candidate
```

Node contract:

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
fallback
finalize_answer
```

Route policy:

```text
natural_scenario_lookup -> langgraph_scenario_candidate when experimental flag enabled
exact_citation_lookup -> bm25_validity_location_locked_candidate
validity_lookup -> bm25_validity_location_locked_candidate
ambiguous_citation_lookup -> bm25_safe_router
low_confidence_scenario -> bm25_safe_router
current default unchanged -> framework_scenario_candidate
rollback route -> bm25_safe_router
Graphiti -> not enabled
```

Config semantics:

```text
default: disabled
mode: experimental
kill switch: fail-closed
missing trace dir/fingerprint/unknown route: disabled
```

## Evidence Artifacts

- RF7.1 freeze manifest: `data/laws/eval/rf8/freeze/rf7_1_artifact_manifest.json`
- RF7.1 decision snapshot: `data/laws/eval/rf8/freeze/rf7_1_decision_snapshot.json`
- Design: `data/laws/eval/rf8/design/langgraph_design.md`
- Node contracts: `data/laws/eval/rf8/design/langgraph_node_contracts.json`
- Route policy: `data/laws/eval/rf8/design/langgraph_route_policy.json`
- Smoke report: `data/laws/eval/rf8/graph_runtime/graph_smoke_report.json`
- Trace sample: `data/laws/eval/rf8/graph_runtime/graph_trace_sample.jsonl`
- Trace redaction report: `data/laws/eval/rf8/trace_redaction/trace_redaction_report.json`
- Parity report: `data/laws/eval/rf8/parity_eval/parity_report.json`
- Regression report: `data/laws/eval/rf8/regression/regression_report.json`
- Decision report: `data/laws/eval/rf8/decision/report.json`

## Gate Results

```powershell
py -3 -m traffic_eval.gates.rf8_langgraph_smoke_gate --ci
py -3 -m traffic_eval.gates.rf8_trace_redaction_gate --ci
py -3 -m traffic_eval.gates.rf8_langgraph_parity_gate --ci
py -3 -m traffic_eval.gates.rf8_regression_gate --ci
py -3 -m traffic_eval.gates.rf8_langgraph_decision_gate --ci --require-pass
```

Results:

- Smoke: `rf8_langgraph_smoke_pass`
- Trace redaction: `rf8_trace_redaction_pass`
- Parity: `rf8_langgraph_parity_pass`
- Regression: `rf8_regression_pass`
- Decision: `langgraph_experimental_pass`

Decision metrics:

- `trace_redaction_violation_count`: `0`
- `safety_counter_total`: `0`
- `exact_validity_regression_count`: `0`
- `latency_p95_ms`: `84.0`
- `latency_p99_ms`: `84.0`
- `node_error_rate`: `0.0`

Smoke metrics:

- smoke cases: `8`
- route mismatch count: `0`
- exact/validity bypass: pass
- low-confidence fallback: pass

Parity metrics:

- parity cases: `64`
- required fact recall delta: `0.0`
- citation recall delta: `0.0`
- citation precision delta: `0.0`
- refusal accuracy delta: `0.0`
- fallback rate: `0.375`

## Regression

```powershell
$files = Get-ChildItem -LiteralPath tests -Filter 'test_rf8_*.py' | ForEach-Object { $_.FullName }; py -3 -m pytest $files -q
```

Result: `16 passed`

```powershell
py -3 -m pytest tests/test_rf8_langgraph_config.py tests/test_rf8_langgraph_runtime.py tests/test_rf8_langgraph_trace_redaction.py tests/test_rf8_langgraph_smoke_gate.py tests/test_rf8_langgraph_parity_gate.py tests/test_rf8_regression_gate.py tests/test_rf8_langgraph_decision_gate.py tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py -q
```

Result: `80 passed`

Full suite was not run in RF8; no clean full-suite claim is made.

## Final State

```text
langgraph_scenario_candidate: experimental pass
current natural scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
rollback route: bm25_safe_router
Graphiti: not enabled
```

Recommended next campaign after pass:

```text
RF8.1 - LangGraph Canary Package
```

Graphiti should remain later:

```text
RF9 - Graphiti Sidecar Experiment
```
