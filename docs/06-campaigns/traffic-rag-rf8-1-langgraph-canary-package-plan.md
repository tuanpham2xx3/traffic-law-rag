# RF8.1 Plan - LangGraph Canary Package for `langgraph_scenario_candidate`

## Campaign Goal

RF8.1 packages `langgraph_scenario_candidate` for a future controlled canary after RF8 produced `langgraph_experimental_pass`.

RF8.1 does not start live canary traffic, does not promote LangGraph, does not replace `framework_scenario_candidate` as the current natural-scenario default, does not change rollback routing, and does not enable Graphiti.

Final decision must be one of:

- `ready_for_controlled_canary`
- `keep_experimental`
- `blocked`

Current baseline remains:

- natural scenario default: `framework_scenario_candidate`
- exact/validity route: `bm25_validity_location_locked_candidate`
- rollback route: `bm25_safe_router`
- LangGraph: experimental only
- Graphiti: not enabled

## Critic Checklist

Invariant checks must block the package if any of these fail:

- Exact citation traffic bypasses LangGraph.
- Validity traffic remains on `bm25_validity_location_locked_candidate`, except future explicitly safe scenario-validity canary cases.
- Ambiguous citation and low-confidence traffic fail closed or use `bm25_safe_router`.
- Kill switch returns canary-assigned scenario traffic to `framework_scenario_candidate`.
- System rollback remains `bm25_safe_router`.
- Trace schemas never allow raw query, raw chunk text, prompts, provider payloads, credentials, cookies, or personal identifiers.
- RF8.1 cannot claim live canary, promotion, default replacement, Graphiti enablement, or clean full suite unless actually proven.

## Artifact Layout

RF8.1 writes artifacts under:

```txt
data/laws/eval/rf8_1/
  freeze/
  owner_approval/
  canary_config/
  route_policy/
  observability/
  rollback/
  decision/
```

Required artifacts:

```txt
data/laws/eval/rf8_1/freeze/rf8_artifact_manifest.json
data/laws/eval/rf8_1/freeze/rf8_decision_snapshot.json
data/laws/eval/rf8_1/owner_approval/langgraph_canary_owner_approval.json
data/laws/eval/rf8_1/canary_config/langgraph_canary_config.json
data/laws/eval/rf8_1/canary_config/config_fingerprint.json
data/laws/eval/rf8_1/route_policy/langgraph_canary_route_policy.json
data/laws/eval/rf8_1/observability/langgraph_observation_schema.json
data/laws/eval/rf8_1/observability/langgraph_router_access_schema.json
data/laws/eval/rf8_1/observability/langgraph_node_trace_schema.json
data/laws/eval/rf8_1/observability/langgraph_trace_redaction_report.json
data/laws/eval/rf8_1/rollback/rollback_rehearsal_report.json
data/laws/eval/rf8_1/decision/report.json
data/laws/eval/rf8_1/decision/summary.md
data/laws/eval/rf8_1/decision/decision.md
data/laws/eval/rf8_1/decision/failures.jsonl
```

## Work Packages

WP0 freezes RF8 experimental evidence.

Required RF8 inputs:

- `data/laws/eval/rf8/decision/report.json`
- `data/laws/eval/rf8/parity_eval/parity_report.json`
- `data/laws/eval/rf8/graph_runtime/graph_smoke_report.json`
- `data/laws/eval/rf8/regression/regression_report.json`
- `data/laws/eval/rf8/trace_redaction/trace_redaction_report.json`
- `docs/06-campaigns/traffic-rag-rf8-implementation-run-2026-07-08.md`

Acceptance:

- `rf8_freeze_valid = true`
- `rf8_decision_is_langgraph_experimental_pass = true`
- baseline default unchanged

WP1 records owner approval for package preparation only.

Approval must explicitly exclude:

- controlled canary start
- production default promotion
- replacing `framework_scenario_candidate`
- Graphiti enablement
- unbounded rollout

WP2 creates canary config.

Config requirements:

