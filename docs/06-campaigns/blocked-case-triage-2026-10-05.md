# Frozen blocked-case triage — 2026-10-05

Read-only source inspection; no provider calls, regeneration, gate overrides or deployment. Inputs are reused development/regression data, not an unseen legal-accuracy holdout.

## Measurements and authority

- Frozen whole-answer verifier: 69/90 passed, 21 blocked. A block is not proof that its answer is false.
- `legal_candidate_claim_citation_missing`: 21 issue occurrences across **18 cases**, despite actual citations being present in 17 of those cases.
- Other overlapping issue counts: number unsupported 3 cases; polarity unsupported 3; low support 2; no citation 1.
- The separate per-unit policy/canary disposition is not the whole-answer gate. A source-relative proof is not proof of current applicability or complete question coverage.
- Date shadow replay proves one previously blocked original answer (`gqv2_val_039_effective_dates_law_exception`). Legacy gate remains 69/90. Do not silently report 70/90 live.

Inputs: `reports/unit-verification-next-v1/regression90/report.json`, `reports/answer-evidence-v1/candidate/contracts.json`, `reports/answer-evidence-v1/recovery-v1/report.json`, `reports/date-proof-next-v1/report.json`. Source bodies are in `admitted_chunks[].text`, not `body`.

## Exact partition of the 21 blocked cases

| Category | Count | IDs |
| --- | ---: | --- |
| Exam rules, class or score application | 4 | `gqv2_ret_tt65_car_restore_points`; `gqv2_rag_tt65_motorbike_restore_points`; `gqv2_mh_license_points_restore_motorbike`; `gqv2_mh_license_points_restore_car` |
| Effective-date or date-comparison statements | 4 | `gqv2_val_tt79_effective_from_2025`; `gqv2_val_039_effective_dates_law_exception`; `gqv2_val_044_tt47_replacement_date`; `gqv2_val_046_delayed_traffic_rule` |
| Repeal, replacement or transition relations | 6 | `gqv2_new_dev_004_tt79_repeals_tt28_article2`; `gqv2_new_dev_005_old_a1_exchange`; `gqv2_new_dev_017_old_road_law_expiry`; `gqv2_new_dev_021_existing_expressway_transition`; `gqv2_val_030_roads_repeal_exception`; `gqv2_val_047_old_training_transition` |
| Registration procedure | 1 | `gqv2_ret_tt79_registration_recall_procedure` |
| Exclusions, licence validity or retained inspection validity | 3 | `gqv2_new_dev_019_first_inspection_exemption`; `gqv2_val_042_license_expired_or_withdrawn`; `gqv2_val_045_clean_vehicle_inspection_transition` |
| General prohibition plus penalty thresholds | 1 | `gqv2_val_037_alcohol_car_penalty_levels` |
| Legitimate source gap / partial response | 2 | `gqv2_rag_unanswerable_toll_fee_2026`; `gqv2_rag_unanswerable_foreign_license_conversion` |

This is a thematic partition, not independently certified correctness labels. No count of live false refusals can be inferred from these 21 gate results alone. The toll answer explicitly reports no supplied fee evidence; the foreign-licence answer gives supported eligibility but explicitly lacks procedure evidence. Both should be scored under gap/partial behavior, not forced into fully answered status.

## What source inspection establishes, and what it does not

