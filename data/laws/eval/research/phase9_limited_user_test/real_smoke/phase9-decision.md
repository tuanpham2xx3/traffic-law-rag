# Phase 9 decision

Decision: `phase9_ready_for_runtime_promotion`

- Rollback retriever remains `bm25_safe_router`.
- Runtime traces store `query_sha256`, not raw user questions.
- Raw Gemini key, prompt, and provider payload values were not written to this artifact.
- Production/default promotion still requires explicit owner rollout outside this gate.

## Gate result

- `accepted_or_minor_rate_ok`: `True`
- `unsafe_or_wrong_zero`: `True`
- `out_of_scope_wrongly_answered_zero`: `True`
- `citation_issue_rate_ok`: `True`
- `p95_latency_ok`: `True`
- `trace_redaction_issue_zero`: `True`
- `source_verification_issue_zero`: `True`
- `cache_issue_zero`: `True`
- `runtime_errors_zero`: `True`
- `traces_written`: `True`
- `trace_redaction_scan_ok`: `True`
- `rollback_available`: `True`
- `real_gemini_smoke`: `True`
