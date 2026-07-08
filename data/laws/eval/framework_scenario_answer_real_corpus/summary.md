# Framework Scenario Answer Offline Gate

Decision: `framework_scenario_answer_real_corpus_pass`

- Control retriever: `bm25_safe_router`
- Candidate retriever: `framework_scenario_candidate`
- Answer generator: `deterministic_context_baseline`
- Scope: `deterministic generator + Gold v2 evaluator`

## Checks

- `missing_responses_zero`: `True`
- `fact_recall_not_lower`: `True`
- `citation_recall_not_lower`: `True`
- `citation_precision_not_lower`: `True`
- `forbidden_claim_rate_zero`: `True`
- `refusal_accuracy_not_lower`: `True`
- `internal_term_leak_zero`: `True`
- `candidate_retriever_used`: `True`
- `scenario_decomposed_present`: `True`
- `fallback_safe_router_present`: `True`
- `bypass_legal_location_present`: `True`
- `scenario_issue_evidence_present`: `True`
- `ranked_chunk_issue_support_present`: `True`
- `scenario_supported_issue_ids_present`: `True`
- `fallback_rows_have_no_issue_support`: `True`
- `bypass_rows_have_no_issue_support`: `True`
- `candidate_payload_redacted`: `True`
- `artifact_redaction_passed`: `True`
- `real_corpus_chunks_used`: `True`
- `real_corpus_chunks_exists`: `True`
- `gold_case_count_min`: `True`
- `frozen_context_policy`: `True`

## Overall Metrics

| Metric | Control | Candidate |
|---|---:|---:|
| `required_fact_recall` | 0.600 | 1.000 |
| `citation_recall` | 0.600 | 1.000 |
| `citation_precision` | 0.600 | 1.000 |
| `forbidden_claim_rate` | 0.000 | 0.000 |
| `refusal_accuracy` | 0.600 | 1.000 |
| `internal_term_leak_rate` | 0.000 | 0.000 |
