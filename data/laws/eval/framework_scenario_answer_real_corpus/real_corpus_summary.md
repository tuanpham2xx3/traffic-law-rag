# Framework Scenario Answer Real-Corpus Gate

Decision: `framework_scenario_answer_real_corpus_pass`

This gate uses the real corpus chunk file with a small smoke gold set.
It does not change production defaults, rollback, canary traffic, or A2.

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

## Metrics

- `gold_cases`: `5`
- `evaluated_cases`: `5`
- `candidate_required_fact_recall`: `1.0`
- `candidate_citation_recall`: `1.0`
- `control_required_fact_recall`: `0.6`
- `control_citation_recall`: `0.6`
- `candidate_latency_p95_ms`: `45.062099990900606`
