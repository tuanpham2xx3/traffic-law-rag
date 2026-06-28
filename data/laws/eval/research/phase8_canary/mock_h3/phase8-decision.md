# Phase 8 decision

Decision: `phase8_shadow_canary_pass`

- Rollback retriever remains `bm25_safe_router`.
- Candidate retriever remains feature-flagged as `routed_intent_rerank`.
- Raw Gemini key/query/prompt values were not written to this artifact.

## Gate result

- `health_ok`: `True`
- `runtime_smoke_ok`: `True`
- `candidate_source_pass_rate_100`: `True`
- `unsupported_claim_zero`: `True`
- `unverified_required_claim_zero`: `True`
- `citation_outside_context_zero`: `True`
- `forbidden_claim_zero`: `True`
- `traces_written`: `True`
