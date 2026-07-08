# Framework Scenario Candidate Gate

Decision: `framework_scenario_candidate_pass`

## Metrics

### bm25_safe_router

- `cases`: `4`
- `scored_cases`: `1`
- `recall_at_10`: `1.0`
- `all_relevant_at_10`: `1.0`
- `mrr_at_10`: `0.5`
- `supporting_doc_recall_at_k`: `1.0`
- `empty_result_rate`: `0.0`
- `scenario_decision_accuracy`: `0.0`
- `scenario_issue_evidence_row_count`: `0`
- `scenario_issue_support_row_count`: `0`
- `scenario_issue_supported_row_count`: `0`
- `wrong_top1_exact_citation_count`: `0`
- `latency_ms`: `{'p50': 12.835900008212775, 'p95': 36.183100019115955, 'p99': 36.183100019115955, 'avg': 15.729925013147295}`

### bm25_validity_location_locked_candidate

- `cases`: `4`
- `scored_cases`: `1`
- `recall_at_10`: `0.0`
- `all_relevant_at_10`: `0.0`
- `mrr_at_10`: `0.0`
- `supporting_doc_recall_at_k`: `1.0`
- `empty_result_rate`: `0.0`
- `scenario_decision_accuracy`: `0.0`
- `scenario_issue_evidence_row_count`: `0`
- `scenario_issue_support_row_count`: `0`
- `scenario_issue_supported_row_count`: `0`
- `wrong_top1_exact_citation_count`: `0`
- `latency_ms`: `{'p50': 14.789099979680032, 'p95': 69.16169996839017, 'p99': 69.16169996839017, 'avg': 25.120199978118762}`

### framework_scenario_candidate

- `cases`: `4`
- `scored_cases`: `1`
- `recall_at_10`: `1.0`
- `all_relevant_at_10`: `1.0`
- `mrr_at_10`: `0.2`
- `supporting_doc_recall_at_k`: `1.0`
- `empty_result_rate`: `0.0`
- `scenario_decision_accuracy`: `1.0`
- `scenario_issue_evidence_row_count`: `1`
- `scenario_issue_support_row_count`: `1`
- `scenario_issue_supported_row_count`: `1`
- `wrong_top1_exact_citation_count`: `0`
- `latency_ms`: `{'p50': 12.891000020317733, 'p95': 75.94010001048446, 'p99': 75.94010001048446, 'avg': 25.902025008690543}`

## Checks

- `production_default_unchanged`: `True`
- `rollback_unchanged`: `True`
- `candidate_variant_present`: `True`
- `candidate_recall_gate`: `True`
- `candidate_decision_accuracy_full`: `True`
- `candidate_empty_result_zero`: `True`
- `wrong_top1_exact_citation_zero`: `True`
- `pass_to_fail_vs_safe_zero`: `True`
- `pass_to_fail_vs_location_locked_zero`: `True`
- `latency_p95_gate`: `True`
- `raw_query_not_in_artifacts`: `True`
