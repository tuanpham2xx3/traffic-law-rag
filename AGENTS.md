# CURRENT - TRAIN431 controlled learning curve handoff, 2026-11-05

Read `reports/train431-learning-curve-v1/CURRENT.md` first. The only active path is the controlled S150/S300/S431 learning curve using `00-contract-v2` and `01-harness-preflight/bundle-v5`. The separate all-case/source-expansion branch is parked HOLD and must not block or alter this experiment. Luna owns the next execution stage. Do not use bundle-v4, do not reopen question authoring, and do not modify corpus, TRAIN, validation, or production.

Current verifier: `py -3.12 -m tools.eval.verify_train431_learning_curve --bundle reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5 --cpu-fixture reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json`; expected `PASS_ROLE_AWARE_SELECTION_CONTRACT`, 70 role rows, optimizer_steps=0, test_labels_exported=false. Next stage is Colab GPU preflight, followed by exactly six candidates S150/S300/S431 x epoch1/2 and validation-only selection. Locked test remains unopened until `selection.json` is frozen. Stop only at `RETAIN_BASELINE`, `RESEARCH_ONLY`, `PASS_RELEASE_CANDIDATE`, or a concrete external-action blocker such as the user needing to run the prepared Colab notebook. Operational errors are fixed and resumed, not treated as terminal.

# TRAIN432 readiness complete, 2026-11-05

Read `reports/train432-ready-to-train-v1/CURRENT.md` first. Authority: `py -3.12 -m tools.data.train432_readiness_supervisor --json`; current review counts: `py -3.12 -m tools.data.train432_review_progress`. User authorized independent review. Do not make provider calls, optimizer steps or production changes unless a later request authorizes the next phase.

Final readiness receipt is `reports/train432-ready-to-train-v1/15-final-acceptance-v1/STATUS.json`: READY_TO_TRAIN, 7/7. safeTRAIN431=431 questions/1349 pairs. Frozen evaluation=70 validation + 100 locked test, 50 candidates each; strict v4 review=8500/8500, zero uncertain and zero missing facts. Fresh CPU subprocess dry-run passed; Colab GPU not verified. No model training occurred.

Final artifacts: `13-frozen-context-evaluation-v2`, `14-colab-bundle-v2`, `15-final-acceptance-v1`. Current reports and precise caveats are in CURRENT.md and BAO_CAO.md. Historical old05/06 snapshots are not authoritative. Original TRAIN432, Gold, and historical evaluation remain immutable.

17 prior retrieval-evidence misses (16 context omissions + 1 ambiguous soft-topic router miss) are resolved in the frozen evaluation. Context corpus v3 has 13,674 chunks, including 1,267 exact table rows with headers/units. Global current-law/effect closure and broad legal correctness remain uncertified. Readiness is not a quality result. Next phase is the controlled S150/S300/S431 learning curve, validation selection, then one locked-test run; do not start optimizer steps during this readiness continuation.

Next-phase plan: `docs/superpowers/plans/2026-11-05-train431-controlled-learning-curve.md`. It requires a P0 contract and P1 train/metric/test-lock harness before any optimizer run. Terminal states are `RETAIN_BASELINE`, `RESEARCH_ONLY`, or `PASS_RELEASE_CANDIDATE`; test is opened once only after validation selection is frozen.

P0/P1 implementation is complete and role metadata was subsequently reviewed and frozen. The old bundle-v4 gate below is historical; the current immutable package is `reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5/`, governed by `00-contract-v2`. Its verifier passes the role-aware selection contract. No test labels have been opened or exported.

Question-role stratification plan: `docs/superpowers/plans/2026-11-05-train431-question-role-stratification.md`. It defines one immutable `process_role` per question plus separate topic, diagnostic, difficulty and legal-risk axes. Implement T0–T5 and reach `READY_FOR_STRATIFIED_TRAINING` before optimizer steps. Locked-test role metadata must stay sealed and test open count remains zero.

