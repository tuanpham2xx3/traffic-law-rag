# Traffic-RAG - Phase 6.6: Context/prompt formatting and evaluator/Gold cleanup

Ngay cap nhat: 2026-06-26.

## 1. Decision

Lam Phase 6.6 truoc, chua sang Phase 7.

Ly do:

- Phase 4 va Phase 5 deu co tin hieu tren subset nhung chua pass full Gold v2 gate, nen chua promote retrieval.
- Phase 6.5 da tach duoc hai nhom viec it rui ro hon va tac dong truc tiep den answer evaluator:
  - `fix_context_formatting_or_prompt`: 11 case.
  - `gold_case_or_evaluator_review`: 7 case.
- Neu chua lam sach lop answer eval, Phase 7 source verification/cache se de bi nhieu false signal noi bo.

Phase 6.6 khong sua retrieval ranking mac dinh, khong promote Phase 4/5, khong sua Gold am tham.

## 2. Inputs

| Artifact | Vai tro |
|---|---|
| `data/laws/eval/research/gold_v2_answer_phase6/responses.jsonl` | Baseline deterministic answer output |
| `data/laws/eval/research/gold_v2_answer_phase6/answer_eval_report.json` | Baseline answer eval |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/triage_report.json` | Phase 6.5 final action evidence |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/context_prompt_candidates.md` | 11 context/prompt candidates |
| `data/laws/eval/research/gold_v2_answer_phase6_triage/evaluator_review.md` | 7 Gold/evaluator review candidates |
| `evals/gold/dev.yaml`, `validation.yaml`, `test.yaml` | Gold v2 canonical |
| `data/laws/chunks/corpus_v1_chunks.jsonl` | Context source |
| `research/answer_generation.py` | Deterministic response generator |
| `research/answer_eval.py` | Answer/citation/refusal evaluator |
| `research/answer_failure_triage.py` | Phase 6.5 rerunnable triage |

## 3. Output targets

Use a new isolated output directory:

`data/laws/eval/research/gold_v2_answer_phase6_6/`

Required artifacts:

| File | Noi dung |
|---|---|
| `context_prompt_audit.md` | Per-case diagnosis for 11 context/prompt candidates |
| `context_prompt_audit.json` | Machine-readable audit decisions |
| `evaluator_gold_review.md` | Per-case review for 7 forbidden-only candidates |
| `evaluator_gold_review.yaml` | Accepted evaluator artifacts or required fixes |
| `responses.jsonl` | Full 120-case regenerated responses after fixes |
| `answer_eval_report.json` | Full answer eval rerun |
| `answer_eval_summary.md` | Summary after Phase 6.6 fixes |
| `answer_eval_cases.csv` | Per-case metrics after fixes |
| `answer_eval_failures.md` | Failures after fixes |
| `triage_rerun/` | Phase 6.5 rerun output after Phase 6.6 |
| `decision.md` | Final Phase 6.6 decision and next step |

## 4. Scope

In scope:

- Audit 11 cases where expected support is already in top-10 or partially in top-10 but deterministic answer still fails.
- Fix context packing, support mapping, answer construction, or citation selection when evidence shows the source is already available.
- Review 7 forbidden-only failures.
- Distinguish real hallucination from token-overlap/negation false positive.
- Add accepted evaluator artifacts only when the answer is substantively correct and the evaluator is over-triggering.
- Rerun answer generation, answer eval, then Phase 6.5 triage.

Out of scope:

- No Phase 7 source verification/cache work.
- No production retriever change.
- No default retrieval promotion.
- No silent Gold edits.
- No sealed-test tuning loop beyond recording the current full Gold v2 result.
- No broad rewrite of chunking or BM25.

## 5. Workstream A - Baseline freeze

Goal: make the starting point reproducible before any cleanup.

Checklist:

- [ ] Confirm `git status --short` and do not overwrite unrelated dirty files.
- [ ] Record baseline counts from `triage_summary.md`: 11 context/prompt, 7 evaluator review, 48 failed cases.
- [ ] Copy or reference baseline command lines in `decision.md`.
- [ ] Confirm output directory is `gold_v2_answer_phase6_6`, not the old Phase 6 directory.
- [ ] Do not edit `evals/gold/*.yaml` in this workstream.

Acceptance:

- A reader can rerun the old baseline and compare it with Phase 6.6.
- No generated baseline artifact is overwritten accidentally.

Commands:

```powershell
git status --short
py -3 -m traffic_eval.answer.generation `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --variant deterministic_context_baseline `
  --out data/laws/eval/research/gold_v2_answer_phase6_6/responses.baseline-check.jsonl
py -3 -m traffic_eval.answer.eval `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --responses data/laws/eval/research/gold_v2_answer_phase6_6/responses.baseline-check.jsonl `
  --out data/laws/eval/research/gold_v2_answer_phase6_6/answer_eval_report.baseline-check.json
```

## 6. Workstream B - Context/prompt formatting cleanup

