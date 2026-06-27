# Phase 6.7 Partial Support Context Expansion Review

Date: 2026-06-27

## Scope

Reviewed the 11 Phase 6.6 failures whose expected support was partially present in top-10 retrieval but deterministic answer generation still failed. Phase 6.7 used `deterministic_context_expanded_v1` with same-article neighbor expansion plus rank-depth backfill metadata.

## Overall Delta

| Metric | Phase 6.6 | Phase 6.7 | Delta |
|---|---:|---:|---:|
| Failed cases | 41 | 33 | -8 |
| Partial top-10 support failures | 11 | 5 | -6 |
| Required fact recall | 0.715 | 0.748 | +0.033 |
| Citation recall | 0.832 | 0.874 | +0.042 |
| Citation precision | 0.875 | 0.892 | +0.017 |
| Refusal accuracy | 0.875 | 0.892 | +0.017 |
| Forbidden claim rate | 0.000 | 0.000 | +0.000 |
| Internal term leak rate | 0.000 | 0.000 | +0.000 |

## 11-Case Checklist

| Case | Status | Split | Domain | Fact 6.6 | Fact 6.7 | Cite 6.6 | Cite 6.7 | Initial top-10 support gaps after 6.7 | Added chunks | Expansion reasons |
|---|---|---|---|---:|---:|---:|---:|---|---|---|
| `gqv2_mh_license_points_auto_restore_12_months` | resolved | dev | license_points_recovery | 1.000 | 1.000 | 0.500 | 1.000 | `LAW-TTATGTDB-2024::dieu_58::khoan_1::0359` | `LAW-TTATGTDB-2024::dieu_58::0358`<br>`LAW-TTATGTDB-2024::dieu_58::khoan_1::0359`<br>`LAW-TTATGTDB-2024::dieu_58::khoan_4::0362`<br>`LAW-TTATGTDB-2024::dieu_58::khoan_5::0363`<br>... +2 | `same_article_transition_closure` |
| `gqv2_mh_motorbike_emission_over_5_years` | still_partial_top10_support | dev | inspection | 0.750 | 0.750 | 0.667 | 0.667 | `-` | `TT-47-2024-BGTVT::dieu_28::0231`<br>`TT-47-2024-BGTVT::dieu_28::khoan_2::diem_a::0233`<br>`TT-47-2024-BGTVT::dieu_22::khoan_1::diem_g::0184`<br>`TT-47-2024-BGTVT::dieu_22::khoan_1::diem_h::0185`<br>... +2 | `same_article_transition_closure` |
| `gqv2_mh_tt79_transition_special_machinery_registration` | resolved | dev | validity_transition | 0.500 | 1.000 | 0.500 | 1.000 | `-` | `LAW-TTATGTDB-2024::dieu_89::khoan_4::0648`<br>`LAW-TTATGTDB-2024::dieu_89::khoan_5::0649`<br>`LAW-TTATGTDB-2024::dieu_89::khoan_6::0650`<br>`TT-79-2024-BCA::dieu_39::0317`<br>... +2 | `same_article_transition_closure` |
| `gqv2_new_dev_017_old_road_law_expiry` | resolved | dev | validity_repeal | 1.000 | 1.000 | 0.500 | 1.000 | `LAW-DUONGBO-2024::dieu_85::khoan_1::0749` | `LAW-TTATGTDB-2024::dieu_88::0617`<br>`LAW-TTATGTDB-2024::dieu_88::khoan_1::0618`<br>`LAW-TTATGTDB-2024::dieu_88::khoan_2::0619`<br>`LAW-DUONGBO-2024::dieu_85::0748`<br>... +2 | `same_article_transition_closure` |
| `gqv2_val_034_old_b1_transition_exchange` | still_partial_top10_support | validation | validity_transition | 0.500 | 0.500 | 0.500 | 0.500 | `-` | `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_c::0637`<br>`LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_dd::0639`<br>`LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_a::0635`<br>`LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_b::0636`<br>... +2 | `same_article_transition_closure` |
| `gqv2_val_035_online_registration_vehicle_check` | resolved | validation | vehicle_registration | 0.500 | 1.000 | 0.500 | 1.000 | `TT-79-2024-BCA::dieu_6::khoan_2::0041` | `TT-79-2024-BCA::dieu_6::0039`<br>`TT-79-2024-BCA::dieu_6::khoan_1::0040`<br>`TT-79-2024-BCA::dieu_6::khoan_2::0041`<br>`TT-79-2024-BCA::dieu_6::khoan_4::0043`<br>... +2 | `same_article_transition_closure` |
| `gqv2_val_037_alcohol_car_penalty_levels` | still_partial_top10_support | validation | sanctions | 0.500 | 0.500 | 0.667 | 0.667 | `-` | `ND-168-2024::dieu_6::khoan_1::diem_q::0102`<br>`ND-168-2024::dieu_6::khoan_6::diem_a::0103`<br>`ND-168-2024::dieu_6::khoan_6::diem_b::0104`<br>`ND-168-2024::dieu_6::khoan_6::diem_dd::0106`<br>... +2 | `same_article_transition_closure` |
| `gqv2_val_039_effective_dates_law_exception` | resolved | validation | validity_effective_date | 0.500 | 1.000 | 0.500 | 1.000 | `-` | `LAW-TTATGTDB-2024::dieu_88::0617`<br>`LAW-TTATGTDB-2024::dieu_88::khoan_1::0618`<br>`LAW-TTATGTDB-2024::dieu_88::khoan_4::0621`<br>`TT-47-2024-BGTVT::dieu_35::khoan_1::diem_e::0270`<br>... +2 | `same_article_transition_closure` |
| `gqv2_val_040_rental_driver_license_requirements` | resolved | validation | driver_license | 0.500 | 1.000 | 0.500 | 1.000 | `-` | `ND-168-2024::dieu_5::khoan_3::diem_c::0055`<br>`ND-168-2024::dieu_5::khoan_7::0059`<br>`ND-168-2024::dieu_50::khoan_1::0932`<br>`ND-168-2024::dieu_50::khoan_2::diem_b::0933`<br>... +2 | `same_article_transition_closure` |
| `gqv2_val_045_clean_vehicle_inspection_transition` | still_partial_top10_support | validation | inspection | 0.500 | 0.500 | 0.500 | 0.500 | `-` | `TT-79-2024-BCA::dieu_3::khoan_5::0382`<br>`TT-79-2024-BCA::dieu_3::khoan_6::0383`<br>`TT-79-2024-BCA::dieu_3::khoan_7::0384`<br>`TT-79-2024-BCA::dieu_3::khoan_9::0386`<br>... +2 | `same_article_transition_closure` |
| `gqv2_val_047_old_training_transition` | still_partial_top10_support | validation | validity_transition | 0.500 | 0.500 | 0.500 | 0.500 | `LAW-TTATGTDB-2024::dieu_88::khoan_1::0618` | `LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_l::0645`<br>`LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_m::0646`<br>`LAW-TTATGTDB-2024::dieu_89::khoan_3::diem_n::0647`<br>`LAW-TTATGTDB-2024::dieu_89::khoan_5::0649`<br>... +2 | `same_article_transition_closure` |