## Earlier data-admission checkpoint (historical)
\n## Earlier data-admission checkpoint (historical)

Active admitted DATA: `reports/train432-missing12-source-relative-v1` ? 432 queries / 1341 pairs, 31/33 instruments. Added 50 questions, 50 positives and 100 independently reviewed zero-fact negatives across all ten missing unprotected instruments. Prior TRAIN382 bytes preserved. Read-only verifier PASS, errors empty; 28 focused tests PASS. Review: `reports/missing12-admitted50-review-v1/review.html`. Final report: `reports/train432-missing12-source-relative-v1/BAO_CAO.md`.

TT11/TT73 remain protected. Independently verified bounded selected-fact residual disposition does not resolve global declarations: 36 retained residual ranges remain nonauthorable. 72 old evaluation families are exposed regression; new evaluation design required before model experimentation. No model trained/promoted/deployed. No provider calls. This checkpoint supersedes earlier zero-admission statements for this batch only.

# Historical checkpoints below

# Latest checkpoint - corrected TRAIN332 and bounded experiment (2026-11-03)

**New bounded draft handoff:** Read `docs/superpowers/plans/2026-11-03-luna-draft50-handoff.md`. Release `reports/all33-luna-draft50-release-v1` verifies READY_FOR_LUNA_DRAFT50: 50 source-bound facts across 13 instruments. TT73 scopes removed; protected instruments remain quarantined. 56 nearest-neighbor receipts are self-review, not exhaustive certification. 31 focused tests pass. Luna generated50 question/answer drafts at `reports/luna-draft50-output-v2/questions.jsonl`; shape/token gate has zero errors. Follow-up runtime audit `reports/luna-draft50-train-readiness-audit-v1/` is HOLD_NOT_TRAIN_READY: 6 exact-quote chunk witnesses need review, 5 require manual alignment, 39 slots have no current runtime instrument, 0/50 reviewed negatives, 0 TRAIN-ready. No source/fact/split/label changes. Do not call draft readiness TRAIN readiness. Global all33 preflight remains STOP, with zero integrity errors. No TRAIN admissions, model run or promotion.

Active corrected dataset: reports/train332-freeze-v1 (332 queries /1041 pairs); final acceptance report: reports/train332-final-acceptance-v1/BAO_CAO.md. Recovery-v4 corrected26 records, all1041 candidate source/split bindings, two appendix positives, old split-branch inconsistencies and the misbound wave8b-026 positive. All queries now have Vietnamese diacritics.33 runtime-mined zero-fact negatives replaced easy negatives after50 candidate reviews;17 were rejected/uncertain. Independent review read all33 admitted replacements; no zero-defect certification for all positives.

Training was actually run locally for2 epochs. Validation MRR1.0 ->0.975; observed regression-test MRR0.972222 ->1.0 on18 evidence cases (30 total cases,10-candidate pools). Final decision RETAIN_CURRENT_BASELINE_VALIDATION_REGRESSION. No production deployment/promotion. Do not report100-percent broad accuracy, or count Recall@10/@20 from10 candidates as informative. Raw experiment hint was superseded by the tested conservative gate; original run retained unchanged.

Coverage remains18/33 represented instruments; all33 are now dispositioned in reports/train33-eligibility-ledger-v4.13 missing core documents are fully Gold-blocked; TT11 has3 quarantine families but remains relation-protected; TT73 relation-protected. Do not bypass these locks to fill quota. Next coverage redesign: docs/superpowers/plans/2026-11-03-train-coverage-v2.md. It is recorded, NOT executed. It requires answer-unit/effect-level groups and a new evaluation split before authoring; any old Gold used for new training becomes exposed regression for that revision. Do not repeat tuning on the current small test.

The original wave9 admission package remains a historical defective snapshot; use the corrected freeze for the completed bounded experiment, not its earlier PASS claim.

# Superseding R26 next50 TRAIN-data admission checkpoint (2026-11-03)

