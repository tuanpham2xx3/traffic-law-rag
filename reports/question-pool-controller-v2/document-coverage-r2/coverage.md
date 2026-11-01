# Train question coverage and document quotas

Revision: `document-coverage-r2` · current controller: `current-merged150-r7`

**Current:** 148 admitted TRAIN questions; coverage by physical PDF part 17/37 (45.9%); canonical instruments 17/33.

This measures whether a PDF part has any admitted question. It is not proposition coverage. The source inventory says approval and current legal validity are not assessed; the semantic denominator is unverified, so it cannot support an optimal lifetime quota.

Source bundle status: `PARTIAL_WITH_EXACT_HASH_ALTERNATE`; 38 local source copies are absent, but exact-hash copies were verified at their manifest-pinned original paths.

## Provisional batch guardrails

- At most **5 per physical PDF part**, **8 per canonical instrument** across parts, and **2 per article family** in a 50-question wave.
- Current source parts with zero TRAIN questions rank first only after source, road-domain, exact split, protected-scope, distinct-proposition, and runtime-pair gates pass.
- Do not exceed **40 cumulative TRAIN questions per physical PDF part** without a verified distinct-proposition capacity record and a review receipt. This is a temporary concentration stop (20% of the lower 200-question working target), not a claim about legal content capacity.
- If those caps leave fewer than 50 eligible questions, publish fewer. Never fill by paraphrase, reusing a passage, or moving Gold/heldout material.

## Current counts by physical PDF part

| PDF part | Instrument | TRAIN | Share | Articles | Status |
|---|---|---:|---:|---:|---|
| 08-VBHN-BTC-2023 | 08-VBHN-BTC-2023 | 0 | 0.0% | 0 | zero_train_questions |
| LAW-TTATGTDB-2024-P1 | LAW-TTATGTDB-2024 | 0 | 0.0% | 0 | zero_train_questions |
| ND-165-2024 | ND-165-2024 | 0 | 0.0% | 0 | zero_train_questions |
| ND-168-2024 | ND-168-2024 | 0 | 0.0% | 0 | zero_train_questions |
| ND-218-2026-PART2 | ND-218-2026 | 0 | 0.0% | 0 | zero_train_questions |
| ND-238-2026 | ND-238-2026 | 0 | 0.0% | 0 | zero_train_questions |
| ND-241-2026 | ND-241-2026 | 0 | 0.0% | 0 | zero_train_questions |
| TT-105-2026-BCA | TT-105-2026-BCA | 0 | 0.0% | 0 | zero_train_questions |
| TT-13-2025-BCA-P1 | TT-13-2025-BCA | 0 | 0.0% | 0 | zero_train_questions |
| TT-14-2025-BXD-PART1 | TT-14-2025-BXD | 0 | 0.0% | 0 | zero_train_questions |
| TT-155-2025-BTC | TT-155-2025-BTC | 0 | 0.0% | 0 | zero_train_questions |
| TT-17-2026-BXD-PART1 | TT-17-2026-BXD | 0 | 0.0% | 0 | zero_train_questions |
| TT-238-2016-TT-BTC | TT-238-2016-TT-BTC | 0 | 0.0% | 0 | zero_train_questions |
| TT-40-2025-BXD | TT-40-2025-BXD | 0 | 0.0% | 0 | zero_train_questions |
| TT-47-2024-BGTVT | TT-47-2024-BGTVT | 0 | 0.0% | 0 | zero_train_questions |
| TT-51-2025-BCA | TT-51-2025-BCA | 0 | 0.0% | 0 | zero_train_questions |
| TT-55-2022-TT-BTC | TT-55-2022-TT-BTC | 0 | 0.0% | 0 | zero_train_questions |
| TT-65-2024-BCA | TT-65-2024-BCA | 0 | 0.0% | 0 | zero_train_questions |
| TT-73-2024-BCA | TT-73-2024-BCA | 0 | 0.0% | 0 | zero_train_questions |
| TT-79-2024-BCA | TT-79-2024-BCA | 0 | 0.0% | 0 | zero_train_questions |
| ND-236-2026-PART1 | ND-236-2026 | 1 | 0.7% | 1 | covered |
| LAW-DUONGBO-2024 | LAW-DUONGBO-2024 | 2 | 1.4% | 1 | covered |
| ND-218-2026-PART1 | ND-218-2026 | 3 | 2.0% | 2 | covered |
| TT-17-2026-BXD-PART2 | TT-17-2026-BXD | 3 | 2.0% | 2 | covered |
| ND-184-2025-PART1 | ND-184-2025 | 4 | 2.7% | 1 | covered |
| TT-11-2024-BGTVT | TT-11-2024-BGTVT | 4 | 2.7% | 1 | covered |
| TT-19-2026-BXD-PART1 | TT-19-2026-BXD | 4 | 2.7% | 1 | covered |
| TT-12-2025-BCA-PART1 | TT-12-2025-BCA | 5 | 3.4% | 3 | covered |
| TT-14-2025-BXD-PART2 | TT-14-2025-BXD | 5 | 3.4% | 2 | covered |
| TT-12-2025-BXD-PART1 | TT-12-2025-BXD | 6 | 4.1% | 3 | covered |
| ND-151-2024-PART1 | ND-151-2024 | 9 | 6.1% | 1 | covered |
| ND-176-2024 | ND-176-2024 | 9 | 6.1% | 4 | covered |
| ND-67-2023 | ND-67-2023 | 11 | 7.4% | 4 | covered |
| LAW-TTATGTDB-2024-P2 | LAW-TTATGTDB-2024 | 12 | 8.1% | 3 | covered |
| ND-156-2024 | ND-156-2024 | 19 | 12.8% | 11 | covered |
| ND-158-2024-PART1 | ND-158-2024 | 19 | 12.8% | 4 | covered |
| ND-166-2024 | ND-166-2024 | 32 | 21.6% | 7 | covered |

