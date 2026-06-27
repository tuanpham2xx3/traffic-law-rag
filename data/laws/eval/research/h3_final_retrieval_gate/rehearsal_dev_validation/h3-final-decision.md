# H3 final retrieval decision

Decision: `final_retrieval_pass`

- Candidate: `routed_intent_rerank`
- Control: `bm25_safe_router`
- Cases: `87`
- Top-k: `10`
- Candidate-k: `50`

## Checks

- `zero_regression_vs_control`: `True`
- `all_recall_gte_control`: `True`
- `chunk_recall_gte_control`: `True`
- `doc_recall_gte_control`: `True`
- `mrr_gte_control`: `True`
- `supporting_doc_r10_not_decrease`: `True`
- `p95_sla`: `True`
- `determinism_candidate`: `True`
- `determinism_control`: `True`
- `no_missing_case`: `True`
- `no_empty_result`: `True`