The next50 request is completed as DATA admission in `reports/train382-r26-source-relative-v1/`: 50 new queries,50 positives,100 independently reviewed zero-fact negatives; combined382 queries/1191 pairs. The prior332 queries/1041 pairs are preserved exactly. Read-only verifier: `py -3.12 -m tools.data.verify_all33_r26_train_admission`; expected PASS_SOURCE_RELATIVE_TRAIN_DATA_ADMISSION and errors=[]. Review HTML: `reports/all33-r26-admitted50-review-v1/review.html`.

R24's authoring PASS was insufficient for admission: it omitted five prior semantic aliases. R25/R26 carries all five with exact quote-hash witnesses and quarantines connected protected components. Do not resume admission from R24. Confirmed old fact overlaps were replaced rather than counted as novel facts; the rơ-moóc claim was changed to height-rule criteria. R26 uses separately reviewed extra definitions in frozen TRAIN components. Independent review receipts under `reports/all33-r26-independent-review-v2/`:50 question PASS,100 negative PASS,50 unique negative source units,maxreuse3. No9router calls. Negatives are easy cross-topic, not production hard negatives. Similarity screening plus nearest-neighbor reading is not exhaustive semantic novelty certification. No legal-current/global-all33-coverage claim.

This source-relative dataset revision may be used as training DATA. MODEL experiment remains unauthorized until a new evaluation design is ready: old Gold touched by this revision is exposed regression, not blind test. No model was trained/promoted/deployed. Historical TRAIN332 and historical bounded TRAIN382 experiments remain immutable and distinct from this R26 revision.

# New next50 authored checkpoint (2026-11-03)

`reports/all33-r24-next50-question-draft-v1/` contains 50 new question/answer drafts from r24 slots, 11 instruments, provider calls0. Source hash/offset/quote and PDF hash/page bounds pass; query max47, pair max322/384. `review.html` contains all50 with PDF links. Hashes reverified after generation.

`reports/all33-r24-next50-question-audit-v1/` is HOLD_NOT_TRAIN_READY. Root read150 nearest TRAIN question/fact pairs after similarity screening all332. Five confirmed existing-TRAIN overlaps: 008→amendment-wave-016, 010→s500_0077, 017→wave-b-09, 023→authoring-wave-09, 037→wave-b-10. Do not count these as new facts.45 have no confirmed overlap among nearest three, not exhaustive certification. No reviewed negatives, no new TRAIN admission; active TRAIN remains332/1041. Draft permission does not certify protected semantic aliases or admission. Resolve overlaps through authorized facts, audit runtime positives, review negatives, then run admission verification. Do not promote by flipping flags.

# Latest TRAIN332 audit checkpoint (2026-11-03)

Current package source-relative-question-wave9-train-admission-v2 (332 queries / 1041 pairs) is HOLD_SEMANTIC_AND_CITATION_CORRECTION_REQUIRED. Read reports/train332-quality-audit-v3/DANH_GIA.md and summary.json before training or generating another wave. Earlier admission PASS is not a zero-defect semantic certification.

Confirmed: wave9-019 wrong IDP actor (Phong Canh sat giao thong, not commune staff); wave9-036 and next50-015 appendix facts mislabelled as articles. Fix in a new derivative and rerun source/family/protected-scope/split gates. Corpus representation is 18/33 instruments: 58 queries from 4/18 base instruments, 274 from 14/15 expansion instruments. Fourteen base documents are outside the expansion allocator; TT73 is explicitly protected. Do not force protected documents into TRAIN.

All 332 hashes match their true meaning (274 Markdown file hashes, 58 legacy chunk-text hashes). Do not mistake legacy source_sha256 for a file hash. 460/709 negatives are labelled easy cross-topic; 0 pairs exceed384 tokens. Audit did not retrain a model or mutate the source TRAIN package.

# Next 50 question checkpoint — status after TRAIN admission v2

Source-relative question review: **50/50 PASS**; 50 unique source families; overlap with the 74 earlier authored families: 0. Provider calls: 0; reviewer: Codex `/root`.