- Registration: TT79 Article17(1)(a) explicitly includes form ĐKX11, online code, documents and appointment; Article26 distinguishes full-online disposal/expiry cases from partial-online/direct procedures. These quoted statements exist, but routing Article17 versus Article26 applicability still needs a scope check.
- A1 fatal question: TT65 Article6(3)(a) explicitly says a score at least21/25 with a wrong fatal answer is not a pass. Class, score and fatal-answer assumptions must bind to the actual query/context; not to an invented scenario.
- First-inspection exclusion: TT47 Article4(3) literally says `không bao gồm: xe đã cải tạo; xe không có trong cơ sở dữ liệu...`. A scoped exclusion is source-backed; globally permitting all negative answer wording is unsafe.
- Inspection transition: TT47 Article34 says issued certificates/stamps `tiếp tục được sử dụng đến khi hết thời hạn hiệu lực`. Concluding that they do not immediately lose validity is a logical negation of the opposite proposition, not evidence-free permission.
- Licence validity: cited Article57(7) says expired/withdrawn licences have no effect; Article56 requires points **and** validity. The answer's prohibition is a conjunction inference, not merely shared negative words.
- TT79 repeal and TT47 replacement: cited sources explicitly identify the affected instrument and provision. A relation proof must bind `repeals/replaces` to the right document/article, not just find both document numbers.
- Query dates20/12/2024 and01/06/2025 are user-origin comparison inputs. Their absence from evidence is not by itself an error. They need parsed, explicit comparison against a verified effective date, not a global numeric exemption.
- Car recovery includes original TT65 and amended TT105 requirements. Both quoted rules exist, but choosing which governs a user today requires validity/amendment timing. Source support alone cannot certify the answer's present legal applicability.
- Old-training response adds `không bắt buộc phải học lại từ đầu`, while the source expressly grants transitional examination/licensing. That extra inference is plausible but not literally asserted; keep unknown unless a separately justified transition-rule proof covers it.
- Alcohol answer combines an Article9 prohibited-act body with penalty sources. The prohibition heading is operative context, distinct from body-text support. Prove heading identity/scope plus threshold/vehicle binding before approval.

Therefore this audit does **not** label the other19 answers all correct, nor declare any unknown inference legally false.

## Best two independent next improvements beyond exam/date

1. **Scoped logical effects.** Parse the exact exclusion, retained-validity or joint-condition rule and its subjects. Render/check only the entailed conclusion. Mutation controls must change vehicle/subject, negate the condition, remove the exception and swap `and/or`. Prioritize first-inspection and retained inspection validity before multi-source licence validity.
2. **Document/provision relation facts.** Extract actor instrument, relation type, target instrument/provision, governing source and start condition. Test reversed actor/target, repeal versus replacement, wrong target article and missing effective date. Start with simple explicit repeal/replacement, not the entire validity timeline.

Neither improvement should special-case Gold IDs, accept arbitrary free prose, equate lexical overlap with legal entailment, or treat AI advisory review as a hard authority. Require obligation-to-proof mapping before adding any whole-answer approvals. Unknown/partial output must retain chat continuity without falsely certifying a complete answer.

## Canary12 after date replay

Original per-unit policy: 8 answered,4 evidence gaps. Gaps are `pack2-n11`, `pack2-n16`, `pack3-n11`, `pack3-n16`.

- `pack2-n11`: explicit A1 time/count/minimum/fatal-rule explanation; typed exam proof candidate.
- `pack2-n16`: 22/25 with wrong fatal answer, A1 carried from trusted turn1; requires contextual assumption verification, not blanket context approval.
- `pack3-n11`: original two-source date statement passes the narrow date proof.
- `pack3-n16`: original citation includes only exceptional date; the comparative baseline requires general-date evidence too. Original remains unknown. A separately recorded citation-completed candidate passes source-relative proof.

The other8 answers being accepted by legacy per-unit checks does not mean the narrow date verifier or this audit independently verified them. Complete question coverage and current validity remain unverified.

## Release lineage and rollback caution

Repository evidence: `reports/final-acceptance/STATUS.md` current checkpoint explicitly supersedes its historical checkpoint. Latest recorded release is `rag-v83-retention-pdf-map-v1`, derived from `rag-v83-license-exam-citation-parity` by an audited overlay changing citation mappings and SQLite retention. `E4/retention-pdf-release-verification-v1.json` records565 unchanged paths and quality candidate not promoted. This audit performed no fresh network observation; coordinator independently checks remote state.

Do not deploy the older dirty local runtime tree wholesale. The preserved old v83 is **not a healthy blind rollback target**: its retention-startup problem can fail against the current database. Rollback must preserve or separately verify the retention fix. No rollback rehearsal or new-release acceptance is claimed here.
