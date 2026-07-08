# RF9 Implementation Run - Graphiti Sidecar Experiment

Date: 2026-07-08

Final decision: `graphiti_experimental_pass`

## Summary

RF9 evaluates Graphiti as a read-only experimental sidecar only. Graphiti is not promoted, is not the source of truth, does not replace `langgraph_scenario_candidate` as the current production default, does not change exact/validity routing, and does not remove `bm25_safe_router`.

## Implemented

- Added RF9 Graphiti sidecar schema/config helpers under `traffic_rag/graphiti_sidecar/`.
- Added offline graph builder from corpus chunk metadata.
- Added graph provenance and trace redaction validators.
- Added experimental sidecar runtime policy in `traffic_rag/runtime/graphiti_sidecar_runtime.py`.
- Added RF9 artifact materializer in `traffic_rag/runtime/graphiti_sidecar_experiment.py`.
- Added RF9 gates for graph build, smoke, trace redaction, parity, regression, and final decision.
- Added RF9 tests for config guards, graph schema, graph build, runtime fallback, trace redaction, parity, regression, and decision.

## Guardrails

- `ProductionConfig(default_retriever="langgraph_graphiti_sidecar_candidate")` is rejected.
- `RETRIEVER_VARIANT=langgraph_graphiti_sidecar_candidate` is rejected.
- Graphiti route is not added to the production retriever env registry.
- Exact/validity traffic bypasses Graphiti and remains on `bm25_validity_location_locked_candidate`.
- Low-confidence fallback and severe failure use `bm25_safe_router`.
- Graphiti unavailable or unsafe expansion falls back to `langgraph_scenario_candidate`.
- Trace artifacts do not include raw query, raw chunk text, prompt, messages, provider payload, auth material, or user identifiers.

## Artifacts

- `data/laws/eval/rf9/freeze/rf8_4_artifact_manifest.json`
- `data/laws/eval/rf9/freeze/rf8_4_decision_snapshot.json`
- `data/laws/eval/rf9/design/graphiti_sidecar_design.md`
- `data/laws/eval/rf9/design/graphiti_schema_contract.json`
- `data/laws/eval/rf9/design/graphiti_route_policy.json`
- `data/laws/eval/rf9/graph_build/graph_build_report.json`
- `data/laws/eval/rf9/graph_build/graph_provenance_report.json`
- `data/laws/eval/rf9/graph_build/graph_validation_failures.jsonl`
- `data/laws/eval/rf9/sidecar_runtime/sidecar_smoke_report.json`
- `data/laws/eval/rf9/sidecar_runtime/sidecar_trace_sample.jsonl`
- `data/laws/eval/rf9/smoke/smoke_report.json`
- `data/laws/eval/rf9/trace_redaction/trace_redaction_report.json`
- `data/laws/eval/rf9/parity_eval/parity_report.json`
- `data/laws/eval/rf9/regression/regression_report.json`
- `data/laws/eval/rf9/decision/report.json`

## Gate Results

Targeted RF9 tests:

```powershell
py -3 -m pytest tests/test_rf9_graphiti_config.py tests/test_rf9_graph_build_gate.py tests/test_rf9_graphiti_schema.py tests/test_rf9_graphiti_sidecar_runtime.py tests/test_rf9_graphiti_trace_redaction_gate.py tests/test_rf9_graphiti_sidecar_smoke_gate.py tests/test_rf9_graphiti_parity_gate.py tests/test_rf9_regression_gate.py tests/test_rf9_graphiti_decision_gate.py -q
```

Result: `13 passed`

Decision gate:

```powershell
py -3 -m traffic_eval.gates.rf9_graphiti_decision_gate --out-dir data/laws/eval/rf9/decision --ci
```

Result:

```json
{"decision": "graphiti_experimental_pass", "report": "data\\laws\\eval\\rf9\\decision\\report.json"}
```

Individual gates:

- Graph build: `graph_build_pass`
- Smoke: `sidecar_smoke_pass`
- Trace redaction: `trace_redaction_pass`
- Parity: `graphiti_parity_pass`
- Regression: `rf9_regression_pass`

Regression subset:

```powershell
py -3 -m pytest tests/test_rf9_graphiti_config.py tests/test_rf9_graph_build_gate.py tests/test_rf9_graphiti_schema.py tests/test_rf9_graphiti_sidecar_runtime.py tests/test_rf9_graphiti_trace_redaction_gate.py tests/test_rf9_graphiti_sidecar_smoke_gate.py tests/test_rf9_graphiti_parity_gate.py tests/test_rf9_regression_gate.py tests/test_rf9_graphiti_decision_gate.py tests/test_rf8_4_production_adapter_gate.py tests/test_rf8_3_langgraph_campaign_gate.py tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py tests/test_rf8_1_langgraph_canary_package_gate.py tests/test_rf8_langgraph_decision_gate.py tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_answer_generation.py -q
```

Result: `99 passed`

## Full Suite Status

Full suite clean is not claimed in RF9. The recorded evidence is the targeted RF9 test set and RF regression subset above.

## Next Step

RF9.1 can package `langgraph_graphiti_sidecar_candidate` for a bounded sidecar canary. RF9.1 should not promote Graphiti by default.