The exact P1 core split did not contain the new-source rows (0/50), but the complete `train-split-v2` and its source-relative expansion had exact source/chunk witnesses. These rows were initially quarantined pending labels, then promoted in the separate source-relative admission v2 after exact-source, eligibility, protected-scope, pair384, positive, and negative reviews passed.

## Current source-relative reranker TRAIN package

- New questions admitted: **50**.
- New verified positives: **50**.
- New independently reviewed zero-fact negatives: **100** (two per question).
- Prior train queries preserved: **132**; combined: **182 queries / 591 pairs**.
- Exact source chunk rows promoted: **595** across 50 new families.
- Pair384: 150 new candidates; truncation: 0.
- Gold / heldout / validation / test overlap: **0 / 0 / 0 / 0**.
- V72 active question controller updated: **no**; rows added: **0**.

Admission package: [`source-relative-question-next50-train-admission-v2`](../source-relative-question-next50-train-admission-v2/report.md).

## Limits and next step

Topic coverage remains **6/9** planned buckets, with licensing and transport overrepresented. Do not present this batch as balanced. Negatives are verified cross-question passages, not production-retriever hard negatives. The dataset is admitted; the reranker model has **not** been retrained or promoted. Current-law validity is **not** certified. Next, freeze this data revision and run the controlled train/validation learning-curve experiment without touching locked evaluation data.


## New source-relative 50-question draft checkpoint (2026-11-03)

This is a separate draft wave built from nine pinned source editions; it does not alter the previously admitted 50-query package or the V72 controller.

- Draft packet: `../source-relative-question-wave-v6-question-review-v6/`; review UI: `../source-relative-question-wave-v6-question-review-v6/review.html`.
- 50 distinct family candidates were drafted; 17 out-of-domain/unresolved raw drafts were invalidated and replaced. Full Vietnamese diacritics pass; max query-passage pair is 211/384 tokens.
- Source/runtime transcript exact alignment: 30/50. The other 20 remain blocked; do not admit them based on paraphrase or metadata.
- PDF check: 50 rows reviewed, 48 quote/fact passes, 2 blocked; 49 rendered pages and 7 text-layer rows have hash-pinned evidence under `../source-relative-question-wave-v6-pdf-verification-v2/`. Both manifests verify with zero integrity errors.
- Q016 citation corrected to TT-14-2025-BXD in this derivative. Q017 is blocked pending an OCR/source revision (`thiết kể` vs PDF p.37 `thiết kế`); Q050 is blocked because its fact/quote is from a different provision than the cited passage.
- No negatives, split assignment, or TRAIN admission. New admissions=0; V72 remains 66. All nine source editions remain unapproved and quarantined. Provider calls=0; reviewer Codex.

**Gate: STOP_NOT_MET for source alignment and TRAIN admission.** Next action is a new hash-pinned source/chunk correction for the 20 alignment mismatches and Q017, then rejudge affected rows; Q050 needs a corrected fact/query mapping. Do not train or count this batch as ready-to-train until exact source, label, protected-scope, negative, and split gates pass.

# Superseding Wave7 admission harness checkpoint (2026-11-03)

The stale Wave6 STOP above is historical. Its Q017/Q050 and alignment blockers were corrected in immutable derivatives, and the current admitted package is `reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-question-wave7-train-admission-v2`.

- Independent read-only gate: `py -3.12 -m tools.data.verify_wave7_train_admission`.
- Expected result: 50 new TRAIN queries, 50 positives, 100 independently reviewed zero-fact negatives; combined 232 queries / 741 pairs; Gold/heldout/validation/test overlap all zero.
- The verifier must validate pinned hashes, exact source/quote binding, fact coverage, label consistency, receipts, protected-scope audit and split isolation.
- On any verifier failure: stop and report the exact invariant. Never auto-repair, rewrite, regenerate, loosen a gate, or mutate source/questions/receipts to make the command pass.
- This admission is training-data readiness only. It does not mean a model was trained/promoted, broad accuracy is certified, or current-law validity is certified. Topic coverage is 8/9; `inspection_technical` remains absent.