## Counts by canonical instrument

| Instrument | PDF parts | TRAIN | Share | Status |
|---|---|---:|---:|---|
| ND-166-2024 | ND-166-2024 | 32 | 21.6% | covered |
| ND-156-2024 | ND-156-2024 | 19 | 12.8% | covered |
| ND-158-2024 | ND-158-2024-PART1 | 19 | 12.8% | covered |
| LAW-TTATGTDB-2024 | LAW-TTATGTDB-2024-P1, LAW-TTATGTDB-2024-P2 | 12 | 8.1% | covered |
| ND-67-2023 | ND-67-2023 | 11 | 7.4% | covered |
| ND-151-2024 | ND-151-2024-PART1 | 9 | 6.1% | covered |
| ND-176-2024 | ND-176-2024 | 9 | 6.1% | covered |
| TT-12-2025-BXD | TT-12-2025-BXD-PART1 | 6 | 4.1% | covered |
| TT-12-2025-BCA | TT-12-2025-BCA-PART1 | 5 | 3.4% | covered |
| TT-14-2025-BXD | TT-14-2025-BXD-PART1, TT-14-2025-BXD-PART2 | 5 | 3.4% | covered |
| ND-184-2025 | ND-184-2025-PART1 | 4 | 2.7% | covered |
| TT-11-2024-BGTVT | TT-11-2024-BGTVT | 4 | 2.7% | covered |
| TT-19-2026-BXD | TT-19-2026-BXD-PART1 | 4 | 2.7% | covered |
| ND-218-2026 | ND-218-2026-PART1, ND-218-2026-PART2 | 3 | 2.0% | covered |
| TT-17-2026-BXD | TT-17-2026-BXD-PART1, TT-17-2026-BXD-PART2 | 3 | 2.0% | covered |
| LAW-DUONGBO-2024 | LAW-DUONGBO-2024 | 2 | 1.4% | covered |
| ND-236-2026 | ND-236-2026-PART1 | 1 | 0.7% | covered |
| 08-VBHN-BTC-2023 | 08-VBHN-BTC-2023 | 0 | 0.0% | zero_train_questions |
| ND-165-2024 | ND-165-2024 | 0 | 0.0% | zero_train_questions |
| ND-168-2024 | ND-168-2024 | 0 | 0.0% | zero_train_questions |
| ND-238-2026 | ND-238-2026 | 0 | 0.0% | zero_train_questions |
| ND-241-2026 | ND-241-2026 | 0 | 0.0% | zero_train_questions |
| TT-105-2026-BCA | TT-105-2026-BCA | 0 | 0.0% | zero_train_questions |
| TT-13-2025-BCA | TT-13-2025-BCA-P1 | 0 | 0.0% | zero_train_questions |
| TT-155-2025-BTC | TT-155-2025-BTC | 0 | 0.0% | zero_train_questions |
| TT-238-2016-TT-BTC | TT-238-2016-TT-BTC | 0 | 0.0% | zero_train_questions |
| TT-40-2025-BXD | TT-40-2025-BXD | 0 | 0.0% | zero_train_questions |
| TT-47-2024-BGTVT | TT-47-2024-BGTVT | 0 | 0.0% | zero_train_questions |
| TT-51-2025-BCA | TT-51-2025-BCA | 0 | 0.0% | zero_train_questions |
| TT-55-2022-TT-BTC | TT-55-2022-TT-BTC | 0 | 0.0% | zero_train_questions |
| TT-65-2024-BCA | TT-65-2024-BCA | 0 | 0.0% | zero_train_questions |
| TT-73-2024-BCA | TT-73-2024-BCA | 0 | 0.0% | zero_train_questions |
| TT-79-2024-BCA | TT-79-2024-BCA | 0 | 0.0% | zero_train_questions |

## Limitations

- Structural denominator gate: `STOP_DENOMINATOR_NOT_VERIFIED`; verified units: `0`.
- Source-body denominator gate: `CONTINUE_DENOMINATOR_SEMANTIC_REVIEW`; verified proposition denominator: `None`.
- A zero-count PDF is not automatically eligible; some sources may be forms, protected, split-pending, or outside the road-traffic scope.
- Report is tied to exact current controller and source manifest hashes; it does not certify legal validity or model training.
