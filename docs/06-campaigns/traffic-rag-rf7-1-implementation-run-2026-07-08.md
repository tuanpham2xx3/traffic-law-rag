# RF7.1 Implementation Run - Maintenance Baseline Freeze

Date: 2026-07-08

## Result

Decision: `baseline_freeze_complete`

RF7.1 freezes the stable post-promotion baseline after RF7. It does not
introduce new runtime features, does not change routing, and does not enable
LangGraph or Graphiti.

## RF2-RF7 Decision Chain

```text
RF2: prepare_canary_package
RF3: ready_for_controlled_canary
RF4: controlled_canary_observed_pass
RF5: default_promotion_ready
RF6: default_promoted
RF7: post_promotion_stable
RF7.1: baseline_freeze_complete
```

## Implementation

- Added `traffic_rag/runtime/framework_maintenance_baseline.py`.
- Added `traffic_eval/gates/rf7_1_baseline_freeze_gate.py`.
- Added `tests/test_rf7_1_baseline_freeze_gate.py`.
- Added `docs/06-campaigns/traffic-rag-rf7-1-maintenance-baseline-freeze-plan.md`.
- Materialized RF7.1 baseline artifacts under `data/laws/eval/rf7_1/`.

RF7.1 is documentation, artifact freeze, and validation only. No routing,
retrieval, corpus, parser, ranker, LangGraph, Graphiti, or promotion behavior was
changed.

## Frozen Baseline

Current architecture state:

```text
safe router: bm25_safe_router
scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
rollback route: bm25_safe_router
situation parser: enabled
query decomposer: enabled
issue-level evidence filtering: enabled
answer hygiene: enabled
redaction: enabled
LangGraph: not_enabled
Graphiti: not_enabled
```

Current route matrix:

```text
natural_scenario_lookup -> framework_scenario_candidate
multi_issue_scenario -> framework_scenario_candidate
exception_scenario -> framework_scenario_candidate
scenario_validity_lookup -> framework_scenario_candidate only if safe scenario-validity gate passes; otherwise bm25_validity_location_locked_candidate
exact_citation_lookup -> bm25_validity_location_locked_candidate
validity_lookup -> bm25_validity_location_locked_candidate
ambiguous_citation_lookup -> bm25_safe_router or fail-closed
low_confidence_scenario -> bm25_safe_router
fallback/refusal -> bm25_safe_router or controlled refusal path
```

Rollback playbook:

```text
1. Detect hard-stop condition.
2. Enable rollback/kill switch.
3. Force eligible natural scenario traffic back to bm25_safe_router.
4. Verify exact/validity route remains bm25_validity_location_locked_candidate.
5. Run rollback smoke.
6. Check redaction/safety counters.
7. Write rollback report.
8. Open fix campaign if issue is confirmed.
```

## Evidence Artifacts

- Freeze manifest: `data/laws/eval/rf7_1/freeze/rf2_to_rf7_artifact_manifest.json`
- Decision summary: `data/laws/eval/rf7_1/freeze/rf2_to_rf7_decision_summary.json`
- Architecture state: `data/laws/eval/rf7_1/architecture/current_architecture_state.json`
- Route matrix: `data/laws/eval/rf7_1/route_matrix/route_matrix.json`
- Rollback playbook: `data/laws/eval/rf7_1/rollback/rollback_playbook.json`
- Monitoring baseline: `data/laws/eval/rf7_1/monitoring/monitoring_baseline.json`
- Full-suite status: `data/laws/eval/rf7_1/regression/full_suite_status.json`
- Decision report: `data/laws/eval/rf7_1/decision/report.json`

## Monitoring Baseline

```text
rf7_decision: post_promotion_stable
observation_rows: 100
router_rows: 100
route_mismatch_count: 0
schema_violation_count: 0
duplicate_request_id_count: 0
redaction_violation_count: 0
safety_counter_total: 0
latency_p95_ms: 84.0
latency_p99_ms: 84.0
rollback_event_count: 5
```

## Gate Results

```powershell
py -3 -m traffic_eval.gates.rf7_1_baseline_freeze_gate --ci --require-complete
```

Result: `baseline_freeze_complete`

Gate metrics:

- `artifact_count`: `12`
- `observation_rows`: `100`
- `router_rows`: `100`
- `route_mismatch_count`: `0`
- `schema_violation_count`: `0`
- `duplicate_request_id_count`: `0`
- `redaction_violation_count`: `0`
- `safety_counter_total`: `0`
- `latency_p95_ms`: `84.0`
- `latency_p99_ms`: `84.0`
- `rollback_event_count`: `5`

## Regression

```powershell
py -3 -m pytest tests/test_rf7_1_baseline_freeze_gate.py -q
```

Result: `3 passed`

```powershell
py -3 -m pytest tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_phase8_router.py -q
```

Result: `74 passed`

Full suite was not run in RF7.1; no clean full-suite claim is made. RF5 used a
waiver for known unrelated failures, and any future major promotion should run
the full suite or renew an explicit waiver.

## Final State

```text
RF7.1 decision: baseline_freeze_complete
eligible natural scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
rollback route: bm25_safe_router
post-promotion baseline: frozen
LangGraph: not enabled
Graphiti: not enabled
```

Recommended next campaign: `RF8 - LangGraph Orchestration Experiment`.

Graphiti should remain a later sidecar campaign, such as
`RF9 - Graphiti Sidecar Experiment`.