## Next 50-question request — hard preflight (2026-11-03)

- Do not ask Luna or another author to draft a 50-question TRAIN wave yet. `reports/train33-eligibility-ledger-v4/summary.json` says `new_question_quota=0` under the current locked split, and all33 coverage plan Tasks 2–5 (answer units, relation closure, new split, allocation) are not built.
- Run `py -3.12 -m tools.data.all33_wave_authoring_preflight --count 50` before any authoring. It is read-only and exits nonzero while prerequisites are absent or allocation has fewer than 50 explicit TRAIN slots.
- Current result: `STOP_PREREQUISITES_INCOMPLETE`, 12 required artifacts absent, authorized slots 0. Do not turn the requested count into an allocation, use protected documents, or generate draft questions before the new split is frozen.
- After Tasks 2–5 complete, create only the count and source/unit slots explicitly authorized by allocation. Then review and run the admission gate; failed rows remain quarantined and are not auto-repaired to PASS.

## Superseding all33 implementation checkpoint (2026-11-03)

Read `reports/all33-coverage-v2-r4/STATUS.md` before resuming. Active corrected TRAIN remains `reports/train332-freeze-v1` (332 queries /1041 pairs); Wave7 232 is historical. No new questions/admissions/model training in this implementation. Earlier statements that12 artifacts are missing are superseded.

Built real structural inventory, component proposal, split proposal and slot proposal for37 files/33 instruments:15627 spans;5259 structurally eligible candidates;1013 components;2160 review slots over20 instruments. Independent audit checked all source spans with zero errors. These counts are not semantic atomic-fact coverage or authorized question quota.

Preflight now verifies stage output/input hashes, semantic review flags, split freeze and slot/unit/component witnesses. Current intended result is `STOP_PREREQUISITE_GATE_FAILED`: all artifacts exist, but semantic unit/duplicate review, table-context integration and baseline training lineage are incomplete;0 authorized authoring slots. Do not flip flags or rewrite manifests to open the gate.

Next: review atomic facts and road-law domain; screen existing TRAIN332 fact overlap; close semantic aliases; join verified table contexts; verify prior baseline training families; then freeze the new split and authorize reviewed slots. Proposed slots have not yet been screened against all332 facts.340 relation records lack full binding/localization; affected groups stay quarantined.87 old evaluation families proposed for TRAIN are explicitly exposed regression for the new revision.

Extractor fixes cover mixed plain/Markdown headings, quoted amendment clauses with full lead-ins, and fee schedules/forms after the last Article. Revisions before r4 are historical trials. All build stages refuse output overwrites.

## Active continuation checkpoint — source review and baseline lineage (2026-11-03)

Latest status: `reports/all33-coverage-v2-r5/STATUS.md`. Inventory r5 fixes wrapped references such as `Phụ lục I kèm theo Nghị định này` being mistaken for an appendix heading; r4 is historical.37 files/33 instruments,15564 spans,7827 structural candidates; full source-span audit0 errors. These are not atomic-fact coverage counts.

`reports/all33-source-scope-review-v1/` holds50 source-scope approvals from14 instruments,12 HOLD and8 reserve. Review is self-review, not independent. Three nearest TRAIN facts were read per candidate; do not claim exhaustive semantic dedup against all394 TRAIN facts. No authored questions, authorized slots or new TRAIN admissions. All50 source unit hashes carry unchanged into r5 and remain in proposed TRAIN in `reports/all33-lineage-repaired-split-v2/`.

Recovered actual baseline provenance from `getlink:TRAIN_COLAB/traffic-rag-reranker-v2` using rclone. Exact Drive/local model SHA matches6e40bc...e0052. `reports/all33-baseline-lineage-v1/audit-v2/` verifies historical73 queries/975 pairs (99 positive,876 negative), original bundle and notebook training contract. Protected validation/test are parsed for chunk metadata only; their questions/facts are not exported. Legacy `table::DOC::...` chunks must protect the real DOC, never a pseudo instrument named `table`; unlocated chunks conservatively protect their instrument.

