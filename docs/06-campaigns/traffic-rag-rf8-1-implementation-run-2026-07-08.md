# RF8.1 Implementation Run - LangGraph Canary Package

Run date: 2026-07-08

## Scope

RF8.1 packages `langgraph_scenario_candidate` for a future controlled canary after RF8 reached `langgraph_experimental_pass`.

This run did not start live canary traffic, did not promote LangGraph, did not replace `framework_scenario_candidate`, did not change rollback routing, and did not enable Graphiti.

## Implementation

Added RF8.1 controlled-canary package gate:

- `traffic_eval/gates/rf8_1_langgraph_canary_package_gate.py`

Added focused RF8.1 regression tests:

- `tests/test_rf8_1_langgraph_canary_config.py`
- `tests/test_rf8_1_langgraph_canary_routing_policy.py`
- `tests/test_rf8_1_langgraph_observability_redaction.py`
- `tests/test_rf8_1_langgraph_kill_switch_rollback.py`
- `tests/test_rf8_1_langgraph_canary_package_gate.py`

RF8.1 package artifacts were materialized under:

- `data/laws/eval/rf8_1/freeze/`
- `data/laws/eval/rf8_1/owner_approval/`
- `data/laws/eval/rf8_1/canary_config/`
- `data/laws/eval/rf8_1/route_policy/`
- `data/laws/eval/rf8_1/observability/`
- `data/laws/eval/rf8_1/rollback/`
- `data/laws/eval/rf8_1/decision/`

## Decision

Final RF8.1 decision:

```txt
ready_for_controlled_canary
```

Decision report:

- `data/laws/eval/rf8_1/decision/report.json`
- `data/laws/eval/rf8_1/decision/decision_report.json`
- `data/laws/eval/rf8_1/decision/summary.md`
- `data/laws/eval/rf8_1/decision/decision.md`
- `data/laws/eval/rf8_1/decision/failures.jsonl`

Key metrics:

| Metric | Value |
| --- | --- |
| `artifact_count` | `8` |
| `trace_redaction_violation_count` | `0` |
| `rollback_event_count` | `5` |
| `max_canary_percent` | `5` |

## Guardrails Verified

- RF8 freeze is valid and RF8 decision is `langgraph_experimental_pass`.
- Owner approval is package-only and excludes controlled canary start, default promotion, framework replacement, and Graphiti enablement.
- LangGraph canary config is default-off.
- Invalid config and kill switch fail closed to `framework_scenario_candidate`.
- Exact citation and validity traffic remain on `bm25_validity_location_locked_candidate`.
- Ambiguous and low-confidence traffic route to `bm25_safe_router`.
- Observation, router access, and node trace schemas pass redaction checks.
- Trace redaction violation count is `0`.
- Rollback rehearsal passes.
- Baseline natural-scenario default remains `framework_scenario_candidate`.
- Rollback route remains `bm25_safe_router`.
- Graphiti remains disabled.

## Verification

RF8.1 gate:

```txt
py -3 -m traffic_eval.gates.rf8_1_langgraph_canary_package_gate --materialize-package --ci --require-ready
```

Result:

```txt
{"decision": "ready_for_controlled_canary", "out_dir": "data\\laws\\eval\\rf8_1\\decision"}
```

Focused RF8.1 tests:

```txt
py -3 -m pytest tests/test_rf8_1_langgraph_canary_config.py tests/test_rf8_1_langgraph_canary_routing_policy.py tests/test_rf8_1_langgraph_observability_redaction.py tests/test_rf8_1_langgraph_kill_switch_rollback.py tests/test_rf8_1_langgraph_canary_package_gate.py -q
```

Result:

```txt
13 passed
```

Regression subset:

```txt
py -3 -m pytest tests/test_rf8_1_langgraph_canary_config.py tests/test_rf8_1_langgraph_canary_routing_policy.py tests/test_rf8_1_langgraph_observability_redaction.py tests/test_rf8_1_langgraph_kill_switch_rollback.py tests/test_rf8_1_langgraph_canary_package_gate.py tests/test_rf8_langgraph_decision_gate.py tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_phase8_router.py -q
```

Result:

```txt
88 passed
```

Full test suite was not run in RF8.1, so this run does not claim full-suite clean status.

## Remaining Boundary

RF8.1 stops at canary-package readiness. A later campaign must provide a separate explicit approval and live evidence plan before any controlled canary start, rollout, default promotion, or Graphiti enablement.
