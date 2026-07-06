# BM25 location-locked canary gate

Decision: `phase16_location_locked_ready_for_controlled_canary`

## Scope

- Production default remains `bm25_safe_router`.
- Candidate is `bm25_validity_location_locked_candidate`.
- Live canary is not started by this gate.
- Hybrid/vector retrieval remains design-only.

## Metrics

- `shadow.control_recall_at_10`: `0.8288288288288288`
- `shadow.candidate_recall_at_10`: `0.972972972972973`
- `shadow.candidate_exact_recall_at_10`: `1.0`
- `shadow.candidate_validity_recall_at_10`: `0.9705882352941176`
- `shadow.wrong_top1_exact_citation_count`: `0`
- `shadow.pass_to_fail_regression_count`: `0`
- `shadow.validity_regression_count`: `0`
- `shadow.source_verification_pass_rate`: `1.0`
- `shadow.candidate_warm_p95_control_ratio`: `0.9886414259530505`
- `shadow.candidate_warm_p99_control_ratio`: `1.064871293222507`
- `ablation.control_recall_at_10`: `0.8288288288288288`
- `ablation.candidate_recall_at_10`: `0.972972972972973`
- `ablation.control_exact_recall_at_10`: `0.8148148148148148`
- `ablation.candidate_exact_recall_at_10`: `1.0`
- `ablation.control_validity_recall_at_10`: `0.8823529411764706`
- `ablation.candidate_validity_recall_at_10`: `0.9705882352941176`
- `ablation.candidate_wrong_top1_exact_citation_count`: `0`
- `ablation.candidate_pass_to_fail_regression_count`: `0`
- `ablation.candidate_validity_regression_count`: `0`
- `ablation.candidate_warm_latency_p99_control_ratio`: `1.1780442457750657`

## Checks

- `canary_config_candidate_exact`: `True`
- `canary_config_bounded_to_5_percent`: `True`
- `canary_config_scope_narrow`: `True`
- `production_default_remains_bm25_safe_router`: `True`
- `production_candidate_not_promoted`: `True`
- `production_rollback_safe`: `True`
- `shadow_candidate_exact`: `True`
- `shadow_technical_checks_pass`: `True`
- `shadow_wrong_top1_zero`: `True`
- `shadow_pass_to_fail_zero`: `True`
- `shadow_validity_regression_zero`: `True`
- `shadow_source_verification_100`: `True`
- `shadow_exact_recall_at_10_gate`: `True`
- `shadow_validity_recall_at_10_not_below_control`: `True`
- `shadow_latency_denominators_present`: `True`
- `shadow_warm_p95_ratio_gate`: `True`
- `shadow_warm_p99_ratio_gate`: `True`
- `answer_hygiene_pass`: `True`
- `answer_hygiene_for_location_locked`: `True`
- `answer_hygiene_checks_pass`: `True`
- `ablation_candidate_present`: `True`
- `ablation_overall_r10_ge_control`: `True`
- `ablation_exact_r10_gate`: `True`
- `ablation_validity_r10_ge_control`: `True`
- `ablation_wrong_top1_zero`: `True`
- `ablation_pass_to_fail_zero`: `True`
- `ablation_validity_regression_zero`: `True`
- `ablation_warm_p99_ratio_gate`: `True`
- `rollback_rehearsal_pass`: `True`
- `source_artifact_redaction_pass`: `True`
- `owner_approval_valid`: `True`

## Owner Approval

- `present`: `True`
- `valid`: `True`
