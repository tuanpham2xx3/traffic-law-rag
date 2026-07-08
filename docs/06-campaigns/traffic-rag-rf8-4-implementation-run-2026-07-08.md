# RF8.4 Implementation Run - Production Adapter / Dispatcher Wiring

Date: 2026-07-08

Final decision: `production_adapter_wired`

## Summary

RF8.4 wired `langgraph_scenario_candidate` into production dispatcher behavior for eligible natural scenario traffic.

The campaign explicitly addressed the review risk that a registered variant alone would be a harness-only adapter. The final evidence now includes production adapter config diff, dispatcher contract, runtime smoke logs, rollback rehearsal, regression report, and final decision artifacts.

## Implemented

- Added `RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE` to runtime retriever registry.
- Added LangGraph retriever adapter metadata over the existing framework scenario retrieval path.
- Added `dispatch_langgraph_default()` production dispatcher adapter.
- Wired `ProductionRuntime.answer()` to call the LangGraph dispatcher when production default is `langgraph_scenario_candidate`.
- Allowed `TRAFFIC_RAG_DEFAULT_RETRIEVER=langgraph_scenario_candidate` as the only new approved production default.
- Preserved `bm25_validity_location_locked_candidate` for exact/validity traffic.
- Preserved `bm25_safe_router` for fallback and emergency rollback.
- Preserved `framework_scenario_candidate` as primary adapter-failure rollback.
- Kept Graphiti disabled in config, dispatch, smoke rows, and node traces.

## Artifacts

- `data/laws/eval/rf8_4/freeze/rf8_3_artifact_manifest.json`
- `data/laws/eval/rf8_4/adapter_config/pre_adapter_config_snapshot.json`
- `data/laws/eval/rf8_4/adapter_config/post_adapter_config_snapshot.json`
- `data/laws/eval/rf8_4/adapter_config/adapter_config_diff.json`
- `data/laws/eval/rf8_4/dispatcher/dispatcher_contract.json`
- `data/laws/eval/rf8_4/dispatcher/route_matrix.json`
- `data/laws/eval/rf8_4/smoke/runtime_observation_log.jsonl`
- `data/laws/eval/rf8_4/smoke/router_access_log.jsonl`
- `data/laws/eval/rf8_4/smoke/node_trace_log.jsonl`
- `data/laws/eval/rf8_4/rollback/rollback_rehearsal_report.json`
- `data/laws/eval/rf8_4/regression/regression_report.json`
- `data/laws/eval/rf8_4/decision/report.json`

## Gate Results

```powershell
py -3 -m pytest tests/test_rf8_4_langgraph_dispatcher_adapter.py tests/test_rf8_4_adapter_preflight_gate.py tests/test_rf8_4_runtime_smoke_gate.py tests/test_rf8_4_adapter_rollback_gate.py tests/test_rf8_4_adapter_regression_gate.py tests/test_rf8_4_production_adapter_gate.py tests/production/test_production_config.py -q
```

Result: `35 passed`

```powershell
py -3 -m traffic_eval.gates.rf8_4_production_adapter_gate --materialize-adapter --ci --require-wired
```

Result:

```json
{"decision": "production_adapter_wired", "report": "data\\laws\\eval\\rf8_4\\decision\\report.json"}
```

Regression subset:

```powershell
py -3 -m pytest tests/test_rf8_4_langgraph_dispatcher_adapter.py tests/test_rf8_4_adapter_preflight_gate.py tests/test_rf8_4_runtime_smoke_gate.py tests/test_rf8_4_adapter_rollback_gate.py tests/test_rf8_4_adapter_regression_gate.py tests/test_rf8_4_production_adapter_gate.py tests/test_rf8_3_langgraph_rollout.py tests/test_rf8_3_langgraph_default_promotion.py tests/test_rf8_3_langgraph_post_promotion.py tests/test_rf8_3_langgraph_baseline_freeze_gate.py tests/test_rf8_3_langgraph_campaign_gate.py tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py tests/test_rf8_1_langgraph_canary_package_gate.py tests/test_rf8_langgraph_decision_gate.py tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py -q
```

Result: `93 passed`

## Notes

- RF8.4 does not use the existing live canary exact/validity candidate as evidence for natural scenario LangGraph dispatch.
- Full-suite clean is not claimed in RF8.4. The recorded regression evidence is the targeted RF chain subset above.
- `langgraph_scenario_candidate` currently adapts the framework scenario retrieval path with production dispatcher metadata and LangGraph route evidence. Graphiti remains disabled.
