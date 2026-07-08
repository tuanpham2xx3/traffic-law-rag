# RF8.4 Plan - Production Adapter / Dispatcher Wiring for `langgraph_scenario_candidate`

## 0. Campaign Goal

RF8.4 wires `langgraph_scenario_candidate` into the production adapter/dispatcher path after RF8.3 promoted and froze the LangGraph rollout bundle.

The goal is not merely to register a retriever variant. RF8.4 must prove that production runtime dispatch can route eligible natural scenario traffic to `langgraph_scenario_candidate` while preserving protected exact/validity routing and safe rollback behavior.

Final allowed decisions:

- `production_adapter_wired`
- `production_adapter_keep_harness_only`
- `production_adapter_blocked`
- `rollback_executed`

## 1. Scope

In scope:

- Add production dispatcher adapter for `langgraph_scenario_candidate`.
- Allow production config to select `langgraph_scenario_candidate` as the only approved new default retriever.
- Keep exact citation and validity traffic on `bm25_validity_location_locked_candidate`.
- Keep low-confidence, ambiguous, and emergency rollback traffic on `bm25_safe_router`.
- Keep primary adapter-failure rollback to `framework_scenario_candidate`.
- Keep Graphiti disabled.
- Materialize RF8.4 artifacts under `data/laws/eval/rf8_4/`.
- Add gates and tests that block harness-only success claims.

Out of scope:

- Enabling Graphiti.
- Reusing the legacy live canary exact/validity artifacts as RF8.4 natural-scenario evidence.
- Changing corpus/index generation.
- Relaxing answer hygiene, redaction, location lock, validity checks, or rollback policy.
- Claiming full-suite clean without actually running the full suite.

## 2. Implementation Targets

Runtime:

- `traffic_rag/runtime/langgraph_dispatcher_adapter.py`
- `traffic_rag/runtime/langgraph_production_adapter.py`
- `traffic_rag/runtime/retriever.py`
- `traffic_rag/runtime/__init__.py`
- `traffic_rag/config.py`

Gates:

- `traffic_eval/gates/rf8_4_adapter_preflight_gate.py`
- `traffic_eval/gates/rf8_4_runtime_smoke_gate.py`
- `traffic_eval/gates/rf8_4_adapter_rollback_gate.py`
- `traffic_eval/gates/rf8_4_adapter_regression_gate.py`
- `traffic_eval/gates/rf8_4_production_adapter_gate.py`

Tests:

- `tests/test_rf8_4_langgraph_dispatcher_adapter.py`
- `tests/test_rf8_4_adapter_preflight_gate.py`
- `tests/test_rf8_4_runtime_smoke_gate.py`
- `tests/test_rf8_4_adapter_rollback_gate.py`
- `tests/test_rf8_4_adapter_regression_gate.py`
- `tests/test_rf8_4_production_adapter_gate.py`

Artifacts:

```text
data/laws/eval/rf8_4/
  freeze/
  adapter_config/
  dispatcher/
  preflight/
  smoke/
  rollback/
  regression/
  decision/
```

## 3. Acceptance Gates

Preflight must prove:

- RF8.3 freeze artifacts exist.
- Adapter entrypoint is recorded.
- The only allowed config changes are LangGraph dispatcher wiring, default retriever, eligible scenario default, and adapter registry.
- Exact/validity route remains `bm25_validity_location_locked_candidate`.
- Rollback remains `bm25_safe_router`.
- Graphiti remains disabled.
- Legacy live canary is not reused as RF8.4 evidence.

Runtime smoke must prove:

- Natural scenario traffic serves `langgraph_scenario_candidate`.
- Exact citation and validity traffic bypass LangGraph.
- Ambiguous/low-confidence traffic uses `bm25_safe_router`.
- Primary adapter failure rolls back to `framework_scenario_candidate`.
- Emergency rollback uses `bm25_safe_router`.
- Node trace exists for LangGraph-served traffic.
- Graphiti is false in route and trace evidence.

Rollback gate must prove:

- Primary rollback and emergency rollback are separate.
- `bm25_safe_router` is not replaced by `framework_scenario_candidate` in emergency mode.
- Exact/validity route remains preserved after rollback rehearsal.

Regression gate must prove:

- RF8.4 targeted regression passes.
- RF8.3/RF8.2/RF7/RF6/RF5/RF4/RF3/RF2 route contracts remain intact.
- Full-suite clean is only claimed if a full suite actually ran.

## 4. Run Commands

```powershell
py -3 -m pytest tests/test_rf8_4_langgraph_dispatcher_adapter.py tests/test_rf8_4_adapter_preflight_gate.py tests/test_rf8_4_runtime_smoke_gate.py tests/test_rf8_4_adapter_rollback_gate.py tests/test_rf8_4_adapter_regression_gate.py tests/test_rf8_4_production_adapter_gate.py tests/production/test_production_config.py -q
```

```powershell
py -3 -m traffic_eval.gates.rf8_4_production_adapter_gate --materialize-adapter --ci --require-wired
```

```powershell
py -3 -m pytest tests/test_rf8_4_langgraph_dispatcher_adapter.py tests/test_rf8_4_adapter_preflight_gate.py tests/test_rf8_4_runtime_smoke_gate.py tests/test_rf8_4_adapter_rollback_gate.py tests/test_rf8_4_adapter_regression_gate.py tests/test_rf8_4_production_adapter_gate.py tests/test_rf8_3_langgraph_rollout.py tests/test_rf8_3_langgraph_default_promotion.py tests/test_rf8_3_langgraph_post_promotion.py tests/test_rf8_3_langgraph_baseline_freeze_gate.py tests/test_rf8_3_langgraph_campaign_gate.py tests/test_rf8_2_langgraph_controlled_canary_decision_gate.py tests/test_rf8_1_langgraph_canary_package_gate.py tests/test_rf8_langgraph_decision_gate.py tests/test_rf7_1_baseline_freeze_gate.py tests/test_rf7_post_promotion_decision_gate.py tests/test_rf6_default_promotion.py tests/test_rf5_rollout.py tests/test_rf4_controlled_canary.py tests/test_rf3_canary_package_gate.py tests/test_rf2_decision_gate.py tests/test_framework_scenario_candidate.py tests/test_retriever_runtime.py -q
```

## 5. Completion Criteria

RF8.4 is complete only when:

- Final gate returns `production_adapter_wired`.
- Runtime smoke proves natural scenario traffic reaches `langgraph_scenario_candidate`.
- Exact/validity bypass remains unchanged.
- Fallback and emergency rollback remain `bm25_safe_router`.
- Primary adapter failure rollback remains `framework_scenario_candidate`.
- Graphiti remains disabled.
- Reports are written under `data/laws/eval/rf8_4/decision/`.
- Implementation run report is written under `docs/06-campaigns/`.
