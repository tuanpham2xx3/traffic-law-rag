# Phase 6.6 context/prompt audit

Date: 2026-06-26

## Summary

- Audited cases: `11`
- `over_refusal_due_to_fact_mapping`: `0`
- `all_expected_support_top10`: `0`
- `partial_top10_support`: `11`
- Main fix applied: Phase 6.5 triage now distinguishes `partial_top10_support` from `fix_context_formatting_or_prompt`.
- Generator change applied: none. The audit found that these are not safe prompt-only fixes because at least one expected citation is outside the packed top-10 context in every case.

## Case Decisions

| Case | Decision | Evidence | Next action |
|---|---|---|---|
| `gqv2_mh_license_points_auto_restore_12_months` | `partial_top10_support` with citation-selection symptom | 1/2 expected citations in top-10; facts pass; missing citation is sibling clause `dieu_58::khoan_1`. | Context packing/support closure backlog, not prompt-only. |
| `gqv2_mh_motorbike_emission_over_5_years` | `partial_top10_support` | 2/3 expected citations in top-10; missing law-level support at rank 19; one fact missing. | Promote law prohibition/definition hop with inspection procedure support. |
| `gqv2_mh_tt79_transition_special_machinery_registration` | `partial_top10_support` | 1/2 expected citations in top-10; missing same-article transition clause at rank 13. | Same-article transition clause closure. |
| `gqv2_new_dev_017_old_road_law_expiry` | `partial_top10_support` / support mapping gap | 1/2 expected citations in top-10; fact passes but effective-date citation is absent from rank-depth. | Article/effective-date support expansion, not silent citation injection. |
| `gqv2_val_034_old_b1_transition_exchange` | `partial_top10_support` | 1/2 expected citations in top-10; missing paired transition clause at rank 16; one fact missing. | Paired transition clause packing. |
| `gqv2_val_035_online_registration_vehicle_check` | `partial_top10_support` / support mapping gap | 1/2 expected citations in top-10; adjacent general-rule exception citation absent from rank-depth; one fact missing. | Same-article/sibling clause expansion. |
| `gqv2_val_037_alcohol_car_penalty_levels` | `partial_top10_support` | 2/3 expected citations in top-10; missing law prohibition hop at rank 18; one fact missing. | Promote prohibition-law hop with sanction chunks. |
| `gqv2_val_039_effective_dates_law_exception` | `partial_top10_support` | 1/2 expected citations in top-10; missing general effective-date clause at rank 13; one fact missing. | Article-level effective-date closure. |
| `gqv2_val_040_rental_driver_license_requirements` | `partial_top10_support` | 1/2 expected citations in top-10; missing adjacent point at rank 14; one fact missing. | Adjacent point closure for `dieu_50::khoan_2`. |
| `gqv2_val_045_clean_vehicle_inspection_transition` | `partial_top10_support` | 1/2 expected citations in top-10; missing effective-date clause at rank 20; one fact missing. | Pack transition clause with effective-date clause. |
| `gqv2_val_047_old_training_transition` | `partial_top10_support` / support mapping gap | 1/2 expected citations in top-10; effective-date clause absent from rank-depth; one fact missing. | Validity/effective-date support expansion. |

## Code Outcome

`research/answer_failure_triage.py` was updated so `fix_context_formatting_or_prompt` requires `all_expected_support_top10`, not merely any expected support in top-10.

This avoids sending partial-support cases to prompt cleanup and keeps Phase 7 blocked until rerun evidence is clean.

