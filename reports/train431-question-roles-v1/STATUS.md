# TRAIN431 question-role stratification — current status

Date: 2026-11-05  
Taxonomy: `00-taxonomy/` — `PASS_ROLE_TAXONOMY`  
Role artifact: `01-train-validation-labels-v5/` (current; earlier numbered drafts are superseded)  
Verifier: `py -3.12 -m tools.eval.verify_train431_question_roles`

## Result

- Process-role assignment: **PASS** — 431 TRAIN questions / 1,349 pairs, 70 validation questions, 14 immutable exposed-regression rows.
- Validation annotation: **70/70 independently reviewed** for topic, risk, difficulty, style, and diagnostic roles.
- Locked test: the initial role audit kept all 100 questions unopened. A later broad-search incident in this session surfaced one pool item; the original test is no longer blind to this review session (see the integrity correction below).
- Frozen evaluation binding: exact join to 70 validation questions, 3,500 candidates, and 8,500 judgments passed. The v4 learning-curve bundle's different JSONL hash is a representation/build difference; query, facts, candidate order, verdicts, and fact indices match the frozen evaluation.
- Six two-fact cases have no single `SUPPORTS_ALL` passage, but their candidate-pool union covers every required fact. These are multi-passage completeness diagnostics, **not missing-source errors**.
- Operational diagnostic labels are consistent: `multi_fact_completeness` = 12 questions with 2+ required facts; `natural_language_robustness` = all 19 scenario/follow-up/colloquial questions. Original reviewer labels are preserved beside adjudicated labels.
- Optimizer steps: **0**. Provider calls: **0**. Production changes: **0**.
- Verification: focused role/learning-curve tests **15 passed**; existing `train431/train432` regression selection **91 passed, 5,538 deselected**; Python compilation passed.

## Stratification coverage: incomplete but not a training-integrity blocker

The 70-question validation set is too narrow to support the originally proposed topic/risk/diagnostic hard gates:

- Missing topics: `fees_finance`, `road_infrastructure`, `amendment_validity`.
- Thin topics (<5): `registration_plates` 2, `transport_business` 3, `licensing_points_training` 3.
- Missing legal-risk bands: R1 and R4.
- Missing diagnostic slices: `hard_negative_disambiguation`, `table_row_interpretation`, `amendment_temporal`.

The role labels are ready for descriptive slices. Do not interpret absent or thin slices as evidence of model performance, and do not alter this frozen validation set to fill them. The v4 contract/bundle still holds when topic/risk labels are unavailable, but the create-only role-aware v5 derivative now carries the 70 reviewed labels and implements full-validation macro gates plus n>=5 group guards.

## Corrected execution path

Branch A is `READY_FOR_CONTROLLED_TRAINING_WITH_DESCRIPTIVE_SLICES`: role-aware bundle verifier PASS, 15 focused tests PASS, test excluded, optimizer steps 0. Colab GPU preflight has not run. Build all-case topic/risk/diagnostic coverage only in a separately versioned, component-disjoint evaluation v2. The two paths and their independent DONE conditions are frozen in `docs/superpowers/plans/2026-11-05-train431-two-track-resolution.md`.

## Coverage expansion status

- R6 source units and component graph were regenerated with current code; structural counts remain 15,564 units / 947 components, with semantic closure still pending.
- A TRAIN431-aware split proposal now protects all 362 positive-source families in safeTRAIN431 and all known prior evaluation families. Exact TRAIN431 family overlap in proposed validation/test is 0, but this does not certify semantic closure or current locked-test component identity.
- The proposal exposes very small evaluation capacity after protection: 13 validation and 13 test components. This split is not frozen and cannot authorize questions.
- The earlier regex shortlist found 9 fee, 4 registration/plate, 3 licensing, 8 road-infrastructure and 20 amendment/validity components; these remain hypotheses, not adjudicated topic counts.
- Independent source audit finished 44/44: 28 topic proposals were wrong/out of scope; 16 were deemed potentially in-scope, but only 15 pass the combined topic/source-adequacy/focused-TRAIN-overlap checks. The old audit's claim that primary PDFs were unavailable has since been corrected below.
- The old authoring preflight reports a pinned-code hash mismatch in r5. The r6 derivative avoids modifying r5; semantic closure and relation review remain the real gates afterward.

