# RF12.1 Context-Limited Production E2E Run

Date: 2026-07-09

## Decision

Final decision: `rf12_1_production_candidate_limited_scope`

This is a context-limited production candidate only. It does not claim full Supabase-backed context persistence readiness.

## Artifacts

- Eval set: `data/laws/eval/rf12_1/eval_set/rf12_1_eval_cases.json`
- Eval-set report: `data/laws/eval/rf12_1/eval_set/rf12_1_eval_set_report.json`
- E2E rows: `data/laws/eval/rf12_1/runs/rf12_1_e2e_results.jsonl`
- Run summary: `data/laws/eval/rf12_1/runs/rf12_1_run_summary.json`
- Metrics: `data/laws/eval/rf12_1/metrics/rf12_1_metrics.json`
- Decision report: `data/laws/eval/rf12_1/decision/rf12_1_decision_report.json`

## Final Metrics

- case_count: 120
- route_accuracy: 1.0
- ok_rate: 1.0
- failure_count: 0
- context_fingerprint_present_rate: 1.0
- smalltalk_provider_call_count: 0
- smalltalk_rag_call_count: 0
- citation_faithfulness: 1.0
- expected_citation_hit: 1.0
- invented_citation_count: 0
- out_of_pack_citation_count: 0
- legal_unit_id_citation_count: 0
- legal_question_not_required_count: 0
- required_fact_coverage: 1.0
- rf11_audit_pass_rate: 1.0
- p95_latency_ms: 393.1830999790691

## Commands

```powershell
py -3 -m traffic_eval.gates.rf12_1_e2e_eval_set_gate --eval-set data/laws/eval/rf12_1/eval_set/rf12_1_eval_cases.json --out-dir data/laws/eval/rf12_1/eval_set --ci
py -3 -m traffic_rag.eval_ablation.production_e2e_benchmark --eval-set data/laws/eval/rf12_1/eval_set/rf12_1_eval_cases.json --out-dir data/laws/eval/rf12_1/runs --context-limited true --ci
py -3 -m traffic_eval.gates.rf12_1_production_e2e_benchmark_gate --run-dir data/laws/eval/rf12_1/runs --metrics-dir data/laws/eval/rf12_1/metrics --out-dir data/laws/eval/rf12_1/decision --ci
py -3 -m traffic_eval.gates.rf12_1_production_readiness_decision_gate --metrics data/laws/eval/rf12_1/metrics/rf12_1_metrics.json --out-dir data/laws/eval/rf12_1/decision --ci
```

## Notes

The harness intentionally makes benchmark case messages unique to avoid cache hits masking per-case provider/retriever expectations. The benchmark store bypasses local launch RPM quotas while retaining the SQLite request lifecycle, because RF12.1 is a context/routing/citation E2E gate rather than a throttle-capacity test.
