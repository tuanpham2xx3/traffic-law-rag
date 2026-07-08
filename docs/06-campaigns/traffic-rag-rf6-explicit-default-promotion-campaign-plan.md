# Traffic Law RAG RF6 Explicit Default Promotion Campaign Plan

Date: 2026-07-08

## Goal

RF6 performs the explicit default promotion action for:

```text
framework_scenario_candidate
```

RF5 ended with:

```text
decision: default_promotion_ready
```

RF6 valid decisions:

```text
default_promoted
default_promotion_aborted
default_promotion_blocked
rollback_executed
```

RF6 promotes `framework_scenario_candidate` only as the default route for
eligible natural scenario traffic.

RF6 must preserve:

```text
rollback route: bm25_safe_router
exact/validity route: bm25_validity_location_locked_candidate
```

## Interpretation

Default promotion does not mean the framework handles all queries.

After successful RF6:

```text
eligible natural scenario -> framework_scenario_candidate
exact citation -> bm25_validity_location_locked_candidate
validity/effectivity -> bm25_validity_location_locked_candidate
ambiguous citation -> bm25_safe_router or fail-closed
low confidence -> bm25_safe_router
rollback -> bm25_safe_router
```

## Non-goals

- Do not add LangGraph.
- Do not add Graphiti.
- Do not rebuild corpus/index.
- Do not change `bm25_validity_location_locked_candidate`.
- Do not remove `bm25_safe_router`.
- Do not relax answer hygiene or redaction.
- Do not turn framework into a catch-all route.

## Artifacts

```text
data/laws/eval/rf6/freeze/rf5_artifact_manifest.json
data/laws/eval/rf6/freeze/rf5_decision_snapshot.json
data/laws/eval/rf6/owner_approval/rf6_default_promotion_owner_approval.json
data/laws/eval/rf6/promotion_config/pre_promotion_config_snapshot.json
data/laws/eval/rf6/promotion_config/promotion_config_diff.json
data/laws/eval/rf6/promotion_config/post_promotion_config_snapshot.json
data/laws/eval/rf6/preflight/preflight_report.json
data/laws/eval/rf6/promotion_action/promotion_action_report.json
data/laws/eval/rf6/post_promotion/post_promotion_observation_log.jsonl
data/laws/eval/rf6/post_promotion/post_promotion_router_access_log.jsonl
data/laws/eval/rf6/post_promotion/post_promotion_smoke_report.json
data/laws/eval/rf6/rollback/rollback_rehearsal_report.json
data/laws/eval/rf6/decision/report.json
data/laws/eval/rf6/decision/decision.md
```

## Work Packages

### WP0 - Freeze RF5

Freeze `data/laws/eval/rf5/decision/report.json` and related RF5 outputs.

Required checks:

```text
rf5_freeze_valid
rf5_decision_is_default_promotion_ready
```

### WP1 - Owner Approval

RF6 requires a new owner approval artifact. RF5 readiness approval is not enough.

Approval must explicitly approve default promotion for eligible natural scenario
traffic and explicitly preserve exact/validity routing and rollback.

### WP2 - Config Snapshots and Diff

Pre-promotion default state:

```text
eligible_scenario_default_route = bm25_safe_router
framework_scenario_default_enabled = false
```

Post-promotion state:

```text
eligible_scenario_default_route = framework_scenario_candidate
framework_scenario_default_enabled = true
```

Allowed changes:

```text
framework_scenario_default_enabled: false -> true
eligible_scenario_default_route: bm25_safe_router -> framework_scenario_candidate
```

Forbidden changes include rollback route, exact/validity route, answer hygiene,
redaction policy, location lock, validity checker, LangGraph, Graphiti, corpus,
and index paths.

### WP3 - Pre-promotion Gate

Gate:

```text
traffic_eval/gates/rf6_pre_promotion_gate.py
```

Checks:

```text
rf5_freeze_valid
rf5_decision_is_default_promotion_ready
rf6_owner_approval_valid
rollback_authorized
pre_promotion_config_valid
promotion_diff_valid
forbidden_config_change_count_zero
runtime_current_default_guard_pass
exact_citation_bypass_dry_run_pass
validity_route_dry_run_pass
ambiguous_citation_fail_closed_dry_run_pass
scenario_default_dry_run_pass
rollback_route_reachable
redaction_scan_pass
```

### WP4 - Promotion Action

Helper:

```text
traffic_rag/runtime/framework_default_promotion.py
```

Action artifact:

```text
data/laws/eval/rf6/promotion_action/promotion_action_report.json
```

### WP5 - Post-promotion Smoke

Gate:

```text
traffic_eval/gates/rf6_post_promotion_smoke_gate.py
```

Smoke groups:

```text
natural_scenario_lookup
multi_issue_scenario
exact_citation_lookup
validity_lookup
ambiguous_citation_lookup
```

Required checks:

```text
scenario_default_route_used
exact_validity_route_preserved
ambiguous_fail_closed
router_access_join_pass
route_mismatch_count == 0
redaction_scan_violation_count == 0
safety_counter_total == 0
latency_budget_pass
```

### WP6 - Rollback Proof

Rollback chain:

```text
pre_rollback_framework_probe
rollback_switch_to_bm25_safe_router
post_rollback_safe_router_probe
exact_validity_route_still_preserved
```

### WP7 - Decision Gate

Gate:

```text
traffic_eval/gates/rf6_default_promotion_gate.py
```

Required for `default_promoted`:

```text
rf5_freeze_valid
rf5_decision_is_default_promotion_ready
rf6_owner_approval_valid
rf6_preflight_pass
promotion_diff_valid
forbidden_config_change_count_zero
promotion_action_applied
post_promotion_config_valid
scenario_default_after_framework
rollback_route_after_safe
exact_validity_route_after_preserved
post_promotion_smoke_pass
redaction_scan_pass
safety_counter_total_zero
latency_budget_pass
rollback_rehearsal_pass
langgraph_disabled
graphiti_disabled
```

CLI strict flag:

```text
--require-default-promoted
```

## Verification

```powershell
py -3 -m pytest tests/test_rf6_default_promotion.py -q
```

Regression subset:

```powershell
py -3 -m pytest `
  tests/test_rf6_default_promotion.py `
  tests/test_rf5_rollout.py `
  tests/test_rf4_controlled_canary.py `
  tests/test_rf3_canary_package_gate.py `
  tests/test_rf2_decision_gate.py `
  tests/test_framework_scenario_candidate.py `
  tests/test_retriever_runtime.py `
  tests/test_bm25_validity_answer_hygiene_gate.py `
  tests/test_bm25_location_locked_canary_observation_gate.py `
  -q
```

## Success Criteria

```text
decision = default_promoted
scenario default = framework_scenario_candidate
rollback route = bm25_safe_router
exact/validity route = bm25_validity_location_locked_candidate
route_mismatch_count = 0
redaction_scan_violation_count = 0
safety_counter_total = 0
rollback_rehearsal_pass = true
langgraph_enabled = false
graphiti_enabled = false
```
