# RF7 Implementation Run - Post-promotion Monitoring and Stability

Date: 2026-07-08

## Result

Decision: `post_promotion_stable`

RF7 confirms post-promotion stability for `framework_scenario_candidate` as the
default route for eligible natural scenario traffic. Exact citation and validity
traffic remain protected by `bm25_validity_location_locked_candidate`, and
`bm25_safe_router` remains the rollback route.

LangGraph and Graphiti were not enabled.

## RF6 Baseline

RF6 baseline was frozen from:

- `data/laws/eval/rf6/decision/report.json`
- `data/laws/eval/rf6/decision/summary.md`
- `data/laws/eval/rf6/decision/decision.md`
- `data/laws/eval/rf6/post_promotion/post_promotion_smoke_report.json`
- `data/laws/eval/rf6/rollback/rollback_rehearsal_report.json`
- `docs/06-campaigns/traffic-rag-rf6-implementation-run-2026-07-08.md`

Frozen RF6 state:

```text
RF6 decision: default_promoted
eligible natural scenario default: framework_scenario_candidate
rollback route: bm25_safe_router
exact/validity route: bm25_validity_location_locked_candidate
LangGraph: not enabled
Graphiti: not enabled
```

## Implementation

- Added `traffic_rag/runtime/framework_post_promotion_monitoring.py`.
- Added `traffic_eval/gates/rf7_monitoring_policy_gate.py`.
- Added `traffic_eval/gates/rf7_config_drift_gate.py`.
- Added `traffic_eval/gates/rf7_post_promotion_monitoring_gate.py`.
- Added `traffic_eval/gates/rf7_route_protection_gate.py`.
- Added `traffic_eval/gates/rf7_issue_safety_gate.py`.
- Added `traffic_eval/gates/rf7_latency_stability_gate.py`.
- Added `traffic_eval/gates/rf7_rollback_probe_gate.py`.
- Added `traffic_eval/gates/rf7_post_promotion_decision_gate.py`.
- Added RF7 tests under `tests/test_rf7_*.py`.

RF7 keeps the RF6 promotion as a monitored post-promotion state only. It does
not tune from live failures, change corpus/index paths, relax redaction, or widen
the framework route.

## Evidence Artifacts

- RF6 freeze manifest: `data/laws/eval/rf7/freeze/rf6_artifact_manifest.json`
- RF6 decision snapshot: `data/laws/eval/rf7/freeze/rf6_decision_snapshot.json`
- Monitoring policy: `data/laws/eval/rf7/monitoring_config/monitoring_policy.json`
- Config fingerprint: `data/laws/eval/rf7/monitoring_config/config_fingerprint.json`
- Observation log: `data/laws/eval/rf7/live_monitoring/post_promotion_observation_log.jsonl`
- Router access log: `data/laws/eval/rf7/live_monitoring/post_promotion_router_access_log.jsonl`
- Monitoring report: `data/laws/eval/rf7/live_monitoring/monitoring_report.json`
- Route protection report: `data/laws/eval/rf7/route_protection/route_protection_report.json`
- Issue safety report: `data/laws/eval/rf7/live_monitoring/issue_safety_report.json`
- Stability report: `data/laws/eval/rf7/live_monitoring/stability_report.json`
- Rollback probe report: `data/laws/eval/rf7/rollback_probe/rollback_probe_report.json`
- Decision report: `data/laws/eval/rf7/decision/report.json`

## Gate Results

```powershell
py -3 -m traffic_eval.gates.rf7_monitoring_policy_gate --ci
py -3 -m traffic_eval.gates.rf7_config_drift_gate --ci
py -3 -m traffic_eval.gates.rf7_post_promotion_monitoring_gate --ci
py -3 -m traffic_eval.gates.rf7_route_protection_gate --ci
py -3 -m traffic_eval.gates.rf7_issue_safety_gate --ci
py -3 -m traffic_eval.gates.rf7_latency_stability_gate --ci
py -3 -m traffic_eval.gates.rf7_rollback_probe_gate --ci
py -3 -m traffic_eval.gates.rf7_post_promotion_decision_gate --ci --require-stable
```

Results:

- Monitoring policy: `rf7_monitoring_policy_pass`
- Config drift: `rf7_config_drift_pass`
- Live monitoring: `rf7_post_promotion_monitoring_pass`
- Route protection: `rf7_route_protection_pass`
- Issue safety: `rf7_issue_safety_pass`
- Latency/stability: `rf7_latency_stability_pass`
- Rollback probe: `rf7_rollback_probe_pass`
- Decision: `post_promotion_stable`

Decision metrics:

- `observation_row_count`: `100`
- `router_access_row_count`: `100`
- `schema_violation_count`: `0`
- `duplicate_request_id_count`: `0`
- `route_mismatch_count`: `0`
- `redaction_scan_violation_count`: `0`
- `safety_counter_total`: `0`
- `latency_p95_ms`: `84.0`
- `latency_p99_ms`: `84.0`
- `rollback_event_count`: `5`
- `forbidden_config_drift_count`: `0`

Monitoring diversity:

- scenario observations: `60`
- exact citation checks: `5`
- validity checks: `5`
- exact/validity checks: `10`
- ambiguous fail-closed checks: `15`
- low-confidence fallback checks: `15`

## Regression

```powershell
py -3 -m pytest tests/test_rf7_monitoring_policy.py tests/test_rf7_config_drift_gate.py tests/test_rf7_post_promotion_monitoring_gate.py tests/test_rf7_route_protection_gate.py tests/test_rf7_issue_safety_gate.py tests/test_rf7_latency_stability_gate.py tests/test_rf7_rollback_probe_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py tests/test_bm25_validity_answer_hygiene_gate.py tests/test_bm25_location_locked_canary_observation_gate.py -q
```

Result: `90 passed`

Full-suite status is not claimed. This RF7 run reports the targeted RF7 and
RF2-RF6 regression subset only.

## Final State

```text
eligible natural scenario default: framework_scenario_candidate
rollback route: bm25_safe_router
exact/validity route: bm25_validity_location_locked_candidate
LangGraph: not enabled
Graphiti: not enabled
```

RF7 closes the post-promotion monitoring campaign as stable.

