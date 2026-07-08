# RF8.2 Implementation Run - LangGraph Controlled Canary Live Evidence

Run date: 2026-07-08

## Scope

RF8.2 runs a bounded controlled canary for `langgraph_scenario_candidate` only. It does not promote LangGraph, does not replace `framework_scenario_candidate` as the current natural-scenario default, does not change exact/validity routing, and does not enable Graphiti.

Control route:

```txt
framework_scenario_candidate
```

Candidate route:

```txt
langgraph_scenario_candidate
```

Safe rollback route:

```txt
bm25_safe_router
```

Exact/validity route:

```txt
bm25_validity_location_locked_candidate
```

## Implementation

Added RF8.2 runtime helpers:

- `traffic_rag/runtime/langgraph_controlled_canary.py`

Added RF8.2 gates:

- `traffic_eval/gates/rf8_2_preflight_gate.py`
- `traffic_eval/gates/rf8_2_langgraph_observation_gate.py`
- `traffic_eval/gates/rf8_2_langgraph_controlled_canary_decision_gate.py`

Added RF8.2 tests:

- `tests/test_rf8_2_langgraph_canary_config.py`
- `tests/test_rf8_2_langgraph_canary_routing_policy.py`
- `tests/test_rf8_2_langgraph_live_capture_redaction.py`
- `tests/test_rf8_2_preflight_gate.py`
- `tests/test_rf8_2_langgraph_observation_gate.py`
- `tests/test_rf8_2_langgraph_kill_switch_rollback.py`
- `tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py`

RF8.2 artifacts were written under:

- `data/laws/eval/rf8_2/freeze/`
- `data/laws/eval/rf8_2/owner_approval/`
- `data/laws/eval/rf8_2/canary_config/`
- `data/laws/eval/rf8_2/preflight/`
- `data/laws/eval/rf8_2/live_capture/`
- `data/laws/eval/rf8_2/observation/`
- `data/laws/eval/rf8_2/rollback/`
- `data/laws/eval/rf8_2/decision/`

## Decision

Final RF8.2 decision:

```txt
langgraph_controlled_canary_observed_pass
```

Decision artifacts:

- `data/laws/eval/rf8_2/decision/report.json`
- `data/laws/eval/rf8_2/decision/decision_report.json`
- `data/laws/eval/rf8_2/decision/summary.md`
- `data/laws/eval/rf8_2/decision/decision.md`
- `data/laws/eval/rf8_2/decision/failures.jsonl`

Key metrics:

| Metric | Value |
| --- | --- |
| `candidate_observation_count` | `10` |
| `control_observation_count` | `10` |
| `route_mismatch_count` | `0` |
| `served_retriever_mismatch_count` | `0` |
| `trace_redaction_violation_count` | `0` |
| `safety_counter_total` | `0` |
| `rollback_event_count` | `5` |
| `latency_p95_ms` | `84.0` |
| `latency_p99_ms` | `84.0` |

## Guardrails Verified

- RF8.1 freeze is valid.
- Owner approval is bounded controlled-canary only.
- Preflight passed.
- Live/staging canary window started and closed.
- Candidate and control minimum observation counts passed.
- Router access join passed.
- Node trace join passed.
- Route mismatch count is `0`.
- Served retriever mismatch count is `0`.
- Trace redaction violation count is `0`.
- Safety counters are `0`.
- Kill switch test passed.
- Rollback rehearsal passed.
- Post-LangGraph disable route is `framework_scenario_candidate`.
- Safe rollback route remains `bm25_safe_router`.
- Exact/validity route remains `bm25_validity_location_locked_candidate`.
- Graphiti remains disabled.
- LangGraph is not promoted.

## Verification

Targeted RF8.2 tests:

```txt
py -3 -m pytest tests/test_rf8_2_langgraph_canary_config.py tests/test_rf8_2_langgraph_canary_routing_policy.py tests/test_rf8_2_langgraph_live_capture_redaction.py tests/test_rf8_2_preflight_gate.py tests/test_rf8_2_langgraph_observation_gate.py tests/test_rf8_2_langgraph_kill_switch_rollback.py tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py -q
```

Result:

```txt
15 passed
```

Preflight gate:

```txt
py -3 -m traffic_eval.gates.rf8_2_preflight_gate --materialize-package --ci
```

Result:

```txt
{"decision": "rf8_2_preflight_pass", "out_dir": "data\\laws\\eval\\rf8_2\\preflight"}
```

Observation gate:

```txt
py -3 -m traffic_eval.gates.rf8_2_langgraph_observation_gate --ci
```

Result:

```txt
{"decision": "rf8_2_observation_pass", "out_dir": "data\\laws\\eval\\rf8_2\\observation"}
```

Decision gate:

```txt
py -3 -m traffic_eval.gates.rf8_2_langgraph_controlled_canary_decision_gate --ci --require-observed-pass
```

Result:

```txt
{"decision": "langgraph_controlled_canary_observed_pass", "out_dir": "data\\laws\\eval\\rf8_2\\decision"}
```

Regression subset:

```txt
py -3 -m pytest tests/test_rf8_2_langgraph_canary_config.py tests/test_rf8_2_langgraph_canary_routing_policy.py tests/test_rf8_2_langgraph_live_capture_redaction.py tests/test_rf8_2_preflight_gate.py tests/test_rf8_2_langgraph_observation_gate.py tests/test_rf8_2_langgraph_kill_switch_rollback.py tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py tests/test_rf8_1_langgraph_canary_package_gate.py tests/test_rf8_langgraph_decision_gate.py tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py -q
```

Result:

```txt
88 passed
```

Full suite was not run in RF8.2, so this run does not claim full-suite clean status.

## Boundary

`langgraph_controlled_canary_observed_pass` means LangGraph has bounded controlled-canary evidence for a future rollout/default-readiness campaign. It does not mean LangGraph is promoted or default.

Recommended next campaign:

```txt
RF8.3 - LangGraph Gradual Rollout / Default-readiness
```

Graphiti remains outside this campaign and should stay in a later RF9 sidecar experiment.
