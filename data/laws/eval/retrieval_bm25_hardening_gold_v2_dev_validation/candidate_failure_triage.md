# BM25 validity candidate failure triage

Scope: `text_only::normalized_rerank` on Gold v2 dev/validation OCR validity corpus.

## Family summary

- `natural_scenario_lookup`: `47/53` pass, R@10 `0.887`, failures `{'wrong_article': 2, 'wrong_clause': 1, 'wrong_doc': 3}`
- `validity_lookup`: `31/34` pass, R@10 `0.912`, failures `{'wrong_article': 1, 'wrong_clause': 1, 'wrong_doc': 1}`

## Open diagnostic failures

### `gqv2_dev_gqv2_ret_law_ttatgtdb_stop_vehicle_definition::text_only::normalized_rerank`
- family: `natural_scenario_lookup`
- failure_types: `wrong_article`
- query_date: `2026-06-24`
- expected_doc_ids: `LAW-TTATGTDB-2024`
- top_matched_chunks: `LAW-TTATGTDB-2024::dieu_57::khoan_8::diem_b::0354, LAW-TTATGTDB-2024::dieu_25::khoan_1::diem_c::0009, LAW-DUONGBO-2024::dieu_70::khoan_3::0659`

### `gqv2_dev_gqv2_ret_law_ttatgtdb_priority_vehicles::text_only::normalized_rerank`
- family: `natural_scenario_lookup`
- failure_types: `wrong_clause`
- query_date: `2026-06-24`
- expected_doc_ids: `LAW-TTATGTDB-2024`
- top_matched_chunks: `LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_dd::0023, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_b::0020, LAW-TTATGTDB-2024::dieu_27::khoan_2::diem_c::0021`

### `gqv2_dev_gqv2_ret_law_duongbo_road_components::text_only::normalized_rerank`
- family: `natural_scenario_lookup`
- failure_types: `wrong_article`
- query_date: `2026-06-24`
- expected_doc_ids: `LAW-DUONGBO-2024`
- top_matched_chunks: `LAW-DUONGBO-2024::dieu_35::khoan_2::diem_a::0372, LAW-TTATGTDB-2024::dieu_83::khoan_2::diem_d::0571, LAW-DUONGBO-2024::dieu_36::khoan_2::diem_e::0394`

### `gqv2_dev_gqv2_val_tt79_effective_from_2025::text_only::normalized_rerank`
- family: `validity_lookup`
- failure_types: `wrong_article`
- query_date: `2025-01-02`
- expected_doc_ids: `TT-79-2024-BCA`
- top_matched_chunks: `TT-79-2024-BCA::dieu_3::khoan_7::0389, TT-79-2024-BCA::dieu_39::khoan_3::0325, TT-79-2024-BCA::dieu_3::khoan_8::0390`

### `gqv2_dev_gqv2_mh_online_new_vehicle_registration_conditions::text_only::normalized_rerank`
- family: `natural_scenario_lookup`
- failure_types: `wrong_doc`
- query_date: `2026-06-24`
- expected_doc_ids: `LAW-TTATGTDB-2024`
- top_matched_chunks: `TT-79-2024-BCA::dieu_33::khoan_7::diem_a::0243, TT-79-2024-BCA::section_or_paragraph::0001, TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0046`

### `gqv2_dev_gqv2_new_dev_003_old_license_continues::text_only::normalized_rerank`
- family: `validity_lookup`
- failure_types: `wrong_clause`
- query_date: `2026-06-24`
- expected_doc_ids: `LAW-TTATGTDB-2024`
- top_matched_chunks: `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636, LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637`

### `gqv2_dev_gqv2_new_dev_012_recovery_test_authorities::text_only::normalized_rerank`
- family: `natural_scenario_lookup`
- failure_types: `wrong_doc`
- query_date: `2026-06-24`
- expected_doc_ids: `TT-65-2024-BCA`
- top_matched_chunks: `ND-168-2024::dieu_51::khoan_1::diem_b::0942, TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029, TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`

### `gqv2_dev_gqv2_new_dev_027_self_drive_rental_and_road_eligibility::text_only::normalized_rerank`
- family: `natural_scenario_lookup`
- failure_types: `wrong_doc`
- query_date: `2026-06-24`
- expected_doc_ids: `LAW-DUONGBO-2024`
- top_matched_chunks: `LAW-TTATGTDB-2024::dieu_45::khoan_2::diem_b::0224, ND-168-2024::dieu_20::0413, LAW-DUONGBO-2024::dieu_56::khoan_10::0550`

### `gqv2_validation_gqv2_val_042_license_expired_or_withdrawn::text_only::normalized_rerank`
- family: `validity_lookup`
- failure_types: `wrong_doc`
- query_date: `2026-06-24`
- expected_doc_ids: `LAW-TTATGTDB-2024`
- top_matched_chunks: `ND-168-2024::dieu_18::khoan_8::diem_b::0407, ND-168-2024::dieu_18::khoan_5::diem_a::0395, ND-168-2024::dieu_18::khoan_7::diem_b::0400`

## Decision impact

- Seed P0 amendment and validity cases pass on the selected candidate combo.
- Gold v2 diagnostic failures remain in natural/validity families and are not used to promote the runtime/default.
- `bm25_validity_candidate` remains explicit opt-in; default stays `bm25_safe_router`.
