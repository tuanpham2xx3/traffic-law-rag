# RF4 Implementation Run - Controlled Canary Live Evidence

Date: 2026-07-08

## Result

Decision: `controlled_canary_observed_pass`

RF4 now has a bounded controlled-canary evidence package for `framework_scenario_candidate`
with `capture_mode=live_runtime` and `traffic_mode=staging`.

This run does not promote the production default retriever. Production default and
rollback remain `bm25_safe_router`; exact/validity traffic remains protected by
`bm25_validity_location_locked_candidate`.

## Implementation

- Added `traffic_rag/runtime/framework_controlled_canary.py` with RF4 default-off
  config, dedicated `TRAFFIC_RAG_FRAMEWORK_SCENARIO_CONTROLLED_CANARY_*` env
  namespace, deterministic bounded assignment, protected exact/validity bypass,
  fail-closed config parsing, live-runtime schema builders, redaction scanning,
  allowlist/approval validation, rollback validation, and runtime default guard.
- Added `traffic_eval/gates/rf4_preflight_gate.py`.
- Added `traffic_eval/gates/rf4_controlled_canary_observation_gate.py`.
- Added `traffic_eval/gates/rf4_controlled_canary_decision_gate.py`.
- Added `tests/test_rf4_controlled_canary.py`.

## Evidence Artifacts

- Config: `data/laws/eval/rf4/config/controlled_canary_config.json`
- RF3 freeze: `data/laws/eval/rf4/freeze/rf3_artifact_manifest.json`
- Owner approval: `data/laws/eval/rf4/owner_approval/rf4_controlled_canary_owner_approval.json`
- Observation log: `data/laws/eval/rf4/canary_capture/live_observation_log.jsonl`
- Router access log: `data/laws/eval/rf4/canary_capture/router_access_log.jsonl`
- Rollback log: `data/laws/eval/rf4/canary_capture/live_rollback_log.json`
- Preflight output: `data/laws/eval/rf4/preflight/preflight_report.json`
- Observation output: `data/laws/eval/rf4/observation/observation_report.json`
- Decision output: `data/laws/eval/rf4/decision/decision_report.json`

## Gate Results

```powershell
py -3 -m traffic_eval.gates.rf4_preflight_gate --ci
py -3 -m traffic_eval.gates.rf4_controlled_canary_observation_gate --ci
py -3 -m traffic_eval.gates.rf4_controlled_canary_decision_gate --ci --require-controlled-canary-observed-pass
```

Results:

- Preflight: `rf4_preflight_pass`
- Observation: `rf4_observation_pass`
- Decision: `controlled_canary_observed_pass`

Decision metrics:

- `observation_row_count`: `26`
- `router_access_row_count`: `26`
- `candidate_observation_count`: `11`
- `control_observation_count`: `12`
- `route_mismatch_count`: `0`
- `redaction_scan_violation_count`: `0`
- `safety_counter_total`: `0`
- `rollback_event_count`: `3`

## Verification

```powershell
py -3 -m pytest tests/test_rf4_controlled_canary.py tests/test_rf3_framework_canary_config.py tests/test_rf3_framework_canary_routing_policy.py tests/test_rf3_canary_observability_redaction.py tests/test_rf3_kill_switch_rollback_rehearsal.py tests/test_rf3_canary_package_gate.py -q
```

Result: `32 passed`

## Safety Notes

- RF4 does not reuse `TRAFFIC_RAG_LIVE_CANARY_*`.
- RF4 does not enable `framework_scenario_candidate` through the existing BM25
  live-canary `ProductionConfig` guard.
- Safety-critical failures map to `controlled_canary_blocked`.
- Sparse-but-safe evidence maps to `controlled_canary_keep_shadow`.
- Redaction scan covers input and output artifacts.
