# Next 50 feasibility ? r8

- Current pool: 148 TRAIN; target wave: 50.
- Remaining pre-authored drafts: 43; concentrated in: {'ND-166-2024': 39, 'LAW-TTATGTDB-2024-P2': 3, 'LAW-DUONGBO-2024': 1}.
- Structural candidate review queue: 278 rows, not semantically reviewed.
- Current quota upper bound from those bodies: **22 source bodies**, not questions or admissions.
- Counts by physical PDF part: `{'LAW-TTATGTDB-2024-P1': 5, 'TT-40-2025-BXD': 2, 'LAW-DUONGBO-2024': 5, 'TT-11-2024-BGTVT': 2, 'LAW-TTATGTDB-2024-P2': 3, 'ND-166-2024': 5}`.
- Counts by canonical instrument: `{'LAW-TTATGTDB-2024': 8, 'TT-40-2025-BXD': 2, 'LAW-DUONGBO-2024': 5, 'TT-11-2024-BGTVT': 2, 'ND-166-2024': 5}`.
- Counts by article family: `{'LAW-TTATGTDB-2024::dieu_3': 2, 'LAW-TTATGTDB-2024::dieu_6': 2, 'LAW-TTATGTDB-2024::dieu_8': 1, 'TT-40-2025-BXD::dieu_3': 2, 'LAW-DUONGBO-2024::dieu_39': 2, 'LAW-DUONGBO-2024::dieu_4': 2, 'LAW-DUONGBO-2024::dieu_40': 1, 'TT-11-2024-BGTVT::dieu_4': 2, 'LAW-TTATGTDB-2024::dieu_47': 2, 'LAW-TTATGTDB-2024::dieu_49': 1, 'ND-166-2024::dieu_11': 2, 'ND-166-2024::dieu_13': 2, 'ND-166-2024::dieu_22': 1}`.

## Zero-count PDF parts

| PDF part | Train review candidates | Structural status summary | Status |
|---|---:|---|---|
| 08-VBHN-BTC-2023 | 0 | `{'non_article_context': 1, 'protected': 29}` | protected-only |
| LAW-TTATGTDB-2024-P1 | 21 | `{'non_article_context': 1, 'source_group_pending': 48, 'protected': 158, 'train_source_review_candidate': 21}` | source-review-queue-present |
| ND-165-2024 | 0 | `{'non_article_context': 1, 'protected': 683}` | protected-only |
| ND-168-2024 | 0 | `{'non_article_context': 1, 'protected': 1103}` | protected-only |
| ND-218-2026-PART2 | 0 | `{'non_article_context': 1}` | no-substantive-train-candidate-in-current-inventory |
| ND-238-2026 | 0 | `{'non_article_context': 1, 'protected': 133}` | protected-only |
| ND-241-2026 | 0 | `{'non_article_context': 1, 'protected': 221}` | protected-only |
| TT-105-2026-BCA | 0 | `{'non_article_context': 1, 'protected': 33}` | protected-only |
| TT-13-2025-BCA-P1 | 0 | `{'non_article_context': 1, 'protected': 181}` | protected-only |
| TT-14-2025-BXD-PART1 | 0 | `{'non_article_context': 1}` | no-substantive-train-candidate-in-current-inventory |
| TT-155-2025-BTC | 0 | `{'non_article_context': 1, 'split_pending': 35}` | split-pending-only |
| TT-17-2026-BXD-PART1 | 0 | `{'non_article_context': 1}` | no-substantive-train-candidate-in-current-inventory |
| TT-238-2016-TT-BTC | 0 | `{'non_article_context': 1, 'protected': 26}` | protected-only |
| TT-40-2025-BXD | 11 | `{'non_article_context': 1, 'source_group_pending': 5, 'protected': 4, 'train_source_review_candidate': 11}` | source-review-queue-present |
| TT-47-2024-BGTVT | 0 | `{'non_article_context': 1, 'protected': 272}` | protected-only |
| TT-51-2025-BCA | 0 | `{'non_article_context': 1, 'protected': 16}` | protected-only |
| TT-55-2022-TT-BTC | 0 | `{'non_article_context': 1, 'protected': 24}` | protected-only |
| TT-65-2024-BCA | 0 | `{'non_article_context': 1, 'protected': 58}` | protected-only |
| TT-73-2024-BCA | 0 | `{'non_article_context': 1, 'split_pending': 214}` | split-pending-only |
| TT-79-2024-BCA | 0 | `{'non_article_context': 1, 'protected': 349}` | protected-only |

## Gate

The 22 selected queue rows are substantive bodies only; no questions were authored, labeled or admitted by this feasibility calculation. Structural source bodies have no semantic-answer-unit review; a claimed `train` split is not the exact question-level split witness. Appendix/form status, amendment relation scope and source approval remain unassessed for zero-count parts.

The 50-question request cannot be certified from the currently reviewed pool without violating the balance caps or promoting unreviewed structural bodies. Next: author and review the selected source bodies, then expand the source/split review queue for additional instruments. No cap is relaxed.

## Exact existing TRAIN-group check

- Of the 250 substantive structural candidates, **63** are attached to an existing r7 TRAIN relation group and have an exact v4 source-unit admission with no overlap against current TRAIN source units. Under part/instrument/article caps, this gives only **10 source bodies** to review (not questions/admissions); queue: `active-group-source-review-queue.jsonl`.
- The 43 unused authored rows contain 32 single-fact/single-positive drafts; the current caps can select **6** of those. They still require current semantic/source review, negative mining, runtime pair384 and current-controller admission.
- Current r7 group assignment therefore does not support 50 new TRAIN questions. Additional rows need a new pinned source-group/split revision after protected-scope checks; do not reuse 43 drafts by paraphrase or relax caps.
