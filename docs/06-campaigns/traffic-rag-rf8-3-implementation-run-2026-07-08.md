# RF8.3 Implementation Run - LangGraph Rollout, Promotion, Monitoring & Baseline Freeze Bundle

Run date: 2026-07-08

## Scope

RF8.3 completes the LangGraph rollout bundle after RF8.2 reached `langgraph_controlled_canary_observed_pass`.

Final RF8.3 decision:

```txt
langgraph_rollout_bundle_complete
```

Final frozen route state:

```txt
eligible natural scenario default: langgraph_scenario_candidate
previous natural scenario default: framework_scenario_candidate
exact/validity route: bm25_validity_location_locked_candidate
safe rollback/fallback route: bm25_safe_router
Graphiti: not enabled
```

RF8.3 does not claim Graphiti enablement, exact/validity migration to LangGraph, removal of `bm25_safe_router`, or full-suite clean status.

## Implementation

Added RF8.3 runtime bundle helper:

- `traffic_rag/runtime/langgraph_rollout_bundle.py`

Added RF8.3 gates:

- `traffic_eval/gates/rf8_3_langgraph_default_readiness_gate.py`
- `traffic_eval/gates/rf8_3_langgraph_default_promotion_gate.py`
- `traffic_eval/gates/rf8_3_langgraph_post_promotion_decision_gate.py`
- `traffic_eval/gates/rf8_3_langgraph_baseline_freeze_gate.py`
- `traffic_eval/gates/rf8_3_langgraph_campaign_gate.py`

Added RF8.3 tests:

- `tests/test_rf8_3_langgraph_rollout.py`
- `tests/test_rf8_3_langgraph_default_promotion.py`
- `tests/test_rf8_3_langgraph_post_promotion.py`
- `tests/test_rf8_3_langgraph_baseline_freeze_gate.py`
- `tests/test_rf8_3_langgraph_campaign_gate.py`

## Stage Results

| Stage | Decision |
| --- | --- |
| Stage A rollout/default-readiness | `langgraph_default_promotion_ready` |
| Stage B explicit promotion | `langgraph_default_promoted` |
| Stage C post-promotion monitoring | `langgraph_post_promotion_stable` |
| Stage D baseline freeze | `langgraph_baseline_freeze_complete` |
| Final campaign | `langgraph_rollout_bundle_complete` |

## Metrics

| Metric | Value |
| --- | --- |
| `route_mismatch_count` | `0` |
| `redaction_violation_count` | `0` |
| `trace_redaction_violation_count` | `0` |
| `safety_counter_total` | `0` |
| `node_error_count` | `0` |
| `latency_p95_ms` | `84.0` |
| `latency_p99_ms` | `84.0` |

Stage A rollout evidence includes:

```txt
candidate observations: 50
control observations: 50
```

Stage C monitoring evidence includes:

```txt
observation rows: 100
natural scenario rows: 80
exact/validity checks: 10
low-confidence fallback checks: 10
```

## Artifacts

RF8.3 wrote artifacts under:

- `data/laws/eval/rf8_3/freeze/`
- `data/laws/eval/rf8_3/rollout/`
- `data/laws/eval/rf8_3/promotion/`
- `data/laws/eval/rf8_3/post_promotion/`
- `data/laws/eval/rf8_3/baseline_freeze/`
- `data/laws/eval/rf8_3/decision/`

Key decision reports:

- `data/laws/eval/rf8_3/rollout/decision/report.json`
- `data/laws/eval/rf8_3/promotion/decision/report.json`
- `data/laws/eval/rf8_3/post_promotion/decision/report.json`
- `data/laws/eval/rf8_3/baseline_freeze/decision/report.json`
- `data/laws/eval/rf8_3/decision/report.json`

## Guardrails Verified

- Stage A did not change the default before readiness.
- Stage B changed only eligible natural scenario default from `framework_scenario_candidate` to `langgraph_scenario_candidate`.
- `framework_scenario_candidate` is preserved as previous stable default and primary rollback target.
- Emergency safe fallback remains `bm25_safe_router`.
- Exact/validity route remains `bm25_validity_location_locked_candidate`.
- Ambiguous and low-confidence routes remain safe fallback paths.
- Graphiti remains disabled.
- Redaction and answer hygiene remain enabled.
- Full-suite clean is not claimed.

## Verification

Targeted RF8.3 tests:

```txt
py -3 -m pytest tests/test_rf8_3_langgraph_rollout.py tests/test_rf8_3_langgraph_default_promotion.py tests/test_rf8_3_langgraph_post_promotion.py tests/test_rf8_3_langgraph_baseline_freeze_gate.py tests/test_rf8_3_langgraph_campaign_gate.py -q
```

Result:

```txt
10 passed
```

RF8.3 campaign gate:

```txt
py -3 -m traffic_eval.gates.rf8_3_langgraph_campaign_gate --materialize-bundle --ci --require-complete
```

Result:

```txt
{"decision": "langgraph_rollout_bundle_complete", "report": "data\\laws\\eval\\rf8_3\\decision\\report.json"}
```

Stage gates:

```txt
langgraph_default_promotion_ready
langgraph_default_promoted
langgraph_post_promotion_stable
langgraph_baseline_freeze_complete
```

Regression subset:

```txt
py -3 -m pytest tests/test_rf8_3_langgraph_rollout.py tests/test_rf8_3_langgraph_default_promotion.py tests/test_rf8_3_langgraph_post_promotion.py tests/test_rf8_3_langgraph_baseline_freeze_gate.py tests/test_rf8_3_langgraph_campaign_gate.py tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py tests/test_rf8_1_langgraph_canary_package_gate.py tests/test_rf8_langgraph_decision_gate.py tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py -q
```

Result:

```txt
85 passed
```

Full suite was not run in RF8.3, so this run does not claim full-suite clean status.

## Boundary Note

RF8.3 records the promotion bundle and frozen route state for the LangGraph evaluation line. The current production retriever variant registry may still require a dedicated dispatcher/adapter before using `langgraph_scenario_candidate` as an environment-level runtime retriever variant outside the RF8.3 harness. That adapter work should not weaken the RF8.3 frozen invariants.

Recommended next campaign:

```txt
RF9 - Graphiti Sidecar Experiment
```