Original r4 proposal had57 evaluation family overlaps with baseline training. Current lineage-repaired split-v2 has0 after conservative repair, plus5 explicitly reviewed shared-fact alias pairs. It is still a proposal: semantic closure is incomplete, split is not frozen, allocation not authorized. Preflight consumes and hashes the downstream receipts, so baseline lineage check now passes while unresolved gates stay closed.

Next: exact scoped fact quotes/parent/actor for reviewed50; remaining semantic aliases and table/form context; denominator/allocation acceptance; freeze split before authoring. Do not flip flags, call50 scopes50 questions, or call the historical73-query model bundle the current332-query dataset.36 focused tests passed; current preflight is STOP_PREREQUISITE_GATE_FAILED with0 authorized slots.

## Superseding missing12 continuation (2026-11-04)

Read `reports/missing12-next50-CURRENT.md` FIRST for current versions. Unified source bundle is nowv2:37 files/33 instruments/15565 exact units. ND238 corrected sourcev2 additionally restores PDFp2 missing amendment item2 heading; mixed-effect itemsv3 rebinds all17 affected scopes to new offsets. Source-read50 foci across10 missing unprotected instruments have250 nearest required-fact records read against TRAIN382, with four source-bound focus refinements; this is NOT exhaustive novelty certification or50 questions. Explicit source/quoted-target locators:33 ordinary+17 amendment foci. `reports/missing12-fact-targets-v1` binds17/17 targets/justified parents. TT105 typed-effects verifier passes21 effects preserving2026/2027 exceptions.17 focused tests passed before final target export. New-wave slots/questions/admissions remain0; active TRAIN382/1191 unchanged and verifierPASS. Next: exact atomic scopes, protected/cross-focus aliases, complete scoped relation dispositions, frozen split/allocation and preflight BEFORE authoring. Do not use the many older reports as the current source bundle.

Latest operative-item checkpoint: `reports/missing12-per-locator-anchors-v1/STATUS.md`. Reviewed22 mixed amendment items,86 locators (79 bound;7 appendix locators outside ledger),20 exact external relation scopes and74/74 per-locator old-phrase matches. ND241 appendixII was missing from the coarse list; now included. ND238 Article19 item12 had an OCR comma where BOTH original PDFs (ND238p13,ND168p73) show semicolon. One-character PDF-confirmed derivative: `reports/missing12-source-corrections-v1/ND-238-2026/`; rejudged items in `reports/missing12-mixed-effect-items-v2/`, original untouched. Ten focused tests pass. This does not close full declarations, certify effect semantics, grant slots or admit questions. TRAIN remains382/1191,new-wave admissions0. Do not erase punctuation or bypass appendix/external/protected obligations.

Read `reports/missing12-circular-target-witnesses-v1/STATUS.md` before resuming the missing-instrument next50 plan. Active admitted DATA is `reports/train382-r26-source-relative-v1`, 382 queries/1191 pairs; its read-only verifier passed again with errors empty. New-wave admissions and authoring slots remain zero. TT65 PDF p4 confirms a missing Article6 clause4 heading; heading-only derivative and re-extracted units: `reports/missing12-source-corrections-v1/TT-65-2024-BCA/`, original untouched. TT105 Article5 corrected scopes are carried into circular witnesses. `py -3.12 -m tools.data.verify_missing12_target_witnesses` verifies 99 exact target ARTICLE witnesses (69 decree,30 circular), errors empty. These are not certified subeffects, authoring slots or questions. Seven circular witnesses touch protected TT73. Four focused tests pass. Remaining: operative subeffect/appendix/external relation closure, fact/novelty review against TRAIN382, protected alias carry, frozen split/allocation, then preflight before authoring. Do not open quota from article witness counts. Root heading corrections are self-reviewed, not independent certification. No model trained/promoted.
