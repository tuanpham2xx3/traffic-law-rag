# Audit lỗi live Gold

Root cause chưa được xác nhận; next_check chỉ là bước điều tra.

| Case | Domain | Status | Hard failures | Next check |
|---|---|---|---|---|
| gqv2_ret_tt79_online_new_vehicle_registration | vehicle_registration | completed | [] | compare_claims_with_gold_and_source |
| gqv2_ret_tt79_registration_recall_procedure | vehicle_registration | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_ret_tt65_motorbike_restore_points | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_ret_tt65_car_restore_points | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_ret_tt47_motorbike_emission_over_5_years | inspection | completed | [] | compare_claims_with_gold_and_source |
| gqv2_ret_law_ttatgtdb_stop_vehicle_definition | traffic_rules | completed | [] | compare_claims_with_gold_and_source |
| gqv2_ret_law_duongbo_infrastructure_protection | road_infrastructure | completed | [] | compare_claims_with_gold_and_source |
| gqv2_ret_law_duongbo_maintenance_actions | road_infrastructure | completed | [] | compare_claims_with_gold_and_source |
| gqv2_rag_tt79_online_registration_no_vehicle_check | vehicle_registration | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_rag_tt65_car_restore_points | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_rag_nd168_alcohol_over_80_penalty | sanctions | completed | [] | compare_claims_with_gold_and_source |
| gqv2_rag_nd168_speed_20_to_35_penalty | sanctions | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_rag_tt47_motorbike_emission_over_5_years | inspection | completed | [] | compare_claims_with_gold_and_source |
| gqv2_val_driver_license_expired_not_effective | validity_license | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_val_vehicle_registration_expired_exchange | validity_action_required | completed | [] | compare_claims_with_gold_and_source |
| gqv2_mh_license_points_restore_car | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_mh_online_new_vehicle_registration_conditions | vehicle_registration | completed | [] | compare_claims_with_gold_and_source |
| gqv2_mh_vehicle_registration_expired_exchange | vehicle_registration | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_mh_road_damage_and_maintenance_actions | road_infrastructure | completed | [] | compare_claims_with_gold_and_source |
| gqv2_new_dev_009_registration_submission_channels | vehicle_registration | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_new_dev_012_recovery_test_authorities | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_new_dev_014_driver_documents_and_eligibility | driver_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_new_dev_015_unresolved_violation_registration | validity_action_required | completed | [] | compare_claims_with_gold_and_source |
| gqv2_new_dev_019_first_inspection_exemption | inspection | completed | [] | compare_claims_with_gold_and_source |
| gqv2_new_dev_021_existing_expressway_transition | validity_transition | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_new_dev_025_who_may_take_recovery_test | license_points_recovery | completed | ['fact_recall_below_0_50'] | compare_claims_with_gold_and_source |
| gqv2_new_dev_027_self_drive_rental_and_road_eligibility | driver_license | completed | [] | compare_claims_with_gold_and_source |
| gqv2_val_028_effective_action_roads | validity_action_required | completed | [] | compare_claims_with_gold_and_source |
| gqv2_val_029_license_validity_idp | validity_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_val_033_overtaking_signal_decision | traffic_rules | completed | [] | compare_claims_with_gold_and_source |
| gqv2_val_035_online_registration_vehicle_check | vehicle_registration | completed | [] | compare_claims_with_gold_and_source |
| gqv2_val_036_roadwork_no_permit_safety | road_infrastructure | completed | [] | compare_claims_with_gold_and_source |
| gqv2_val_040_rental_driver_license_requirements | driver_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_val_041_old_a1_optional_exchange | validity_action_required | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_val_042_license_expired_or_withdrawn | validity_license | refused | ['fact_recall_below_0_50'] | trace_scope_planner_and_evidence |
| gqv2_val_043_repeal_and_road_transition | validity_repeal | completed | [] | compare_claims_with_gold_and_source |
