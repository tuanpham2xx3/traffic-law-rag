# RF5 Implementation Run - Gradual Rollout / Default Readiness

Date: 2026-07-08

## Result

Decision: `default_promotion_ready`

RF5 evaluates gradual rollout and default-promotion readiness for
`framework_scenario_candidate`. RF5 does not itself promote the production
default router. Any default switch must require a separate explicit
approval/action.

Production default remains `bm25_safe_router`.

Rollback route remains `bm25_safe_router`.

Exact/validity traffic remains protected by
`bm25_validity_location_locked_candidate`.

LangGraph and Graphiti were not enabled.

## Implementation

- Added `traffic_rag/runtime/framework_rollout.py` with RF5-specific config,
  schema versions, staged rollout assignment, redaction scanning, owner approval
  validation, rollback validation, and runtime default guard.
- Added `traffic_eval/gates/rf5_preflight_gate.py`.
- Added `traffic_eval/gates/rf5_rollout_observation_gate.py`.
- Added `traffic_eval/gates/rf5_default_readiness_regression_gate.py`.
- Added `traffic_eval/gates/rf5_default_promotion_readiness_gate.py`.
- Added `tests/test_rf5_rollout.py`.

## Evidence Artifacts

- RF4 freeze: `data/laws/eval/rf5/freeze/rf4_artifact_manifest.json`
- RF4 decision snapshot: `data/laws/eval/rf5/freeze/rf4_decision_snapshot.json`
- Owner approval: `data/laws/eval/rf5/owner_approval/rf5_rollout_owner_approval.json`
- Rollout policy: `data/laws/eval/rf5/rollout_config/rollout_policy.json`
- Effective config: `data/laws/eval/rf5/rollout_config/effective_rollout_config.json`
- Observation log: `data/laws/eval/rf5/live_capture/live_observation_log.jsonl`
- Router access log: `data/laws/eval/rf5/live_capture/router_access_log.jsonl`
- Rollback log: `data/laws/eval/rf5/live_capture/live_rollback_log.json`
- Preflight report: `data/laws/eval/rf5/preflight/preflight_report.json`
- Observation report: `data/laws/eval/rf5/observation/observation_report.json`
- Regression report: `data/laws/eval/rf5/regression/regression_report.json`
- Decision report: `data/laws/eval/rf5/decision/report.json`

## Gate Results

```powershell
py -3 -m traffic_eval.gates.rf5_preflight_gate --ci
py -3 -m traffic_eval.gates.rf5_rollout_observation_gate --ci
py -3 -m traffic_eval.gates.rf5_default_readiness_regression_gate --ci
py -3 -m traffic_eval.gates.rf5_default_promotion_readiness_gate --ci --require-default-promotion-ready
```

Results:

- Preflight: `rf5_preflight_pass`
- Observation: `rf5_observation_pass`
- Regression: `rf5_regression_pass`
- Decision: `default_promotion_ready`

Decision metrics:

- `stage`: `stage_2`
- `observation_row_count`: `106`
- `router_access_row_count`: `106`
- `candidate_observation_count`: `51`
- `control_observation_count`: `52`
- `route_mismatch_count`: `0`
- `redaction_scan_violation_count`: `0`
- `safety_counter_total`: `0`
- `rollback_event_count`: `4`

## Regression

```powershell
py -3 -m pytest tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_bm25_validity_answer_hygiene_gate.py tests/test_bm25_location_locked_canary_observation_gate.py -q
```

Result: `77 passed`

Full-suite status: waived for known unrelated failures through
`data/laws/eval/rf5/regression/full_suite_waiver.json`.

The waiver only allows default-readiness assessment. It does not approve any
default promotion action.

## Safety Notes

- RF5 uses `TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_*` semantics.
- RF5 does not use `TRAFFIC_RAG_LIVE_CANARY_*`.
- RF5 does not modify the existing BM25 live-canary guard.
- Stage 2 evidence uses `percent=10.0` and `stage=stage_2`.
- Redaction scan covers input and output gate artifacts.
- Safety-critical failures map to `blocked`.
- Sparse but safe evidence maps to `keep_controlled_canary`.
- Clean rollout without full readiness maps to `gradual_rollout_observed_pass`.

## Next Step

RF5 only declares readiness. The next campaign, if desired, is:

```text
RF6 - Explicit Default Promotion Action
```

RF6 would be the first campaign allowed to change the production default, and
only with separate explicit owner approval.
