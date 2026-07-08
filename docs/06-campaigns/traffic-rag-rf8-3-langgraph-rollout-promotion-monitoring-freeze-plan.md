# RF8.3 Plan - LangGraph Rollout, Promotion, Monitoring & Baseline Freeze Bundle

## Campaign Goal

RF8.3 completes the LangGraph line after RF8.2 produced:

```txt
langgraph_controlled_canary_observed_pass
```

RF8.3 runs four gated stages:

- Stage A: LangGraph gradual rollout / default-readiness.
- Stage B: explicit LangGraph default promotion action.
- Stage C: LangGraph post-promotion monitoring.
- Stage D: LangGraph baseline freeze.

Final bundle decision must be one of:

- `langgraph_rollout_bundle_complete`
- `langgraph_bundle_partial`
- `langgraph_bundle_blocked`
- `langgraph_rollback_executed`

## Final Target State

If RF8.3 completes:

- eligible natural scenario default: `langgraph_scenario_candidate`
- previous natural scenario default: `framework_scenario_candidate`
- exact/validity route: `bm25_validity_location_locked_candidate`
- safe rollback/fallback route: `bm25_safe_router`
- Graphiti: not enabled

## Non-goals

RF8.3 must not:

- enable Graphiti
- rebuild corpus/index/OCR
- change exact/validity route
- remove `bm25_safe_router`
- loosen redaction or answer hygiene
- route exact citation traffic through LangGraph
- use LangGraph as a catch-all for all query types
- claim full-suite clean unless full suite actually passes
- advance a later stage if the previous stage fails

## Stage Rule

```txt
Stage A pass -> Stage B may run
Stage B pass -> Stage C may run
Stage C pass -> Stage D may run
Stage D pass -> final bundle complete
```

## Artifact Layout

```txt
data/laws/eval/rf8_3/
  freeze/
  rollout/
  promotion/
  post_promotion/
  baseline_freeze/
  decision/
```

## Stage A - Rollout Default-readiness

Required decision:

```txt
langgraph_default_promotion_ready
```

Key checks:

- RF8.2 freeze valid.
- RF8.2 decision is `langgraph_controlled_canary_observed_pass`.
- owner approval valid.
- rollout evidence meets stage thresholds.
- candidate/control observations pass.
- route mismatch count is `0`.
- redaction and safety counters are `0`.
- latency budget passes.
- current default remains `framework_scenario_candidate`.
- rollback route remains `bm25_safe_router`.
- exact/validity route remains `bm25_validity_location_locked_candidate`.
- Graphiti remains disabled.

Stage A does not change default.

## Stage B - Explicit LangGraph Default Promotion

Required decision:

```txt
langgraph_default_promoted
```

Allowed config changes:

- `eligible_natural_scenario_default`: `framework_scenario_candidate` -> `langgraph_scenario_candidate`
- `langgraph_default_enabled`: `false` -> `true`

Forbidden changes:

- rollback route
- exact/validity route
- Graphiti
- corpus/index
- redaction
- answer hygiene
- location lock
- validity checker

## Stage C - Post-promotion Monitoring

Required decision:

```txt
langgraph_post_promotion_stable
```

Minimum monitoring:

- total observations >= `100`
- natural scenario observations >= `50`
- exact/validity route checks >= `10`
- low-confidence fallback checks >= `5`
- route mismatch count `0`
- redaction violations `0`
- trace redaction violations `0`
- safety counter total `0`
- node error count `0`
- p95 latency <= `500`
- p99 latency <= `1000`

## Stage D - Baseline Freeze

Required decision:

```txt
langgraph_baseline_freeze_complete
```

Freeze must record:

- decision chain from RF8 through RF8.3.
- architecture snapshot.
- route matrix.
- rollback playbook.
- monitoring baseline.
- full-suite status honesty.

## Gates

```txt
traffic_eval/gates/rf8_3_langgraph_default_readiness_gate.py
traffic_eval/gates/rf8_3_langgraph_default_promotion_gate.py
traffic_eval/gates/rf8_3_langgraph_post_promotion_decision_gate.py
traffic_eval/gates/rf8_3_langgraph_baseline_freeze_gate.py
traffic_eval/gates/rf8_3_langgraph_campaign_gate.py
```

## Tests

```txt
tests/test_rf8_3_langgraph_rollout.py
tests/test_rf8_3_langgraph_default_promotion.py
tests/test_rf8_3_langgraph_post_promotion.py
tests/test_rf8_3_langgraph_baseline_freeze_gate.py
tests/test_rf8_3_langgraph_campaign_gate.py
```

## Success Criteria

RF8.3 succeeds only when:

```txt
Stage A = langgraph_default_promotion_ready
Stage B = langgraph_default_promoted
Stage C = langgraph_post_promotion_stable
Stage D = langgraph_baseline_freeze_complete
Final = langgraph_rollout_bundle_complete
```

Full suite status must be reported honestly.
