# RF2 Scenario Answer Gold Gate

Decision: `rf2_answer_gold_pass`

- Control retriever: `bm25_safe_router`
- Candidate retriever: `framework_scenario_candidate`
- Answer generator: `deterministic_context_baseline`

## Checks

- `gold_paths_exist`: `True`
- `chunks_exists`: `True`
- `gold_case_count_min`: `True`
- `all_cases_frozen`: `True`
- `response_cardinality_passed`: `True`
- `missing_responses_zero`: `True`
- `candidate_retriever_used`: `True`
- `overall_fact_margin_passed`: `True`
- `overall_citation_margin_passed`: `True`
- `taxonomy_group_margin_passed`: `True`
- `case_level_regression_zero`: `True`
- `exact_citation_regression_zero`: `True`
- `validity_regression_zero`: `True`
- `forbidden_claim_rate_zero`: `True`
- `answer_hygiene_leak_zero`: `True`
- `issue_evidence_shadow_passed`: `True`
- `unsupported_issue_answer_zero`: `True`
- `strict_filter_false_negative_within_threshold`: `True`
- `route_mismatch_zero`: `True`
- `latency_regression_passed`: `True`
- `candidate_payload_redacted`: `True`
- `artifact_redaction_passed`: `True`

## Overall Metrics

| Metric | Control | Candidate |
|---|---:|---:|
| `required_fact_recall` | 0.770 | 1.000 |
| `citation_recall` | 0.770 | 1.000 |
| `citation_precision` | 0.840 | 1.000 |
| `forbidden_claim_rate` | 0.000 | 0.000 |
| `refusal_accuracy` | 0.840 | 1.000 |
| `internal_term_leak_rate` | 0.000 | 0.000 |
| `p95_latency_ms` | 61.475 | 93.431 |
