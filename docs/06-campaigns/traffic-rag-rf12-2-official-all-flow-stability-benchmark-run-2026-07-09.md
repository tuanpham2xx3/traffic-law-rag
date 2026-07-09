# RF12.2 Official All-Flow Stability Benchmark Run

Date: 2026-07-09

## Decision

Final decision: `rf12_2_all_flow_stability_pass_context_limited`

This means the current all-flow logic is stable under `context_limited=true`. It does not claim full Supabase-backed production context persistence readiness.

## Artifacts

- Setup inventory: `data/laws/eval/rf12_2/setup/rf12_2_setup_inventory.json`
- Missing requirements: `data/laws/eval/rf12_2/setup/missing_requirements.json`
- Eval set: `data/laws/eval/rf12_2/eval_set/rf12_2_eval_cases.json`
- Eval-set report: `data/laws/eval/rf12_2/eval_set/rf12_2_eval_set_report.json`
- E2E rows: `data/laws/eval/rf12_2/runs/rf12_2_all_flow_results.jsonl`
- Run manifest: `data/laws/eval/rf12_2/runs/rf12_2_run_manifest.json`
- Metrics: `data/laws/eval/rf12_2/metrics/rf12_2_metrics.json`
- Decision: `data/laws/eval/rf12_2/decision/rf12_2_decision_report.json`

## Final Metrics

- case_count: 240
- route_accuracy: 1.0
- ok_rate: 1.0
- failure_count: 0
- context_fingerprint_present_rate: 1.0
- smalltalk_provider_call_count: 0
- smalltalk_gemma_call_count: 0
- smalltalk_rag_call_count: 0
- citation_faithfulness: 1.0
- expected_citation_hit: 1.0
- invented_citation_count: 0
- out_of_pack_citation_count: 0
- legal_unit_id_citation_count: 0
- legal_question_not_required_count: 0
- previous_answer_as_source_count: 0
- fail_closed_count: 8
- rf11_audit_pass_rate: 1.0
- p95_latency_ms: 441.3495999760926
- p99_latency_ms: 575.1296000089496

## Commands

```powershell
py -3 -m traffic_eval.gates.rf12_2_all_flow_eval_set_gate --eval-set data/laws/eval/rf12_2/eval_set/rf12_2_eval_cases.json --out-dir data/laws/eval/rf12_2/eval_set --ci
py -3 -m traffic_rag.eval_ablation.production_e2e_benchmark --eval-set data/laws/eval/rf12_2/eval_set/rf12_2_eval_cases.json --out-dir data/laws/eval/rf12_2/runs --context-limited true --ci
py -3 -m traffic_eval.gates.rf12_2_all_flow_stability_benchmark_gate --run-dir data/laws/eval/rf12_2/runs --metrics-dir data/laws/eval/rf12_2/metrics --out-dir data/laws/eval/rf12_2/decision --ci
py -3 -m traffic_eval.gates.rf12_2_all_flow_decision_gate --metrics data/laws/eval/rf12_2/metrics/rf12_2_metrics.json --out-dir data/laws/eval/rf12_2/decision --ci
```

## Notes

The harness bypasses local launch RPM quotas while preserving the SQLite request lifecycle, because RF12.2 evaluates all-flow routing/context/citation stability rather than throttle capacity. The benchmark intake agent is classifier-only and does not generate final legal claims or citations.
