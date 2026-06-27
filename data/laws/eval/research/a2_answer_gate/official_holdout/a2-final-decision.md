# A2 answer gate decision

Decision: `answer_gate_pass`

- Control retriever: `bm25_safe_router`
- Candidate retriever: `routed_intent_rerank`
- Answer generator: `deterministic_context_expanded_v1`

## Checks

- `missing_responses_zero`: `True`
- `fact_recall_not_lower`: `True`
- `citation_recall_not_lower`: `True`
- `citation_precision_not_lower`: `True`
- `forbidden_claim_rate_zero`: `True`
- `forbidden_claim_rate_not_higher`: `True`
- `refusal_accuracy_not_lower`: `True`
- `internal_term_leak_zero`: `True`
- `latency_p95_sla`: `True`

## Overall metrics

| Metric | Control | Candidate |
|---|---:|---:|
| `required_fact_recall` | 0.733 | 0.733 |
| `citation_recall` | 0.733 | 0.733 |
| `citation_precision` | 0.733 | 0.733 |
| `forbidden_claim_rate` | 0.000 | 0.000 |
| `refusal_accuracy` | 0.733 | 0.733 |
| `internal_term_leak_rate` | 0.000 | 0.000 |
| `latency_p95_ms` | 44.537 | 53.668 |
