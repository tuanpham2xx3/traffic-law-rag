# RF6 Implementation Run - Explicit Default Promotion Action

Date: 2026-07-08

## Result

Decision: `default_promoted`

RF6 promotes `framework_scenario_candidate` as the default route for eligible
natural scenario traffic only. Exact citation and validity traffic remain
protected by `bm25_validity_location_locked_candidate`, and `bm25_safe_router`
remains the rollback route.

LangGraph and Graphiti were not enabled.

## Implementation

- Added `traffic_rag/runtime/framework_default_promotion.py`.
- Added `traffic_eval/gates/rf6_pre_promotion_gate.py`.
- Added `traffic_eval/gates/rf6_post_promotion_smoke_gate.py`.
- Added `traffic_eval/gates/rf6_default_promotion_gate.py`.
- Added `tests/test_rf6_default_promotion.py`.

RF6 uses a separate promotion action/config layer for eligible natural scenario
traffic and does not relax the existing global `ProductionConfig` guard.

## Evidence Artifacts

- RF5 freeze: `data/laws/eval/rf6/freeze/rf5_artifact_manifest.json`
- RF5 decision snapshot: `data/laws/eval/rf6/freeze/rf5_decision_snapshot.json`
- Owner approval: `data/laws/eval/rf6/owner_approval/rf6_default_promotion_owner_approval.json`
- Pre config: `data/laws/eval/rf6/promotion_config/pre_promotion_config_snapshot.json`
- Promotion diff: `data/laws/eval/rf6/promotion_config/promotion_config_diff.json`
- Post config: `data/laws/eval/rf6/promotion_config/post_promotion_config_snapshot.json`
- Promotion action: `data/laws/eval/rf6/promotion_action/promotion_action_report.json`
- Post smoke report: `data/laws/eval/rf6/post_promotion/post_promotion_smoke_report.json`
- Rollback proof: `data/laws/eval/rf6/rollback/rollback_rehearsal_report.json`
- Decision report: `data/laws/eval/rf6/decision/report.json`

## Gate Results

```powershell
py -3 -m traffic_eval.gates.rf6_pre_promotion_gate --ci
py -3 -m traffic_eval.gates.rf6_post_promotion_smoke_gate --ci
py -3 -m traffic_eval.gates.rf6_default_promotion_gate --ci --require-default-promoted
```

Results:

- Preflight: `rf6_preflight_pass`
- Post-promotion smoke: `rf6_post_promotion_smoke_pass`
- Decision: `default_promoted`

Decision metrics:

- `route_mismatch_count`: `0`
- `redaction_scan_violation_count`: `0`
- `safety_counter_total`: `0`
- `latency_p95_ms`: `84.0`
- `latency_p99_ms`: `84.0`
- `rollback_event_count`: `4`

## Regression

```powershell
py -3 -m pytest tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_bm25_validity_answer_hygiene_gate.py tests/test_bm25_location_locked_canary_observation_gate.py -q
```

Result: `81 passed`

Full-suite status should still be reported honestly. RF5 used a waiver for known
unrelated failures; this RF6 run does not claim a clean full suite.

## Final State

```text
eligible natural scenario default: framework_scenario_candidate
rollback route: bm25_safe_router
exact/validity route: bm25_validity_location_locked_candidate
LangGraph: not enabled
Graphiti: not enabled
```

## Next Step

Recommended next campaign:

```text
RF7 - Post-promotion Monitoring and Stability
```
