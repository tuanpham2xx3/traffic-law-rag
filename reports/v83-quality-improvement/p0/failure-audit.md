# Audit lỗi v83 expanded 90

Root cause chưa được xác nhận; next_check chỉ là bước điều tra.

| Case | Domain | Status | Hard failures | Next check |
|---|---|---|---|---|
| gqv2_ret_tt79_registration_recall_procedure | vehicle_registration | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_ret_tt65_motorbike_restore_points | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_ret_tt65_car_restore_points | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_ret_nd168_alcohol_over_80 | sanctions | clarification_pending | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_ret_nd168_refuse_alcohol_test | sanctions | clarification_pending | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_ret_law_ttatgtdb_stop_vehicle_definition | traffic_rules | completed | ['request_controls_stuck'] | reprobe_ui_completion |
| gqv2_rag_tt79_online_registration_no_vehicle_check | vehicle_registration | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_rag_tt65_car_restore_points | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_rag_nd168_speed_20_to_35_penalty | sanctions | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_rag_law_ttatgtdb_stop_vehicle_definition | traffic_rules | completed | ['request_controls_stuck'] | reprobe_ui_completion |
| gqv2_val_tt79_old_registration_forms_until_2025 | validity_transition | completed | ['forbidden_claim'] | compare_claims_with_gold_and_source |
| gqv2_val_driver_license_expired_not_effective | validity_license | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_mh_license_points_restore_car | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_mh_motorbike_emission_over_5_years | inspection | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_new_dev_001_rental_driver_license | driver_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_new_dev_003_old_license_continues | validity_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_new_dev_006_inspection_any_center | inspection | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_new_dev_009_registration_submission_channels | vehicle_registration | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_new_dev_011_expired_license_under_year_fine | sanctions | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_new_dev_012_recovery_test_authorities | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_new_dev_016_old_a1_unexchanged_scope | validity_license | completed | ['forbidden_claim', 'fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_new_dev_021_existing_expressway_transition | validity_transition | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_new_dev_024_expired_license_one_year_fine | sanctions | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_new_dev_025_who_may_take_recovery_test | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_new_dev_027_self_drive_rental_and_road_eligibility | driver_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_val_029_license_validity_idp | validity_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_val_040_rental_driver_license_requirements | driver_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_val_042_license_expired_or_withdrawn | validity_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
