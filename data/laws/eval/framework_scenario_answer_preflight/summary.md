# Framework Scenario Answer Preflight Gate

Decision: `framework_scenario_answer_preflight_pass`

## Checks

- `framework_route_forced_in_gate`: `True`
- `success_rows_use_framework_variant`: `True`
- `ok_only_when_source_verdict_passed`: `True`
- `scenario_answer_happy_path_passes`: `True`
- `fallback_no_fake_issue_bucket`: `True`
- `dirty_provider_cases_fail_closed`: `True`
- `scenario_support_metadata_present`: `True`
- `source_pass_rate_100`: `True`
- `surface_leak_count_zero`: `True`
- `raw_query_not_in_artifacts`: `True`
- `production_default_unchanged`: `True`
- `rollback_unchanged`: `True`

## Pass Criteria

- `source_pass_rate`: `1.0`
- `surface_leak_count`: `0`
- `scenario_support_metadata_rows`: `5`
- `scenario_supported_issue_count`: `9`
- `failed_closed_dirty_case_count`: `4`
