# Gold v2 dedup/source-quality pass — 2026-06-26

## Outcome

- Exact duplicate questions: 0.
- Near duplicates at validator thresholds 0.94, 0.90 and 0.85: 0.
- Near duplicates at exploratory threshold 0.80: 1 retained intentionally.
- Source-verified cases after pass: 120/120.
- Human approval: still pending by design.
- Validator: 0 critical issues, 0 issues.
- Tests: `py -3 -m pytest -q` -> 82 passed.

## Cases requiring re-review

The pass rewrote or materially expanded these 10 cases. Their rows in
`human-approval-workbook.dedup-polished.csv` are reset for human re-review.

- `gqv2_ret_tt79_partial_online_plate_issue`
- `gqv2_ret_tt65_motorbike_restore_points`
- `gqv2_ret_tt65_car_restore_points`
- `gqv2_ret_tt47_motorbike_emission_over_5_years`
- `gqv2_rag_tt79_online_registration_no_vehicle_check`
- `gqv2_rag_tt65_motorbike_restore_points`
- `gqv2_rag_tt65_car_restore_points`
- `gqv2_rag_nd168_alcohol_over_80_penalty`
- `gqv2_mh_road_damage_and_maintenance_actions`
- `gqv2_new_dev_010_road_infrastructure_components`

## Human-review preservation

- Previous workbook backup: `evals/gold/human-approval-workbook.before-dedup-fix.csv`.
- The original workbook was open/locked during the pass, so the polished review workbook was written separately:
  `evals/gold/human-approval-workbook.dedup-polished.csv`.
- Valid prior approvals on unchanged rows were preserved in the polished workbook.
- Changed rows have blank `decision`/`reviewer` and a reset note so they can be reviewed again.

## Remaining near-overlap note

The exploratory scanner still flags one pair at threshold 0.80:

1. `gqv2_val_tt65_effective_from_2025` vs `gqv2_val_tt79_effective_from_2025`
   - Same question form, different legal instrument.
   - Retained intentionally because it tests validity/effective-date handling across two documents.

