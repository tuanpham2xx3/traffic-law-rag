# RF15 v2 corpus fixture — taxonomy and review

Status: approved fixture data only; no RF15 runtime change and no live provider benchmark was run.

## Approval

Independent review approved 300 of 300 rows and rejected 0. The final review verified current-corpus chunk/document mapping, exact reviewed-profile targets, canonical schema fields, ID format, category allocation, and two-leaf contracts for all multi-action rows.

## Allocation

| Category | Rows |
|---|---:|
| signal | 30 |
| speed | 30 |
| alcohol_drugs | 25 |
| license_conditions | 25 |
| personal_safety | 25 |
| passenger_cargo | 20 |
| lane_turn_stop_expressway | 20 |
| vehicle_conditions | 20 |
| special_transport | 20 |
| registration_plates_foreign | 15 |
| procedure_authority | 15 |
| license_points_validity_transition | 15 |
| exact_validity_adversarial | 20 |
| multi_action | 20 |
| **Total** | **300** |

## Oracle policy

Reviewed RF15 profiles use their exact current-corpus target chunk. Missing material speed/alcohol slots use clarification policy; unreviewed subtype, foreign-jurisdiction and out-of-profile cases use unsupported-scope policy. Multi-action rows carry two independently specified leaf rules and per-leaf source basis where an answer profile applies.

## Coverage gaps

The fixture intentionally does not assert legal answers outside the currently reviewed RF15 profile registry. Truck, bus, tractor, electric subtype, broad procedure, registration, validity and special-transport questions are retained only with clarify or unsupported-scope policy where applicable.

## Unresolved oracle review

No unresolved rows remain after final review. The companion `rf15_v2_unresolved_oracle_review.jsonl` is intentionally empty.