## Current correction — PDF source review (2026-11-05)

The primary PDFs are present in `data/laws/unified37/v1/sources/pdfs/`; a broad `rg --files` scan had skipped ignored files. The immutable old review receipt remains unchanged; this correction is recorded in new derivatives:

- `tools/eval/audit_train431_candidate_pdf_bindings.py` and `reports/train431-question-roles-v1/04-candidate-pdf-binding-audit-v1/`: all 44 candidate PDF hashes and physical-page bounds pass. Text-layer search finds 16 exact normalized quotes, 26 pages have no text layer and need visual inspection, and 2 text-layer pages need passage recheck. This is not itself visual review.
- `reports/train431-question-roles-v1/05-independent-pdf-source-review-v1/`: independent visual review rendered 16 pages for the 15 candidates that passed the prior topic/source/focused-TRAIN-overlap screen. All 15 quoted passages are visible on the pinned pages. The receipt lists topic/diagnostic/locator corrections; it did not review the other 29 candidates.
- This does **not** authorize question or pool creation. The reviewed subset does not establish 9/9 topics, R1–R4, all diagnostic roles, a frozen component-disjoint evaluation split, or reviewed 50-candidate pools. No questions/pools were created. At this snapshot the locked test had not been read; that statement is superseded by the incident below.
- The prior component-split proposal places only **1/15** strict-pass candidates in its proposed validation split and **2/15** in proposed test; the other 12 are in its proposed train bucket. These are not frozen assignments, and the proposal must be redesigned after broader topic/source review. The 15 candidates cover only a subset of the nine topics; after PDF review, one apparent fee row is fund support rather than a fee, and there is no strict-pass licensing-points source candidate. The source-role subset has no R1 examples; an enumerated Article 22 bullet is not a table row.

## Current continuation — all-topic source review (2026-11-05)

The broadened nine-topic discovery packet is in `03-topic-gap-source-review-v4/`; its PDF binding audit is `04-candidate-pdf-binding-audit-v2/`; the independent review and conservative deduplication are in `06-independent-all-topic-source-review-v3/`.

- **85 discovery rows / 80 distinct source units.** Independent reviewers marked 52 row-level PASS and 33 HOLD. Five repeated rows collapse to four duplicate source-unit groups. Two units had conflicting PASS/HOLD or topic judgments; to avoid inflating coverage, duplicates/conflicts stay HOLD. This leaves **49 distinct source candidates**, not questions.
- Corrected source-topic counts: registration 1, inspection 17, fees 6, infrastructure 8, transport 3, traffic safety 12, amendment/validity 2, licensing-points 0, sanctions 0. The set therefore does not meet 9/9 topic coverage or a minimum-five-per-hard-gate slice.
- The independent review caught systematic false positives: unrelated ND-184 criminal/security provisions, generic cross-references, repeated units, and misclassified inspection/traffic/infrastructure items. An apparent table row was an ordinary enumerated item. Row-level reasons and reviewer source/PDF notes are in the review receipt.
- PDF identity/page bounds pass for **85/85** packet rows. PDF text extraction found 44 exact quote matches, 39 pages with no text layer, and 2 text-layer mismatches; independent visual checks are reported by review shard, not presumed for every row. Exact-family overlap checks were zero against the audited TRAIN/historical registries, but are not exhaustive semantic-novelty proof.
- Of the 49 source candidates, 40 distinct components land in the current **unfrozen proposal**: 26 train, 7 validation, 7 test. These assignments cannot be used as a split; the locked-test component identity remains unavailable and the proposal is not frozen.
- The context corpus contains 1,267 exact-table chunks, but these have not been separately source/family/question reviewed for evaluation-v2. R6 also contains 68 `unverified_table_fact` answer units; this review does not admit any table case.
- No questions or 50-candidate pools were created. No provider calls, optimizer steps, or production changes occurred. The v4 source-review work predated the later accidental test-item exposure recorded below.

