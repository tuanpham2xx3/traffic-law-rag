# BM25 validity answer hygiene gate

Decision: `candidate_answer_hygiene_pass`

## Checks

- `candidate_route_forced_in_gate`: `True`
- `candidate_success_rows_use_candidate_variant`: `True`
- `ok_only_when_source_verdict_passed`: `True`
- `exact_citation_happy_path_passes`: `True`
- `validity_happy_path_passes`: `True`
- `light_scenario_happy_path_passes`: `True`
- `deterministic_path_passes`: `True`
- `fallback_refusal_controlled`: `True`
- `dirty_provider_cases_fail_closed`: `True`
- `source_pass_rate_100`: `True`
- `internal_term_leak_count_zero`: `True`
- `citation_outside_context_count_zero`: `True`
- `empty_answer_citation_count_zero`: `True`
- `temporal_missing_validity_count_zero`: `True`
- `unsafe_provider_output_cached_count_zero`: `True`
- `raw_query_not_in_artifacts`: `True`
- `runtime_router_default_unchanged`: `True`
- `verified_answer_cached`: `True`
- `manifest_switch_cache_miss`: `True`
- `cache_surface_redacted`: `True`

## Pass criteria

- `source_pass_rate`: `1.0`
- `internal_term_leak_count`: `0`
- `citation_outside_context_count`: `0`
- `empty_answer_citation_count`: `0`
- `temporal_missing_validity_count`: `0`
- `unsafe_provider_output_cached_count`: `0`

## Scope

- Production router/defaults are unchanged.
- Candidate route is forced only inside this gate.
