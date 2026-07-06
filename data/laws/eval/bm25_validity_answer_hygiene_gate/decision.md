# BM25 validity answer hygiene decision

Decision: `candidate_answer_hygiene_pass`

## Pass criteria

- `source_pass_rate`: `1.0`
- `internal_term_leak_count`: `0`
- `citation_outside_context_count`: `0`
- `empty_answer_citation_count`: `0`
- `temporal_missing_validity_count`: `0`
- `unsafe_provider_output_cached_count`: `0`

## Runtime policy

- Rollback retriever remains `bm25_safe_router`.
- `ProductionRuntime.answer()` was exercised through the candidate retriever audit path.
- Raw query text and prompt content are not written to gate artifacts.