## Result

Resolved 6 of 11 partial-support failures. Remaining partial-support failures: 5.

Resolved IDs:
- `gqv2_mh_license_points_auto_restore_12_months`
- `gqv2_mh_tt79_transition_special_machinery_registration`
- `gqv2_new_dev_017_old_road_law_expiry`
- `gqv2_val_035_online_registration_vehicle_check`
- `gqv2_val_039_effective_dates_law_exception`
- `gqv2_val_040_rental_driver_license_requirements`

Still partial-support IDs:
- `gqv2_mh_motorbike_emission_over_5_years`
- `gqv2_val_034_old_b1_transition_exchange`
- `gqv2_val_037_alcohol_car_penalty_levels`
- `gqv2_val_045_clean_vehicle_inspection_transition`
- `gqv2_val_047_old_training_transition`

## Notes

- Context expansion did not change retriever ranking; it changes answer-time context packing only.
- The evaluator cleanup fixed a Vietnamese negation false positive around `Khong tru diem...`, and the Phase 6.7 forbidden-claim gate is now clean.
- `Initial top-10 support gaps after 6.7` is a retrieval diagnostic, not an answer citation failure. A resolved case may still list a gap there if the added answer context came from article expansion.
- Remaining failures are not promoted to retrieval until their answer-layer behavior is reviewed separately.