**Branch B remains HOLD.** Next safe source work is to inspect additional source units from the underfilled structural topics and source-audit exact-table chunks, while retaining protected families. If this still cannot reach all required slices, evaluation-v2 needs more approved source editions before authoring. Current-law/effect closure remains uncertified.


## Supplemental continuation and integrity correction (2026-11-05)

The supplemental 47-row source packet was independently reviewed and recorded at `07-independent-underfilled-source-review-v2/`. It yields **53 strict source candidates total** when combined with the prior 85-row review (49 prior + 4 strict new). One transition source is conditional on narrowing its PDF locator; one row is held because the reviewer detailed table and aggregate PASS count conflict. Row-level decisions are available in the receipt.

Combined source-candidate counts remain insufficient: registration 1, inspection 18, fees 6, road infrastructure 9, transport 4, traffic safety 13, amendment/validity 2, licensing-points 0, sanctions 0. These are source candidates, not evaluation questions. The split is not frozen, so authoring remains unauthorized.

Integrity correction: a broad search command in this session accidentally surfaced one item from the locked test pool. It was not used in source decisions, training, or metrics, and no files were changed. The original test is no longer blind to this review session; do not claim otherwise or use it as an independent blind estimate. See the supplemental receipt for the bounded incident record.


Supplemental receipt correction: `07-independent-underfilled-source-review-v3/` supersedes v2. The reviewer confirmed five PASS in rows 1-16; the aggregate count of four was a typo. With row 16 restored and the transition item citing its visually verified p.19 while source bytes remain unchanged, the total is **55 strict source candidates** (49 prior + 6 new). Updated topic counts: registration 1, inspection 18, fees 6, infrastructure 9, transport 4, traffic safety 14, amendment/validity 3, licensing-points 0, sanctions 0. Still HOLD; no topic minimum or split gate is met.


### Latest source-review correction and next source set (2026-11-05)

`07-independent-underfilled-source-review-v5/` supersedes earlier supplemental receipts. Independent reconciliation confirmed five detailed PASS decisions in rows 1-16; one of them (TT-12-2025-BXD) is nevertheless excluded because its source is marked unapproved overlay/manual review/train-ineligible. The supplemental wave therefore adds **5** strict source-candidate units, for **54** total across the two reviewed packets and **44** distinct components. Row 40 in the earlier packet remains HOLD; its text is on p.40 and its trailing `41` is a page-number artifact, so it needs a corrected boundary before reuse.

A separate semantic phrase-search packet v6 found 25 rows. Independent PDF/source review: 21 out-of-scope, 2 topically plausible ND-166 source passages, 1 TT-19 passage duplicated with TRAIN, and 1 TT-19 unapproved overlay. All 25 PDF hashes/page bounds pass and the pages were visually reviewed, but **new B1 admissions = 0** because ND-166 approval/current-validity metadata is not assessed and TT-19 is explicitly unapproved. Receipt: `08-semantic-topic-source-review-v1/`.

The raw tree contains additional PDFs absent from unified37. Official-source discovery and a prioritized admission sequence are recorded in `09-source-expansion-inventory-v1/STATUS.md`. That inventory is not source admission. TT-35/2024 is repealed by TT-14/2025 effective 2025-09-01; TT-39/2024 was replaced by TT-12/2025 effective 2025-07-01. Preserve source-relative scope and obtain the official successors before using those topics.

**Branch B remains HOLD, not done.** Gaps remain registration 1, sanctions 0, licensing-points 0, amendment/validity 2; no table diagnostic is admitted; split, questions, and 50-candidate pools are not frozen/built. The source-only discovery does not alter Branch A readiness. The original locked test was accidentally exposed to this review session as documented above; do not treat it as blind.