- default off
- percent `0`
- max percent `5`
- route `langgraph_scenario_candidate`
- kill switch available
- fail closed to current safe baseline
- Graphiti disabled

WP3 creates route policy.

Routing rules:

- Natural scenario traffic may use LangGraph only if assigned by future canary.
- Exact citation always uses `bm25_validity_location_locked_candidate`.
- Validity always uses `bm25_validity_location_locked_candidate` unless future safe scenario-validity canary explicitly permits.
- Ambiguous citation uses `bm25_safe_router` or fail-closed.
- Low-confidence uses `bm25_safe_router`.
- Kill switch and invalid config return to `framework_scenario_candidate`.

WP4 locks observability and trace redaction.

Allowed schema fields are explicit allowlists for observation, router access, and node traces. Disallowed fields include `raw_query`, `retrieval_query`, `full_answer`, `raw_chunk_text`, `provider_payload`, `messages`, `prompt`, personal identifiers, and auth material.

WP5 rehearses kill switch and rollback.

Required event chain:

- `pre_rollback_langgraph_probe`
- `langgraph_kill_switch_enabled`
- `post_rollback_framework_baseline_probe`
- `safe_router_rollback_probe`
- `exact_validity_route_still_preserved`

WP6 runs the package decision gate.

Gate:

```txt
traffic_eval/gates/rf8_1_langgraph_canary_package_gate.py
```

Required decision checks:

- `rf8_freeze_valid`
- `rf8_decision_is_langgraph_experimental_pass`
- `owner_approval_valid`
- `approval_scope_is_package_only`
- `langgraph_canary_default_off`
- `langgraph_canary_config_fail_closed`
- `kill_switch_disables_langgraph`
- `route_policy_valid`
- `exact_citation_bypass_pass`
- `validity_route_preserved`
- `ambiguous_citation_bypass_pass`
- `low_confidence_fallback_pass`
- `observation_schema_valid`
- `router_access_schema_valid`
- `node_trace_schema_valid`
- `trace_redaction_violation_count == 0`
- `rollback_rehearsal_pass`
- `post_langgraph_disable_route == framework_scenario_candidate`
- `safe_router_rollback_probe_pass`
- `baseline_default_unchanged`
- `rollback_route_unchanged`
- `exact_validity_route_unchanged`
- `graphiti_not_enabled`

## Decision Logic

`ready_for_controlled_canary` means all required checks pass. It only authorizes opening a later controlled-canary campaign.

`keep_experimental` means evidence is incomplete but no safety-critical invariant failed.

`blocked` means a safety-critical failure was detected.

Safety-critical failures include:

- exact/validity routed through LangGraph incorrectly
- redaction leak
- raw query or raw chunk trace leak
- rollback rehearsal failure
- kill switch failure
- stable baseline route changed
- safe rollback route changed
- Graphiti enabled
- config does not fail closed

## Verification Commands

```powershell
py -3 -m pytest `
  tests/test_rf8_1_langgraph_canary_config.py `
  tests/test_rf8_1_langgraph_canary_routing_policy.py `
  tests/test_rf8_1_langgraph_observability_redaction.py `
  tests/test_rf8_1_langgraph_kill_switch_rollback.py `
  tests/test_rf8_1_langgraph_canary_package_gate.py `
  -q
```

```powershell
py -3 -m traffic_eval.gates.rf8_1_langgraph_canary_package_gate `
  --materialize-package `
  --ci `
  --require-ready
```

Regression subset:

```powershell
py -3 -m pytest `
  tests/test_rf8_langgraph_decision_gate.py `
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

Full suite status must be reported honestly. Do not claim clean full suite unless it actually passes.

## Final Expected State

If RF8.1 returns `ready_for_controlled_canary`:

```txt
langgraph_scenario_candidate: ready_for_controlled_canary
current natural scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
rollback route: bm25_safe_router
Graphiti: not enabled
LangGraph live canary: not started
```

The next campaign is RF8.2, which may collect controlled canary live evidence for LangGraph.
