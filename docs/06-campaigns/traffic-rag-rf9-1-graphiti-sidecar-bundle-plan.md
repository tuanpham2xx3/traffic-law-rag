# RF9.1 Plan - Graphiti Sidecar Canary, Rollout, Production Attach, Monitoring & Freeze Bundle

## Campaign Goal

RF9.1 turns the RF9 experimental Graphiti sidecar pass into a controlled canary-to-freeze bundle. The only allowed production attach shape is:

- Production natural-scenario route remains `langgraph_scenario_candidate`.
- Graphiti is enabled only as a read-only sidecar for eligible natural scenario requests.
- Graphiti is not a source of truth, not a production retriever default, and not an online learning/write path.
- Exact citation and validity traffic remains on `bm25_validity_location_locked_candidate`.
- Low confidence, ambiguous, and emergency rollback traffic remains on `bm25_safe_router`.

## Stages

1. Stage A - Canary package ready: validate RF9 `graphiti_experimental_pass`, artifact manifest, default-off canary config, owner approval, redaction, rollback rehearsal, exact/validity bypass, and safe fallback preservation.
2. Stage B - Controlled canary observed pass: collect joined observation/router/sidecar trace evidence for candidate and control traffic with zero route mismatch, zero redaction leak, zero accepted false expansion, and rollback ready.
3. Stage C - Rollout readiness pass: expand canary evidence while preserving required fact recall, citation precision/recall, refusal accuracy, validity accuracy, graph expansion precision, and latency gates.
4. Stage D - Production sidecar attached: flip only `graphiti_sidecar_enabled_for_langgraph` and `graphiti_sidecar_mode`; keep production route `langgraph_scenario_candidate`.
5. Stage E - Post-attach stable: monitor at least 100 rows including natural scenario, exact validity, low-confidence fallback, and Graphiti-unavailable fallback checks.
6. Stage F - Baseline freeze complete: freeze architecture, route matrix, rollback playbook, monitoring baseline, and honest regression status.

## Gates

- `traffic_eval.gates.rf9_1_graphiti_canary_package_gate`
- `traffic_eval.gates.rf9_1_graphiti_controlled_canary_gate`
- `traffic_eval.gates.rf9_1_graphiti_rollout_readiness_gate`
- `traffic_eval.gates.rf9_1_graphiti_production_attach_gate`
- `traffic_eval.gates.rf9_1_graphiti_post_attach_monitoring_gate`
- `traffic_eval.gates.rf9_1_graphiti_baseline_freeze_gate`
- `traffic_eval.gates.rf9_1_graphiti_bundle_gate`

The final successful decision is `graphiti_sidecar_bundle_complete`. A rollback path must emit `graphiti_sidecar_rollback_executed`.

## Hard Invariants

- `langgraph_graphiti_sidecar_candidate` must not be added to production `ALLOWED_RETRIEVER_VARIANTS`.
- `ProductionConfig(default_retriever="langgraph_graphiti_sidecar_candidate")` must fail validation.
- `RETRIEVER_VARIANT=langgraph_graphiti_sidecar_candidate` must be rejected.
- `production_read_only_sidecar` is an explicit Graphiti sidecar mode, not a retriever variant.
- Graphiti trace rows must never persist raw queries, raw chunk text, prompts, provider payloads, user identifiers, or authorization material.
- Full-suite clean must not be claimed unless a full suite was actually run.

## Implementation Outputs

- Runtime bundle: `traffic_rag/runtime/graphiti_sidecar_bundle.py`
- Runtime re-export modules for RF9.1 stages.
- Stage gates under `traffic_eval/gates/rf9_1_*.py`
- Tests under `tests/test_rf9_1_*.py`
- Materialized artifacts under `data/laws/eval/rf9_1/`