Goal: fix deterministic failures where the answer layer already has enough support to answer better.

Candidate set:

1. `gqv2_mh_license_points_auto_restore_12_months`
2. `gqv2_mh_motorbike_emission_over_5_years`
3. `gqv2_mh_tt79_transition_special_machinery_registration`
4. `gqv2_new_dev_017_old_road_law_expiry`
5. `gqv2_val_034_old_b1_transition_exchange`
6. `gqv2_val_035_online_registration_vehicle_check`
7. `gqv2_val_037_alcohol_car_penalty_levels`
8. `gqv2_val_039_effective_dates_law_exception`
9. `gqv2_val_040_rental_driver_license_requirements`
10. `gqv2_val_045_clean_vehicle_inspection_transition`
11. `gqv2_val_047_old_training_transition`

Per-case audit checklist:

- [ ] Read Gold case: question, required facts, expected citations, expected docs.
- [ ] Read generated response: answer, citations, refused flag, retrieved top-10.
- [ ] Read retrieved chunks for expected support and adjacent provisions if top-10 contains only partial support.
- [ ] Classify root cause:
  - [ ] `support_mapping_gap`: required fact support is in context but `supported_facts` did not include it.
  - [ ] `citation_selection_gap`: answer fact is present but expected citation was not emitted.
  - [ ] `context_packing_gap`: needed support is in retrieved top-10 but not exposed well enough to generator.
  - [ ] `partial_top10_support`: one expected citation in top-10, another in rank 11..20; keep out of Phase 6.6 unless a local citation policy can handle it safely.
  - [ ] `over_refusal_due_to_fact_mapping`: answerable case refused even though enough context exists.
- [ ] Decide fix type:
  - [ ] update deterministic support matching.
  - [ ] update citation selection.
  - [ ] add context/support metadata to response.
  - [ ] no code fix, reclassify to Phase 4/5 if support is not actually sufficient.
- [ ] Add or update focused tests before broad rerun.
- [ ] Record evidence in `context_prompt_audit.md`.

Implementation checklist:

- [ ] Keep changes local to `research/answer_generation.py`, `research/answer_eval.py`, or tests unless evidence requires otherwise.
- [ ] Preserve citation sanitation: emitted citations must be in retrieved context.
- [ ] Do not make deterministic baseline cite expected citations that were not retrieved.
- [ ] For multi-fact answers, ensure citation selection can include all retrieved expected supports, not only the first support.
- [ ] Avoid weakening evaluator thresholds just to pass context cases.
- [ ] Add regression tests for the exact failure shape, not just happy path.

Acceptance:

- All 11 cases have an audit decision.
- Cases with all required support in top-10 improve or have a documented reason why they cannot be fixed in Phase 6.6.
- No new internal term leak.
- Citation precision does not decrease.

## 7. Workstream C - Evaluator/Gold review cleanup

Goal: separate real forbidden claims from evaluator false positives.

Candidate set:

1. `gqv2_ret_tt79_online_new_vehicle_registration`
2. `gqv2_rag_tt79_online_registration_no_vehicle_check`
3. `gqv2_rag_tt65_car_restore_points`
4. `gqv2_new_dev_004_tt79_repeals_tt28_article2`
5. `gqv2_slot_051`
6. `gqv2_slot_069`
7. `gqv2_slot_070`

Per-case review checklist:

- [ ] Read answer text and triggered forbidden claim text.
- [ ] Check whether answer affirms, denies, scopes, or merely mentions the forbidden claim.
- [ ] Check required fact recall, citation recall, citation precision, and refusal correctness.
- [ ] If answer affirms a forbidden claim, keep as real hallucination and fix generation.
- [ ] If answer denies or corrects the forbidden claim, mark as evaluator false positive.
- [ ] If claim text is too broad or token-overlap based, propose evaluator adjustment.
- [ ] If Gold expected/forbidden fields are wrong, write a review artifact; do not edit Gold silently.

Allowed outcomes:

| Outcome | Meaning | Next action |
|---|---|---|
| `real_forbidden_claim` | Answer substantively asserts forbidden claim | Fix generator/prompt/context |
| `negation_false_positive` | Answer rejects the claim but evaluator flags overlap | Adjust evaluator or accepted artifact |
| `scope_false_positive` | Answer mentions similar tokens under correct scope | Adjust evaluator matching |
| `gold_review_required` | Gold claim/fact is ambiguous or wrong | Write review artifact, require explicit approval |
| `accepted_evaluator_artifact` | Known harmless evaluator artifact for this run | Record in YAML and decision |

Evaluator adjustment checklist:

- [ ] Prefer local negation/scope handling over broad threshold weakening.
- [ ] Add tests for each adjusted matcher.
- [ ] Keep forbidden-claim rate meaningful: real positive cases must still fail.
- [ ] Accepted artifacts must include case id, reason, reviewer, date, and evidence.

Acceptance:

- All 7 cases have one allowed outcome.
- No Gold file is changed unless a separate approved correction artifact exists.
- Evaluator changes reduce false positives without hiding real forbidden claims.

