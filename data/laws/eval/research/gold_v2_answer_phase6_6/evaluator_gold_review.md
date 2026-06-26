# Phase 6.6 evaluator/Gold review

Date: 2026-06-26

## Summary

- Reviewed cases: `7`
- `real_forbidden_claim`: `0`
- `gold_review_required`: `0`
- False positive / accepted artifacts: `7`
- Code fix applied: `research/gold_v2.py` now evaluates forbidden claims against local answer units and applies conservative guards for polarity, broad scope, and numeric-unit binding.

## Case Decisions

| Case | Outcome | Reason |
|---|---|---|
| `gqv2_ret_tt79_online_new_vehicle_registration` | `negation_false_positive` | Answer says the owner uses level-2 e-ID and must submit quality documents; old token recall borrowed `khong` from unrelated clauses. |
| `gqv2_rag_tt79_online_registration_no_vehicle_check` | `negation_false_positive` | Answer says the owner must submit quality documents and stamped rubbings; forbidden claim says the opposite. |
| `gqv2_rag_tt65_car_restore_points` | `negation_false_positive` | Answer says restoration requires passing both theory and simulation; if simulation fails, only theory result is reserved. |
| `gqv2_new_dev_004_tt79_repeals_tt28_article2` | `scope_false_positive` | Answer says Article 2 of Circular 28 is repealed, not the whole circular. |
| `gqv2_slot_051` | `accepted_evaluator_artifact` | Answer says 19 minutes and 23/25 points; old matcher treated token `25` as `25 minutes`. |
| `gqv2_slot_069` | `scope_false_positive` | Answer says only specific points of clause 2 Article 4 are repealed, not all of Article 4. |
| `gqv2_slot_070` | `negation_false_positive` | Answer says old A3 converts to B1, not class A. |

## Code Outcome

The evaluator still uses token recall as a candidate signal, but forbidden claims now need a matching local answer unit. Candidate matches are rejected when:

- The forbidden claim is broad (`toan bo`, `tat ca`, `moi`) but the answer is scoped or partial.
- A numeric unit in the claim, such as `25 phut`, is not present as the same number-unit pair in the answer unit.
- The answer unit has opposite polarity, for example `phai/can/co` versus a forbidden `khong phai/khong can`, or `khong phai hang A`.

No Gold files were changed.

