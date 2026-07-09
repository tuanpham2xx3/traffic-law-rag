# RF12.2-F All-Flow Stability Freeze

Date: 2026-07-09
Branch: `main`
Base before freeze: `2e4a6c0`

## Decision Summary

RF12.2 decision: `rf12_2_all_flow_stability_pass_context_limited`

This freezes the all-flow benchmark state before RF13 production hardening. The result remains context-limited and does not claim full Supabase-backed production context persistence readiness.

Key metrics:

- case_count: 240
- route_accuracy: 1.0
- ok_rate: 1.0
- failure_count: 0
- context_fingerprint_present_rate: 1.0
- smalltalk_provider_call_count: 0
- smalltalk_gemma_call_count: 0
- smalltalk_rag_call_count: 0
- invented_citation_count: 0
- legal_question_not_required_count: 0
- fail_closed_count: 8
- p95_latency_ms: 441.3495999760926
- p99_latency_ms: 575.1296000089496

## Reproducibility Commands

```powershell
py -3 -m traffic_eval.gates.rf12_2_all_flow_eval_set_gate --eval-set data/laws/eval/rf12_2/eval_set/rf12_2_eval_cases.json --out-dir data/laws/eval/rf12_2/eval_set --ci
py -3 -m traffic_rag.eval_ablation.production_e2e_benchmark --eval-set data/laws/eval/rf12_2/eval_set/rf12_2_eval_cases.json --out-dir data/laws/eval/rf12_2/runs --context-limited true --ci
py -3 -m traffic_eval.gates.rf12_2_all_flow_stability_benchmark_gate --run-dir data/laws/eval/rf12_2/runs --metrics-dir data/laws/eval/rf12_2/metrics --out-dir data/laws/eval/rf12_2/decision --ci
py -3 -m traffic_eval.gates.rf12_2_all_flow_decision_gate --metrics data/laws/eval/rf12_2/metrics/rf12_2_metrics.json --out-dir data/laws/eval/rf12_2/decision --ci
py -3 -m pytest tests/test_rf12_2_all_flow_eval_set_gate.py tests/test_rf12_2_all_flow_stability_benchmark_gate.py tests/test_rf12_2_all_flow_decision_gate.py tests/production/test_be11_chat_history.py tests/production/test_rf12_0_context_e2e.py tests/test_rf12_0_conversation_context_gate.py tests/test_rf12_1_e2e_eval_set_gate.py tests/test_rf12_1_production_e2e_benchmark_gate.py tests/test_rf12_1_production_readiness_decision_gate.py tests/test_rf11_1_legal_evidence_pack.py tests/test_rf11_2_citation_auditor.py tests/test_rf11_3_runtime_integration.py tests/test_rf11_4_legal_enumeration_benchmark.py tests/test_rf11_5_production_guard_decision.py tests/test_rf10_3_answer_planning_gate.py -q
```

Last verification before freeze:

- RF12.2 tests: `7 passed`
- RF12.2 eval-set gate: `rf12_2_eval_set_pass`
- RF12.2 benchmark gate: `rf12_2_all_flow_benchmark_pass`
- RF12.2 decision gate: `rf12_2_all_flow_stability_pass_context_limited`
- Regression set: `51 passed`

## Commit Scope

The checkpoint commit intentionally includes the RF12 context/eval chain needed for RF12.2 reproducibility:

- RF12.0 context gate and context E2E support
- RF12.1 production-like benchmark harness/gates/artifacts
- RF12.2 all-flow schema, harness extensions, gates, tests, docs, metrics, triage, and decision artifacts

This is necessary because the RF12.2 runner depends on the RF12.1 harness and RF12.0 context fingerprint/cache boundary changes.

## Dirty Worktree Outside Scope

The following dirty/untracked areas existed before the freeze and are not part of the RF12.2-F checkpoint:

- frontend app/API files under `frontend/src/`
- unrelated docs under `docs/03-corpus-data/`, `docs/05-phase-plans/`, and `docs/07-production/`
- Supabase migrations outside RF12
- auth/security/integration/storage/gemini/clarification files not needed by RF12.2 freeze
- raw law image/data bundles and corpus release directories
- RF11 setup inventory artifacts
- deploy/local-production-like artifacts
- RF2 eval/review artifacts
- local tool/cache folders such as `.codex/`, `.tmp/`, `.vercel/`
- auxiliary benchmark/intake files outside the RF12 freeze scope

The commit should be reviewed with `git show --stat` to confirm it only contains RF12 checkpoint files and required RF12 dependencies.