## 8. Workstream D - Rerun and re-triage

Goal: measure actual impact on full Gold v2 before deciding Phase 7 or returning to Phase 4/5.

Commands:

```powershell
py -3 -m traffic_eval.answer.generation `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --variant deterministic_context_baseline `
  --out data/laws/eval/research/gold_v2_answer_phase6_6/responses.jsonl

py -3 -m traffic_eval.answer.eval `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --responses data/laws/eval/research/gold_v2_answer_phase6_6/responses.jsonl `
  --out data/laws/eval/research/gold_v2_answer_phase6_6/answer_eval_report.json

py -3 -m traffic_eval.answer.failure_triage `
  --gold evals/gold/dev.yaml evals/gold/validation.yaml evals/gold/test.yaml `
  --report data/laws/eval/research/gold_v2_answer_phase6_6/answer_eval_report.json `
  --chunks data/laws/chunks/corpus_v1_chunks.jsonl `
  --out-dir data/laws/eval/research/gold_v2_answer_phase6_6/triage_rerun `
  --top-k 10 `
  --rank-depth 50

py -3 -m pytest tests/test_answer_generation.py tests/test_answer_failure_triage.py tests/test_gold_v2.py -q
py -3 -m pytest -q
```

Rerun checklist:

- [ ] 120 responses generated.
- [ ] Missing responses = 0.
- [ ] `fix_context_formatting_or_prompt` count decreases or each remaining case has documented reason.
- [ ] `gold_case_or_evaluator_review` count decreases or accepted artifacts are documented.
- [ ] Forbidden claim rate does not hide real hallucinations.
- [ ] Citation precision does not regress.
- [ ] Full tests pass.
- [ ] Write `decision.md`.

## 9. Gates

| Gate | Pass condition |
|---|---|
| G1 baseline safety | Old Phase 6/6.5 artifacts remain reproducible |
| G2 context audit complete | 11/11 cases have root cause and evidence |
| G3 evaluator review complete | 7/7 cases have allowed outcome |
| G4 no silent Gold edits | Any Gold change has explicit review artifact |
| G5 full rerun clean | `answer_generation`, `answer_eval`, and `answer_failure_triage` rerun on 120 cases |
| G6 no precision regression | Citation precision and real forbidden detection do not regress |
| G7 tests pass | Focused tests and full pytest pass |

Phase 6.6 is complete only if all gates pass or blocked items are explicitly moved to Phase 4/5/Gold-review backlog.

## 10. Decision rules after Phase 6.6

Go to Phase 7 only if:

- The 11 context/prompt cases are fixed or reclassified with evidence.
- The 7 evaluator/Gold cases are fixed, accepted, or moved to approved review backlog.
- Phase 6.5 rerun has no unexplained answer-eval internal failures.
- Remaining failures are clearly Phase 4, Phase 5, retrieval/query gap, or approved Gold/evaluator review.

Return to Phase 4 if:

- Expected support is repeatedly rank 11..50 and answer quality is blocked by rank depth.

Return to Phase 5 if:

- Failures require cross-reference, validity, temporal, repeal/replacement, or multi-document support.

Stay in Phase 6 if:

- Expected support is in top-10 but answer/citation/refusal still fails.

## 11. Tracking board

| ID | Work item | Owner | Status | Evidence |
|---|---|---|---|---|
| P6.6-01 | Freeze baseline and create output directory | Codex | Todo | `responses.baseline-check.jsonl`, baseline eval |
| P6.6-02 | Audit 11 context/prompt candidates | Codex | Todo | `context_prompt_audit.md/json` |
| P6.6-03 | Implement context/support/citation fixes | Codex | Todo | code + tests |
| P6.6-04 | Review 7 evaluator/Gold candidates | Codex | Todo | `evaluator_gold_review.md/yaml` |
| P6.6-05 | Implement evaluator false-positive fixes or accepted artifacts | Codex | Todo | tests + review artifact |
| P6.6-06 | Rerun answer generation/eval full 120 | Codex | Todo | `answer_eval_report.json` |
| P6.6-07 | Rerun Phase 6.5 triage | Codex | Todo | `triage_rerun/` |
| P6.6-08 | Write decision note | Codex | Todo | `decision.md` |
| P6.6-09 | Decide Phase 7 readiness | Tuan/Codex | Todo | final gate table |

## 12. Do-not-miss checklist

- [ ] Do not edit sealed Gold silently.
- [ ] Do not overwrite Phase 6 or Phase 6.5 baseline outputs.
- [ ] Do not promote retrieval based on subset improvement.
- [ ] Do not weaken forbidden-claim evaluator globally without tests.
- [ ] Do not count negated forbidden claims as hallucination if the answer clearly rejects them.
- [ ] Do not cite chunks outside retrieved context.
- [ ] Do not leave accepted evaluator artifacts undocumented.
- [ ] Do not move to Phase 7 until Phase 6.5 is rerun after cleanup.

