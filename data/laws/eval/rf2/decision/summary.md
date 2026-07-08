# RF2 WP6 Decision Gate

Decision: `prepare_canary_package`

## Scope

- `canary_enabled`: `False`
- `production_default_changed`: `False`
- `default_promotion_approved`: `False`

## Checks

- `wp0_report_exists`: `True`
- `gold_integrity_report_exists`: `True`
- `owner_review_report_exists`: `True`
- `issue_evidence_report_exists`: `True`
- `scenario_answer_report_exists`: `True`
- `regression_report_exists`: `True`
- `per_group_metrics_exists`: `True`
- `wp0_freeze_passed`: `True`
- `gold_integrity_passed`: `True`
- `owner_review_passed`: `True`
- `strict_issue_evidence_passed`: `True`
- `scenario_answer_gold_passed`: `True`
- `regression_gate_passed`: `True`
- `frozen_owner_approved_cases_min`: `True`
- `gold_case_count_min`: `True`
- `evaluated_case_count_min`: `True`
- `answer_eval_case_count_min`: `True`
- `critical_group_rows_min`: `True`
- `critical_group_margin_passed`: `True`
- `wp4_taxonomy_group_margin_passed`: `True`
- `wp4_high_control_margin_clean`: `True`
- `candidate_fact_recall_not_below_control`: `True`
- `candidate_citation_recall_not_below_control`: `True`
- `latency_within_threshold`: `True`
- `critical_violations_zero`: `True`
- `rollback_rehearsal_plan_written`: `True`
- `rollback_rehearsal_plan_complete`: `True`
- `runtime_default_safe_router`: `True`
- `runtime_rollback_safe_router`: `True`
- `production_default_safe_router`: `True`
- `production_rollback_safe_router`: `True`
- `framework_candidate_not_default`: `True`
- `live_canary_disabled_by_default`: `True`

## Metrics

- `gold_cases`: `50`
- `frozen_cases`: `50`
- `evaluated_cases`: `50`
- `answer_eval_cases`: `50`
- `candidate_required_fact_recall`: `1.0`
- `control_required_fact_recall`: `0.77`
- `candidate_citation_recall`: `1.0`
- `control_citation_recall`: `0.77`
- `candidate_latency_p95_ms`: `93.43079995596781`
- `latency_limit_p95_ms`: `500.0`
- `critical_group_count`: `9`
- `critical_group_margin_failure_count`: `0`
- `hard_reject_violation_count`: `0`
- `rollback_plan_required_token_count`: `4`
- `hard_exact_citation_regression_count`: `0`
- `hard_exact_citation_set_mismatch_count`: `0`
- `hard_validity_regression_count`: `0`
- `hard_validity_case_failure_count`: `0`
- `hard_unsupported_issue_answer_count`: `0`
- `hard_cross_issue_citation_count`: `0`
- `hard_issue_cross_issue_citation_count`: `0`
- `hard_issue_unsupported_issue_answer_count`: `0`
- `hard_issue_strict_filter_false_negative_count`: `0`
- `hard_redaction_violation_count`: `0`
- `hard_redaction_scan_violation_count`: `0`
- `hard_answer_hygiene_leak_count`: `0`
- `hard_answer_eval_failure_bucket_count`: `0`
