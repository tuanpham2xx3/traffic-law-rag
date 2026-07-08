# RF9 Plan - Graphiti Sidecar Experiment

## 0. Campaign Goal

RF9 evaluates Graphiti as a read-only experimental sidecar for traffic-law RAG after RF8.4 produced:

```text
production_adapter_wired
```

RF9 introduces the experimental route:

```text
langgraph_graphiti_sidecar_candidate
```

This route is sidecar-only. It is not a production default, not a canary, and not a promotion.

## 1. Baseline

RF8.4 baseline remains frozen:

- Production natural scenario default: `langgraph_scenario_candidate`
- Exact/validity route: `bm25_validity_location_locked_candidate`
- Safe fallback/rollback route: `bm25_safe_router`
- Previous stable route: `framework_scenario_candidate`
- Graphiti: not promoted and not production default

## 2. Non-Goals

RF9 does not:

- Promote Graphiti.
- Change production default.
- Replace `langgraph_scenario_candidate`.
- Change exact/validity routing.
- Remove `bm25_safe_router`.
- Let Graphiti answer directly.
- Let Graphiti generate citations.
- Let Graphiti override validity metadata.
- Store raw user queries or raw chunk text in graph/trace.
- Use online learning.
- Claim full-suite clean unless the full suite actually passes.

## 3. Sidecar Contract

Graphiti can:

- Suggest graph relation hints.
- Suggest entity and issue expansion hints.
- Suggest temporal relation hints.
- Filter candidate evidence IDs.
- Enrich diagnostic traces with counts and IDs only.

Graphiti cannot:

- Be source of truth.
- Generate final citations.
- Override validity metadata.
- Route exact citation or validity traffic.
- Bypass answer hygiene.
- Store raw query, raw chunk text, prompts, provider payloads, or user identifiers.

The source of truth remains:

- Legal corpus chunks.
- Validity metadata.
- `bm25_validity_location_locked_candidate`.
- Citation validation.
- Answer hygiene.

## 4. Artifact Layout

```text
data/laws/eval/rf9/
  freeze/
  design/
  graph_build/
  sidecar_runtime/
  smoke/
  parity_eval/
  trace_redaction/
  regression/
  decision/
```

Docs:

- `docs/06-campaigns/traffic-rag-rf9-graphiti-sidecar-experiment-plan.md`
- `docs/06-campaigns/traffic-rag-rf9-implementation-run-2026-07-08.md`

## 5. Work Packages

WP0 freezes RF8.4:

- `rf8_4_artifact_manifest.json`
- `rf8_4_decision_snapshot.json`

WP1 creates sidecar design:

- `graphiti_sidecar_design.md`
- `graphiti_schema_contract.json`
- `graphiti_route_policy.json`

WP2 enforces config guard:

- Graphiti default off.
- Read-only true.
- Online writes false.
- Production default unchanged.
- Graphiti route rejected by production config and retriever env variant.

WP3 builds offline graph:

- Graph facts come from corpus chunk metadata.
- Every fact has source doc and source chunk provenance.
- Raw chunk text is not copied into graph facts.

WP4 runs sidecar runtime:

- Natural scenario can use `langgraph_graphiti_sidecar_candidate`.
- Exact/validity bypasses Graphiti.
- Graphiti unavailable or unsafe expansion falls back to `langgraph_scenario_candidate`.
- Severe failure falls back to `bm25_safe_router`.

WP5 enforces trace redaction:

- Trace allows ids, counts, route, query type, fallback reason, latency, fingerprint.
- Trace blocks raw query, raw chunk text, prompts, messages, provider payloads, auth material, and user identifiers.

WP6 runs smoke gate.

WP7 runs parity against `langgraph_scenario_candidate`.

WP8 runs RF regression subset.

WP9 produces final decision.

## 6. Gates

- `traffic_eval/gates/rf9_graph_build_gate.py`
- `traffic_eval/gates/rf9_graphiti_sidecar_smoke_gate.py`
- `traffic_eval/gates/rf9_graphiti_trace_redaction_gate.py`
- `traffic_eval/gates/rf9_graphiti_parity_gate.py`
- `traffic_eval/gates/rf9_regression_gate.py`
- `traffic_eval/gates/rf9_graphiti_decision_gate.py`

## 7. Tests

- `tests/test_rf9_graphiti_config.py`
- `tests/test_rf9_graph_build_gate.py`
- `tests/test_rf9_graphiti_schema.py`
- `tests/test_rf9_graphiti_sidecar_runtime.py`
- `tests/test_rf9_graphiti_trace_redaction_gate.py`
- `tests/test_rf9_graphiti_sidecar_smoke_gate.py`
- `tests/test_rf9_graphiti_parity_gate.py`
- `tests/test_rf9_regression_gate.py`
- `tests/test_rf9_graphiti_decision_gate.py`

## 8. Verification

Targeted:

```powershell
py -3 -m pytest tests/test_rf9_graphiti_config.py tests/test_rf9_graph_build_gate.py tests/test_rf9_graphiti_schema.py tests/test_rf9_graphiti_sidecar_runtime.py tests/test_rf9_graphiti_trace_redaction_gate.py tests/test_rf9_graphiti_sidecar_smoke_gate.py tests/test_rf9_graphiti_parity_gate.py tests/test_rf9_regression_gate.py tests/test_rf9_graphiti_decision_gate.py -q
```

Decision:

```powershell
py -3 -m traffic_eval.gates.rf9_graphiti_decision_gate --out-dir data/laws/eval/rf9/decision --ci
```

Regression subset:

```powershell
py -3 -m pytest tests/test_rf9_graphiti_config.py tests/test_rf9_graph_build_gate.py tests/test_rf9_graphiti_schema.py tests/test_rf9_graphiti_sidecar_runtime.py tests/test_rf9_graphiti_trace_redaction_gate.py tests/test_rf9_graphiti_sidecar_smoke_gate.py tests/test_rf9_graphiti_parity_gate.py tests/test_rf9_regression_gate.py tests/test_rf9_graphiti_decision_gate.py tests/test_rf8_4_production_adapter_gate.py tests/test_rf8_3_langgraph_campaign_gate.py tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py tests/test_rf8_1_langgraph_canary_package_gate.py tests/test_rf8_langgraph_decision_gate.py tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_answer_generation.py -q
```

## 9. Success Criteria

RF9 can return `graphiti_experimental_pass` only when:

- RF8.4 freeze is valid.
- Graphiti design and schema are valid.
- Graphiti default remains off.
- Graphiti is read-only.
- Online writes are disabled.
- Graph build and provenance pass.
- Graph validation failure count is zero.
- Sidecar smoke passes.
- Trace redaction violations are zero.
- Parity passes without safety regression.
- Regression subset passes.
- Production default remains `langgraph_scenario_candidate`.
- Exact/validity route remains `bm25_validity_location_locked_candidate`.
- Safe fallback/rollback remains `bm25_safe_router`.
- Graphiti is not promoted and is not source of truth.
