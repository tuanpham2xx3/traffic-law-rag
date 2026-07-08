# RF7.1 Plan - Maintenance Baseline Freeze After Post-promotion Stability

Date: 2026-07-08

## Campaign Goal

RF7.1 freezes the stable post-promotion baseline after RF7. It does not introduce
new runtime features, does not change routing, and does not enable LangGraph or
Graphiti.

RF7 ended with:

```text
decision: post_promotion_stable
eligible natural scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
rollback route: bm25_safe_router
LangGraph: not enabled
Graphiti: not enabled
```

RF7.1 records this state as the maintenance baseline before RF8 experiments.

## Non-goals

- Do not add LangGraph.
- Do not add Graphiti.
- Do not change parser, ranker, corpus, or index paths.
- Do not change default routing.
- Do not change rollback routing.
- Do not change exact citation or validity routing.
- Do not promote any new candidate.
- Do not claim full-suite cleanliness unless the full suite is actually run and clean.

Bug fixes or tuning discovered during RF7.1 must open a separate campaign.

## Sub-agent Critique Checklist

The RF7.1 baseline cannot be treated as a new promotion. It must be a freeze of
the already-passed RF7 state. The gate must fail if exact/validity traffic is
claimed to use the framework route, if rollback no longer points to
`bm25_safe_router`, if LangGraph or Graphiti are enabled, or if the full suite is
claimed clean without evidence. It must also avoid runtime code changes; RF7.1 is
documentation, artifact, and gate work only.

## Artifact Layout

```text
data/laws/eval/rf7_1/
  freeze/
  architecture/
  route_matrix/
  rollback/
  monitoring/
  regression/
  decision/
```

Required docs:

```text
docs/06-campaigns/traffic-rag-rf7-1-maintenance-baseline-freeze-plan.md
docs/06-campaigns/traffic-rag-rf7-1-implementation-run-2026-07-08.md
```

## WP0 - Freeze RF2-RF7 Artifacts

Outputs:

```text
data/laws/eval/rf7_1/freeze/rf2_to_rf7_artifact_manifest.json
data/laws/eval/rf7_1/freeze/rf2_to_rf7_decision_summary.json
data/laws/eval/rf7_1/freeze/freeze_summary.md
```

Required decisions:

```text
RF2: prepare_canary_package
RF3: ready_for_controlled_canary
RF4: controlled_canary_observed_pass
RF5: default_promotion_ready
RF6: default_promoted
RF7: post_promotion_stable
```

## WP1 - Architecture State Snapshot

Outputs:

```text
data/laws/eval/rf7_1/architecture/current_architecture_state.json
data/laws/eval/rf7_1/architecture/current_architecture_state.md
```

Required state:

```text
scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
rollback route: bm25_safe_router
LangGraph: not_enabled
Graphiti: not_enabled
```

## WP2 - Route Matrix Snapshot

Outputs:

```text
data/laws/eval/rf7_1/route_matrix/route_matrix.json
data/laws/eval/rf7_1/route_matrix/route_matrix.md
```

Required route matrix:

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

## WP3 - Rollback Playbook Snapshot

Outputs:

```text
data/laws/eval/rf7_1/rollback/rollback_playbook.json
data/laws/eval/rf7_1/rollback/rollback_playbook.md
```

Hard-stop conditions:

- Redaction leak.
- Exact citation routed through framework.
- Validity route changed.
- Unsupported issue answer.
- Cross-issue citation.
- Answer hygiene leak.
- Route mismatch.
- Rollback probe failed.
- Forbidden config drift.

## WP4 - Monitoring Baseline Snapshot

Outputs:

```text
data/laws/eval/rf7_1/monitoring/monitoring_baseline.json
data/laws/eval/rf7_1/monitoring/monitoring_baseline.md
```

Required RF7 baseline:

```text
observation rows: 100
router rows: 100
route mismatch: 0
schema violation: 0
duplicate request id: 0
redaction violation: 0
safety counter total: 0
latency p95/p99: 84.0ms / 84.0ms
rollback events: 5
```

## WP5 - Known Full-suite Status

Outputs:

```text
data/laws/eval/rf7_1/regression/full_suite_status.json
data/laws/eval/rf7_1/regression/full_suite_status.md
```

RF7 did not run the full suite and did not claim a clean full-suite result. RF7.1
must preserve that honesty unless the full suite is run during RF7.1.

## WP6 - Baseline Freeze Gate

New gate:

```text
traffic_eval/gates/rf7_1_baseline_freeze_gate.py
```

Required checks:

- `rf2_to_rf7_manifest_valid`
- `rf7_decision_is_post_promotion_stable`
- `architecture_snapshot_valid`
- `route_matrix_valid`
- `rollback_playbook_valid`
- `monitoring_baseline_valid`
- `full_suite_status_honest`
- `scenario_default_is_framework_scenario_candidate`
- `rollback_route_is_bm25_safe_router`
- `exact_validity_route_is_bm25_validity_location_locked_candidate`
- `langgraph_not_enabled`
- `graphiti_not_enabled`
- `redaction_scan_pass`

Decisions:

```text
baseline_freeze_complete
baseline_freeze_incomplete
baseline_freeze_blocked
```

Blocking conditions:

- RF7 decision missing or not `post_promotion_stable`.
- Exact/validity traffic claimed to use framework route.
- Rollback route is not `bm25_safe_router`.
- LangGraph or Graphiti enabled.
- Full suite falsely claimed clean.
- Required RF2-RF7 campaign artifact missing.

## Verification

```powershell
py -3 -m pytest tests/test_rf7_1_baseline_freeze_gate.py -q
py -3 -m traffic_eval.gates.rf7_1_baseline_freeze_gate --materialize-baseline --ci --require-complete
```

Regression subset:

```powershell
py -3 -m pytest `
  tests/test_rf7_1_baseline_freeze_gate.py `
  tests/test_rf7_post_promotion_decision_gate.py `
  tests/test_rf6_default_promotion.py `
  tests/test_rf5_rollout.py `
  tests/test_rf4_controlled_canary.py `
  tests/test_rf3_canary_package_gate.py `
  tests/test_rf2_decision_gate.py `
  tests/test_framework_scenario_candidate.py `
  tests/test_retriever_runtime.py `
  tests/test_phase8_router.py `
  -q
```

Full suite is optional for RF7.1 unless the owner requires it. If it is not run,
the run report must say: "Full suite was not run in RF7.1; no clean full-suite
claim is made."

## Success Criteria

RF7.1 succeeds only when the final decision is:

```text
baseline_freeze_complete
```

Final expected state:

```text
eligible natural scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
rollback route: bm25_safe_router
post-promotion baseline: frozen
LangGraph: not enabled
Graphiti: not enabled
```

