# H2 final retrieval decision

Decision: `keep_frozen_control`

- Candidate: `calibrated_doc_guard`
- Control: `bm25_safe_router`
- Cases: `30`
- Top-k: `10`

## Checks

- `zero_regression_vs_control`: `False`
- `zero_regression_vs_bm25_reference`: `True`
- `all_recall_gte_control`: `False`
- `chunk_recall_gte_control`: `False`
- `doc_recall_gte_control`: `True`
- `mrr_gte_control`: `False`
- `supporting_doc_r10_not_decrease`: `True`
- `p95_sla`: `True`
- `determinism_candidate`: `True`
- `determinism_control`: `True`
- `no_missing_case`: `True`
- `no_empty_result`: `True`
