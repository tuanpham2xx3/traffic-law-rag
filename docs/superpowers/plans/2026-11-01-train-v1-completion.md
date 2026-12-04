# TRAIN v1 Completion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hoàn thiện luồng từ 120 body fast-lane đã review đến dataset reranker, model candidate và benchmark cuối có thể tái lập.

**Architecture:** Luồng gồm các stage bất biến, mỗi stage xuất derivative kèm manifest và gate receipt. Controller chỉ chuyển stage khi verifier của stage hiện tại PASS; khi fail, nó quay về đúng nhánh sửa lỗi và không làm downstream.

**Tech Stack:** Python 3, JSON/JSONL, pytest, tokenizer pair-384, Sentence Transformers/CrossEncoder, ONNX Runtime, Git.

**Spec:** `docs/superpowers/specs/2026-11-01-train-v1-completion-design.md`

## Global Constraints

- Bắt đầu từ commit `bc10532b`; không sửa artifact lịch sử.
- Mọi revision mới phải pin hash input/output và có verifier chỉ đọc.
- Không gọi 9Router/provider cho việc adjudication còn lại; reviewer ghi đúng là Luna hoặc Codex theo người thực hiện.
- `split=train` không thay thế `train_admitted=true`.
- Gold/heldout/protected không được đi vào TRAIN ở bất kỳ vai trò nào.
- Validation dùng chọn model; test khóa tới đánh giá cuối.
- Pair runtime dùng tokenizer hiện hành với giới hạn 384 token.
- Chưa PASS dataset gate thì không train; chưa PASS parity thì không benchmark model ONNX.

## Review Focus

- Text giống nhưng `content_hash` khác: rebind đúng revision, không sửa OCR và không ghi đè hash cũ.
- Family không trùng Gold nhưng component có quan hệ Gold: phải quarantine cả component theo registry hiện hành.
- Candidate hỗ trợ một phần required facts: giữ `partial`, không ép thành positive/negative.
- Positive nằm ngoài cửa sổ 384 token: không được tính là visible positive.
- Test/heldout bị dùng trong mining hoặc threshold tuning: verifier phải fail closed.

## Existing implementation references

- Rebind pattern: `tools/data/amendment_eval_rebind.py` and `tests/test_amendment_eval_rebind.py`.
- Admission guard: `tools/data/question_pool_admission_guard.py`; extend by revision, do not weaken its fail-closed checks.
- Existing training pattern: `reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/colab-training-v1/`.
- Runtime ONNX adapter: `traffic_rag/runtime/onnx_reranker.py`; parity must use its real tokenizer/input contract.
- Existing retrieval reporters under `tools/eval/` should be reused where their metric definitions match; new wrappers must preserve raw per-query output.

---

### Task 1: Rebind source identity revision

**Files:**
- Create: `tools/data/question_pool_train_v1_rebind.py`
- Create: `tests/test_question_pool_train_v1_rebind.py`
- Create: `reports/question-pool-train-v1-rebind-v1/`

**Interfaces:**
- Consumes: fast-lane controller/receipts, pinned source inventory, current base chunks.
- Produces: `rebind-v1.jsonl`, `rebind-summary.json`, `manifest.json` and `verify_rebind.py`.

- [x] Write failing tests for exact body/hash match, 77 text-equal hash changes, missing chunk, text drift and duplicate chunk ID.
- [x] Implement a read-only join keyed by `source_unit_id + body_sha256 + chunk_id`; preserve old and new hash in every rebind row.
- [x] Classify each row as `exact_current`, `hash_revision_required`, or a specific blocked state; never auto-fix source text.
- [x] Verify all 120 bodies resolve: 43 exact + 77 hash revisions, 0 text drift, 0 missing chunks.
- [x] No text drift exists; materialized the new hash-pinned derivative. TRAIN admission remains 0.
- [x] Commit the source rebind revision.

Task 1 receipt (2026-11-01): `pytest tests/test_question_pool_train_v1_rebind.py -q` → 7 passed. Rebind gate `PASS_SOURCE_REBIND`; read-only verifier `PASS_REBIND_VERIFY`; report `reports/question-pool-train-v1-rebind-v1/`; provider calls 0. Rebind rows SHA-256 `9e968861a6dcb6cfaa49b7755458877913b6d3d2782c94e39b232c7ea2d9d402`.

### Task 2: Reconcile source groups, Gold and split admission

**Files:**
- Create: `tools/data/question_pool_train_v1_split.py`
- Create: `tests/test_question_pool_train_v1_split.py`
- Create: `reports/question-pool-train-v1-split-v1/`

**Interfaces:**
- Consumes: Task 1 rebind, current split decisions, component registry, V72 controller, Gold/heldout/protected registries.
- Produces: `component-registry.json`, `split-decisions.json`, `protected-scope-audit.json`, manifest and verifier.

- [x] Write failing tests for direct Gold family, Gold-related component, missing Gold witness, stale split, absent `train_admitted`, missing split row, invalid admission type, and clean component.
- [x] Build components from the pinned current amendment/source-relation closure; do not infer cross-document independence from missing split rows or inherit an older quarantine reason without witnesses. Completed in split-v4.
- [x] Audit all 16 candidate families against exact Gold family, chunk and currently mapped component scope.
- [x] Admit only source-supported rows whose component is clear, whose source group is fixed, and whose current row/hash matches Task 1. Split-v4 admits 113 source units; one repealed article and six source-review-blocked bodies are explicitly excluded.
- [x] Split-v3 promoted no rows; split-v4 creates a new source-group/admission derivative and does not reuse historical question labels or change historical family identities.
- [x] Historical split-v3 emitted `STOP_NOT_MET_PROTECTED_SCOPE`; split-v4 supersedes that gate with `PASS_SPLIT_ADMISSION` after exact closure and source-by-source disposition.
- [x] Commit the split audit revision (the STOP result is committed; it is not a training dataset).

Task 2 receipt (2026-11-01): `py -3.12 -m pytest tests/test_question_pool_train_v1_rebind.py tests/test_question_pool_train_v1_split.py -q` → 17 passed. Read-only verifier: `PASS_SPLIT_VERIFY`; source split gate: `STOP_NOT_MET_PROTECTED_SCOPE`. Audit: 120 bodies / 16 families / 8 current components; 114 source-reviewed, 6 blocked; current rows 116 quarantine + 4 `split=train` but `train_admitted=false`; admitted 0. Direct Gold family overlap 0 and mapped component overlap 0. The current split has no exact rows for 78 unique Gold chunks (105 references). Follow-up checked the pinned base corpus: all 78 chunks exist there, across ND-165-2024 (37), ND-168-2024 (24), ND-241-2026 (9), and TT-13-2025-BCA-P1 (8); those four Gold documents currently have no mapped components in the wave split. This is a mapping/closure gap, not evidence of Gold leakage. The source-block ledger intersects 10 candidate families / 84 bodies / 40 rows; this was an earlier overbroad interpretation later corrected. Provider calls 0. **Historical locked action, superseded by split-v4:** build and hash-pin exact document/article relation closure for candidate and Gold documents, then rerun admission.

Task 2 audit correction (2026-11-01): The v1 receipt above is historical and its phrase “source/scope quarantine union covers 16 families / 120 bodies” was an incorrect interpretation: it counted V72 historical question dispositions as if they were source-family holds. The immutable v1 artifact remains untouched. In split-v3, V72 `quarantined_source` / `quarantined_scope` are reported as historical question metadata only. The 78 Gold chunks are present in the pinned base corpus and all 78 map to a matching canonical family/article; 0 family mappings are missing. The separate missing-index count remains 78 unique chunks / 105 references and is not presented as missing Gold identity mapping. Candidate-to-Gold overlap is 0 in the conservative exact/lexical graph, which is not complete legal relation closure and does not admit TRAIN. Current source-block ledger remains a real unresolved exclusion for 10 candidate families / 84 bodies / 40 rows. Current split state is still 116 quarantine + 4 `train` without admission; 6 source bodies remain review-blocked; 0 admitted. New artifacts: `reports/question-pool-train-v1-relation-map-v2/` (`PASS_FAMILY_MAP_ONLY`) and `reports/question-pool-train-v1-split-v3/` (integrity verifier PASS, admission gate `STOP_NOT_MET_PROTECTED_SCOPE`). Regression suite: `py -3.12 -m pytest tests/test_question_pool_train_v1_rebind.py tests/test_question_pool_train_v1_split.py tests/test_question_pool_train_v1_relation_map.py -q` → 24 passed. Provider calls 0; actual reviewer Codex. **Current locked action:** produce complete hash-pinned document/article relation closure for candidate and Gold sources; reconcile the 10 source-block families against current admission evidence; resolve the 6 blocked source reviews; create a new split revision and rejudge affected rows. Task 3 authoring, label mining and training remain gated until `PASS_SPLIT_ADMISSION`. The earlier “map 78 chunks” action is superseded; the mapping is complete at family level.

Task 2 v4 receipt (2026-11-01): The immutable v3 STOP remains historical. New revision `reports/question-pool-train-v1-split-v4/` closes the pinned prior family graph, exact/lexical edges and explicit same-document/cross-document article references; it does not use broad `implements_laws` metadata. Gold and protected families are mapped from V72 and the pinned prior relation registry. Current source-block rows are retained as historical question-level pending records and not reused as source-family holds. Result: `PASS_SPLIT_ADMISSION`, 113 admitted source units across 5 source groups, 1 unit excluded because Law 118/2025/QH15 repeals Road Law Article 83 effective 2026-07-01, 6 units explicitly excluded as blocked/non-answer units, unresolved 0, Gold overlap 0, historical validation/test conflict 0. Legal validity is not certified. Verifier: `py -3.12 tools/data/question_pool_train_v1_split_v4.py --verify` → `PASS_SPLIT_VERIFY`; tests include split-v4 and pass. Provider calls 0; reviewer Codex `/root`.

### Task 3: Author and verify question pool

**Files:**
- Create: `tools/data/question_pool_train_v1_author.py`
- Create: `tests/test_question_pool_train_v1_author.py`
- Create: `reports/question-pool-train-v1-questions-v3/`

**Interfaces:**
- Consumes: Task 2 admitted answer units only.
- Produces: question records with query, facts/quotes, positive/partial candidates, source/page/version, style/topic and provenance.

- [x] Write regression tests for missing subject, broader fact than quote, incomplete list question, unresolved cross-reference and duplicate paraphrase.
- [x] Generate source-grounded questions from admitted answer units; excluded/blocked units create no question.
- [x] Process questions in review parts of at most 25 canonical questions, with immutable manifests.
- [x] Count admitted units, raw questions, deduplicated questions, passed questions and dropped questions rather than assuming one question per unit.
- [x] Keep paraphrases out of canonical question coverage; incomplete statutory enumerations fail closed.
- [x] Validate each required fact against an exact quote in its positive passage and bind source/page/hash metadata.
- [x] Deduplicate normalized query and canonical intent; topic labels are semantic categories, not document IDs.
- [x] Produce coverage by source unit, proposition/family, topic and style; do not report document-count balance as semantic coverage.
- [x] Gate branch: verified source-grounded question pool emitted `PASS_QUESTION_POOL`.
- [x] Commit the verified question pool.

Task 3 receipt (2026-11-01): `reports/question-pool-train-v1-questions-v3/` contains 93 distinct source-grounded questions covering all 113 admitted source units, with 113 positive chunks and 11 complete multi-point enumerations grouped only after exact point-set checks. Parts: 25/25/25/18 questions. 0 unmapped units, 0 rejected questions, 0 duplicate canonical intents, 0 missing exact quotes. Each record carries source unit/chunk, family/group, page, document symbol, source content hash and reviewer/provider provenance. Questions are authored by Codex `/root`; provider calls 0. These are question records, **not yet train pairs**: negative/partial mining and tokenizer-384 visibility remain pending; no validation/test split has been created. `py -3.12 tools/data/question_pool_train_v1_author.py --verify` → `PASS_QUESTION_POOL_VERIFY`; Task 2 verifier → `PASS_SPLIT_VERIFY`; focused test suite (rebind, split v1/v4, relation map, author) → 40 passed. Task 4 must not split these five source groups across validation/test: all five carry historical `train` lineage. Next action is to mine/adjudicate labels for TRAIN questions and separately locate/admit source groups with independent lineage for validation/test before freezing any dataset or training.

### Task 4: Mine labels and freeze dataset

**Files:**
- Create: `tools/data/question_pool_train_v1_dataset.py`
- Create: `tests/test_question_pool_train_v1_dataset.py`
- Create: `reports/question-pool-train-v1-dataset-v1/`

**Interfaces:**
- Consumes: Task 3 questions, admitted corpus chunks and protected registries.
- Produces: immutable `train.jsonl`, `validation.jsonl`, `test.jsonl`, pair audit, split audit and manifest.

- [x] Write failing tests for answer-bearing negative, partial-as-negative, unknown candidate, group leakage, Gold leakage, duplicate pair and >384-token evidence.
- [x] Mine candidates independently for each query; label all visible answer-bearing passages positive/partial before accepting negatives; unlisted candidates remain unlabeled.
- [x] Require at least 2 verified negatives per draft question; report 4–6 as target, not a fabricated guarantee.
- [x] Split by locked source group/component so related laws and amendments cannot cross TRAIN/validation/test.
- [x] Verify exact tokenizer pair length ≤384 and evidence visibility.
- [x] Freeze validation/test reference before model selection; pin every source, fact, label and split hash; keep test contents sealed.
- [x] Gate branch: PASS goes to baseline; insufficient labels returns affected questions to mining; lineage/leakage returns to Task 2.
- [x] Commit dataset v1 and the hash-bound semantic candidate audit.

### Task 5: Record retrieval/reranker baseline and learning curve

**Files:**
- Create: `tools/eval/question_pool_train_v1_baseline.py`
- Create: `tests/test_question_pool_train_v1_baseline.py`
- Create: `reports/question-pool-train-v1-baseline-v1/`

**Interfaces:**
- Consumes: frozen Task 4 dataset and current production retriever/reranker.
- Produces: candidate retrieval, conditional reranking and end-to-end metrics reported separately.

- [x] Write failing tests that count retrieval miss separately from reranker miss and reject test-set tuning.
- [x] Run baseline on TRAIN diagnostic and validation; keep test sealed.
- [x] Report Recall@10/@20, MRR@10, nDCG@10, all-hit, latency p50/p95 and sampled peak RSS with denominators.
- [x] Run learning-curve slices 25/50/75/100% as a diagnostic; selection is blocked because initialization and validation independence are not valid for candidate selection.
- [x] Lock model-selection metric and minimum improvement before training; store raw per-query output.
- [x] Commit baseline and training decision receipt (this checkpoint commit; model-training decision remains gated on candidate audit and learning curve).

Task 4 receipt (2026-11-01): Dataset v1 verifier → `PASS_DATASET_ARTIFACT_INTEGRITY_AND_VALIDATION`; 93 questions, 82 binary pair-ready questions, 246 train pairs (82 positive + 164 verified negative), 11 partial-only questions quarantined from binary TRAIN, 31 partial pairs retained separately. Two negative adjudications exist for each of the 93 draft questions (186 total); only negatives paired with 82 full-positive questions enter `train.jsonl`. Pair audit: 299 rows, max 265 tokens, 0 over 384. Frozen source-relative validation has 17 cases; sealed Gold test reference SHA-256 `67ce3570dcb94333944e7c74e6c4d611e84ad79c40f5cca4c12a0dd6e0001ad4` remains unopened; no independent test source group is admitted in this wave. This is not legal-validity certification.

Top-50 semantic candidate audit v3 covers all 93 authored questions with 205 persisted dispositions (86 positive, 68 partial, 51 unlabeled); unlisted candidates remain unlabeled, never negative. Reconciliation verifier → `PASS_RECONCILIATION_VERIFY`: 158 decisions point to exact verified TRAIN-admitted source units, 39 are not exact admitted units, 8 are protected-family candidates. Under the existing exact-quote + source-admission + 384-token contract, 81 top-50 candidate pairs qualify as binary positives across 81 questions; 31 partial pairs across 11 questions remain separate; 42 semantic-vs-exact label mismatches are not promoted. `train_v1_0069` has a real BM25 top-50 miss. Original pair-ready count remains 82/93 because authored positives are pinned in the immutable dataset; the candidate-pool hit is 81/82, not 82/82. `py -3.12 -m pytest -q tests/test_question_pool_train_v1_candidate_semantic_audit.py tests/test_question_pool_train_v1_baseline.py tests/test_question_pool_train_v1_dataset.py` → 30 passed. Validation and dataset verifiers pass; provider calls 0; no Gold/test contents opened. Artifacts: `reports/question-pool-train-v1-candidate-semantic-audit-v3/`; read-only verifier: `tools/data/verify_question_pool_train_v1_candidate_semantic_audit.py`.

### Task 6: Train and select the reranker

**Files:**
- Create: `notebooks/train_reranker_v1.ipynb` or revise the existing pinned Colab notebook.
- Create: `reports/question-pool-train-v1-model-v1/`

**Interfaces:**
- Consumes: Task 4 TRAIN/validation and Task 5 selection contract.
- Produces: checkpoints, training log, validation metrics, selected checkpoint and model manifest.

- [ ] Run environment preflight and save package/GPU versions.
- [ ] Train on TRAIN only; use validation only for checkpoint and threshold selection.
- [ ] Compare against baseline using the locked metric and per-query deltas.
- [ ] Gate branch: improvement without material regression selects candidate; otherwise emit `REJECT_MODEL_CANDIDATE` and keep production model.
- [ ] Export tokenizer and model with exact hashes; keep oversized weights outside Git when repository policy requires it.

### Task 7: Export ONNX/INT8 and verify parity

**Files:**
- Create: `tools/eval/verify_reranker_onnx_parity.py`
- Create: `tests/test_reranker_onnx_parity.py`
- Create: `reports/question-pool-train-v1-onnx-v1/`

**Interfaces:**
- Consumes: Task 6 selected model and frozen parity sample.
- Produces: ONNX/INT8 artifact, score/ranking parity, CPU latency/RAM report and manifest.

- [ ] Write failing tests for wrong input names, tokenizer mismatch, score drift, ranking inversion and missing manifest hash.
- [ ] Export using the model architecture’s supported task; do not infer task name from an old notebook.
- [ ] Compare PyTorch, ONNX FP32 and INT8 on identical query-passage pairs.
- [ ] Gate branch: parity and CPU thresholds PASS proceeds; otherwise fix export/quantization or reject candidate without touching production.
- [ ] Commit exporter, verifier and reports.

### Task 8: Final validation, open test once, and release decision

**Files:**
- Create: `tools/eval/question_pool_train_v1_final.py`
- Create: `tests/test_question_pool_train_v1_final.py`
- Create: `reports/question-pool-train-v1-final-v1/`

**Interfaces:**
- Consumes: Task 4 frozen test, Task 5 baseline and Task 7 deployable candidate.
- Produces: final metrics, regression list, release/rollback manifest and decision.

- [ ] Write failing tests that prevent repeated test opening, missing denominator and metric mixing.
- [ ] Freeze selected model/threshold, then open test exactly once.
- [ ] Report candidate versus baseline for retrieval, reranking and end-to-end metrics separately, plus latency and RAM.
- [ ] Run regression slices for multi-fact, numeric, subject/vehicle, amendment and natural-language cases.
- [ ] Gate branch: quality PASS emits `RELEASE_CANDIDATE`; quality fail emits `REJECT_MODEL_CANDIDATE`; resource-only fail preserves artifact and recommends a larger runtime.
- [ ] Create rollback instructions and a final manifest pinning all stage manifests.
- [ ] Commit final decision and reports.

## Controller rules for Luna

1. Resume from the first unchecked task and record each command, artifact, metric and gate in the plan ledger.
2. Never execute a downstream task when its consumed gate is not PASS.
3. Routine test failures trigger diagnose → regression test → fix → rerun; they are not stop conditions.
4. Stop only at `RELEASE_CANDIDATE`, `REJECT_MODEL_CANDIDATE`, or a named `STOP_NOT_MET_*` whose required evidence cannot be produced from the repository.
5. After each task, commit only scoped files. Leave unrelated dirty files untouched.
6. Final report must state exact counts and denominators; “100% reviewed” must never be presented as “100% train-ready”.
7. For Task 3, finish and record each part (maximum 25 distinct canonical questions) before starting the next; the number of parts is determined by the post-admission, post-dedup count, not estimated from the 125 answer-unit checkpoint.

## Done condition

The plan is done when Task 8 emits a verified release/reject decision and the
full manifest chain passes, or when a named STOP gate records the exact missing
evidence and next locked action. A partial review, smoke test or intermediate
checkpoint is not completion.


Task 4 preflight (2026-11-01): local tokenizer audit of all 113 authored positive query/passage pairs found 0 missing exact required-fact quotes and 0 pairs above 384 tokens (max 265). This only clears positive visibility; no negative labels or train admission are inferred. Relation inventory has 12 family-level frozen-validation components and 18 family-level frozen-test components with nonempty corpus passages and no direct Gold member; these are candidates for a separate holdout source review, not admitted evaluation questions yet. Current five training source groups remain train-only. Provider calls 0. Next action: create a read-only, hash-pinned source/group candidate audit for those heldout components, then mine/adjudicate TRAIN negatives without changing historical split assignments.


Task 4 existing TRAIN base reconciliation (2026-11-01): correction to the earlier ?0 train-ready questions? wording. The V72 controller has 66 active TRAIN decisions. All 66 current rows were reconciled by proof SHA, canonical row digest, `current_split=train`, `train_admitted=true`, and the five proof checks (labels, pair384, protected split, semantic, source); 0 reconciliation errors. They contain 66 positive and 132 independently reviewed negative pairs, exactly 2 negatives/query. The pinned V72 pair audit has 198/198 rows within the 384-token limit (max 331) using tokenizer SHA `344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7`. This is the existing active TRAIN base, not the 93 new questions authored in Task 3. The new 93 are still not pair-labeled. V72?s 96 required facts remain separately subject to the coverage-ledger limitation recorded in AGENTS.md (92 supported, 2 revision-pending, 2 ledger-missing); do not erase that limitation or describe the full 66 as legal-validity-certified. Provider calls 0.


## 2026-11-01 checkpoint ? pair eligibility and baseline

**Decision:** the new 93-question set has **82/93 (88.17%) pair-ready under the current dataset gate**: 82 source-positive pairs plus 164 reviewed cross-scope negatives (two per question), 246 pairs total. The remaining 11 have partial evidence only. This is not 82 fully audited/admitted TRAIN questions: the top-50 candidate pool is not fully adjudicated, overlay candidate split admission is unverified, and one query has no full positive in top-50. Keep these counts separate from V72's 66 active TRAIN questions / 198 pairs; do not sum as deduplicated membership.

**Verification:** `py -3.12 -m pytest -q tests/test_question_pool_train_v1_baseline.py tests/test_question_pool_train_v1_dataset.py` ? 20 passed. Dataset verifier ? `PASS_DATASET_ARTIFACT_INTEGRITY_AND_VALIDATION` (93 questions, 82 pair-ready, 246 pairs, manifest `49dba40e4f99f4549c2a187764a0bd93bff5168d9113e2573305daafec7771b9`). Validation verifier ? `PASS_VALIDATION_SOURCE_REBIND_TEST_REMAINS_SEALED` (17 queries; Gold test unopened).

**Baseline (legacy regression only, not independent for model selection):** the 17-case source-relative set using local reranker v2 (model SHA `6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`; tokenizer SHA `344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7`): BM25 Recall@10 15/17 (88.24%), Recall@20 17/17, MRR@10 0.72255, nDCG@10 0.72197. Conditional reranking/end-to-end top-10: 17/17, MRR@10 0.95588, nDCG@10 0.94696; no fallback or top-k regression. End-to-end latency p50 828 ms / p95 4,715 ms; sampled process peak RSS 642.10 MB (25 ms sampling). This is a small validation baseline for the local artifact; Daytona/production hash is unverified and these metrics do not certify legal validity or generalization.

**TRAIN-only diagnostic (not selection evidence):** 82 pair-ready queries on the same local artifact: candidate Recall@10 76/82 (92.68%), @20 80/82 (97.56%), @50 81/82 (98.78%); reranked top-10 76/82 (92.68%), MRR@10 0.74341, nDCG@10 0.78789. One full-positive retrieval miss at @50. Do not use this diagnostic to claim validation quality.

**Artifacts:** `reports/question-pool-train-v1-candidate-semantic-audit-v2/` contains a 23-decision Codex overlay over 22 questions (6 positive, 12 partial, 5 negative); it is a selected-candidate derivative, not a complete top-50 adjudication and is not integrated into immutable dataset v1. `reports/question-pool-train-v1-baseline-v1/` stores baseline per-query output, summaries, selection contract, and a separate hash-pinned TRAIN diagnostic. Provider calls: 0.

**Historical next action (superseded by the checkpoint below):** finish top-50 semantic adjudication for all 93 questions, verify candidate split admission, repair retrieval misses, then train. The later lineage audit showed this alone would still use a validation set exposed to old-v2 training, so it is not sufficient for model selection. Keep old artifacts immutable; Gold/test stays sealed.


## 2026-11-01 checkpoint ? validation independence and ONNX quantization

**Decision: NOT_READY_FOR_MODEL_SELECTION.** The prior 17-case validation is not independent relative to model-v2: 12/17 query strings overlap old-v2 TRAIN, 2/17 overlap old-v2 validation, and all 17 relevant chunks were present in the old-v2 TRAIN candidate pools (5 also appeared in old validation). Keep this set only for regression/engineering checks. Do not use the 17-case scores or learning curve to select a candidate. The source-family-clean pilot audit found 11 candidate questions over only three legal article families; 8 are exact-family fresh but in a group whose relation closure touches old-exposed Articles 76/79, and only 3 are strict relation-component fresh. This is directional only, not a sufficient selection set. No Gold/test content was opened.

**Learning-curve disposition:** `reports/question-pool-train-v1-learning-curve-v2/` is a diagnostic run initialized from the generic Hugging Face base model, not the verified v2 fine-tuned checkpoint; it also used the legacy-exposed 17-case set. Its low scores cannot reject the current model or prove new TRAIN helps. It produced no selected candidate. Provider calls 0.

**Parity finding:** the v2 FP32 ONNX matches checkpoint-183 `model.safetensors` within `1e-5` on 850 identical runtime-tokenizer candidate pairs (max absolute logit delta `9.5367e-6`; mean `2.0323e-6`). Existing INT8 changes scores/ranks; on the legacy 17-case set, hit@10 is 17/17 for both, while MRR@10/nDCG@10 are FP32 `0.92157/0.91766` and existing INT8 `0.91373/0.90704`; exact top-10 ordering is 0/17. A per-channel INT8 experiment (temp artifact only, hash `41f02a421e43192a330516b103c201662bfb22d3356f4a8805a0f14246a4f5e8`) retained the same first-relevant rank for 17/17 legacy cases and same aggregate metrics as FP32, but exact top-10 ordering still differed 0/17. This is a quantization engineering result only; it does not validate model quality or authorize promotion. Full diagnostic: `reports/question-pool-train-v1-v2-parity-diagnostic-v3/`; integrity check `PASS_PARITY_DIAGNOSTIC_VERIFY`; test unopened; provider calls 0.

**Next locked action:** create a sufficiently broad independent validation set from source groups and relation components not exposed to old model-v2 TRAIN/validation; source-review, question/fact/positive/negative adjudicate and hash-pin it. Keep all selected source groups atomic and preserve Gold/test barriers. Expand beyond the 3-family pilot before model selection. Then rerun baseline and learning curve initialized from the verified fine-tuned checkpoint. Keep current production unchanged until independent validation and final acceptance pass.


## 2026-11-01 checkpoint ? independent validation source universe

**Decision: candidate universe gate passes; validation cases are not yet created or admitted.** Reconstructed the model-v2 TRAIN/validation exposure from the old bundle train and validation files only, then closed family identities over the pinned source-relation graph and the split-v4 protected registries. Verified 508 corpus article families and 1,450 relation edges. The disjoint family disposition is: 399 intersect old-v2 train/validation relation components; 36 are Gold-protected; 11 overlap prior validation/test; 2 overlap active current TRAIN; 60 remain structurally fresh across 59 relation components. Of the 60, 57 have a source chunk at least 120 characters and 36 at least 250 characters. This is a source-candidate inventory only: domain/source review, question authoring, evidence labels, candidate-pool evaluation and split admission remain 0. Do not describe these 60 as validation questions or proven domain coverage.

**Artifact:** `reports/question-pool-train-v1-independent-validation-universe-v1/`; gate `PASS_CANDIDATE_UNIVERSE_ONLY`; verifier passed exact source/input/output hash checks. The 60 candidate families span 10 canonical document IDs, but domain eligibility still requires review. No old model-v2 test JSONL or Gold test content opened; provider calls 0.

**Locked target:** create at least 40 source-relative validation questions, each from a distinct relation component, across at least 8 confirmed in-domain documents; prefer 50 if every case passes source and semantic review. Each case must pin the query, required facts, exact visible quote, positive chunk, source/page/hash and fixed top-50 candidate pool. Any unresolved fact or disputed source family stays out. Compare candidate models with paired bootstrap confidence intervals; if 40 cases or 8 in-domain documents cannot be reached, emit `STOP_NOT_MET_INDEPENDENT_VALIDATION_SIZE` and do not select a model. The evaluation remains source-relative and is not legal-validity certification.

**Next locked action:** review all 60 candidate excerpts for domain, exact-source quality, useful answer content, amendment/repeal scope and relation-component atomicity; select the clean in-domain subset; author and verify the independent cases; freeze their hash and retrieval candidate pools before baseline/learning-curve runs.

## 2026-11-01 checkpoint — independent validation40 trial completed

**Requested trial completed:** 40 direct single-intent questions, 40 distinct relation components, 8 canonical documents. Current edition is `reports/question-pool-train-v1-independent-validation40-v2/`; version1 is retained and superseded. Read-only independent Codex review found case04 asked for all handover conditions while the fact only addressed completion/acceptance. V2 narrows that query to the acceptance requirement, preserving the original source and prior edition. Other39 had no identified query/fact mismatch in that review.

**Verified gates:** `PASS_INDEPENDENT_VALIDATION_CASESET` and `PASS_INDEPENDENT_VALIDATION40_PREFLIGHT`. Recomputed the pinned relation closure and checked old-v2 train/validation all-candidate exposure, protected Gold families, prior evaluation groups and current TRAIN components. All40 quotes are in the actual runtime passages, max pair149/384 tokens; top50 pools contain2,000 pinned candidate identities. Unknown alternative passages remain unlabeled. Source-relative evaluation only; no whole-PDF recertification, current-law validity claim or new TRAIN promotion. Test/Gold question contents unopened; provider calls0.

**Commands:** `py -3.12 -m tools.data.build_independent_validation40`; `py -3.12 -m tools.eval.question_pool_train_v1_baseline --validation reports/question-pool-train-v1-independent-validation40-v2/validation.jsonl --output-dir reports/question-pool-train-v1-independent-validation40-baseline-v2 --reranker-k 50 --max-latency-ms 60000`; `py -3.12 -m tools.eval.verify_independent_validation40`. Runtime uses existing local INT8 SHA `6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`, tokenizer SHA `344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7`, CPU2 threads, batch4, rerank50 to top10. This is a local fixed-pool evaluation, not a new live deployment benchmark.

**Result:** BM25 hit@10/@20/@50 all40/40, MRR@10 `0.8741667`, nDCG@10 `0.9046693`; current reranker hit@10 `40/40`, MRR@10 `0.975`, nDCG@10 `0.9815465`; 38 first-positive ranks1, two ranks2 (case06 and case37). Zero fallbacks. P50/P95 total latency `2081.83/3445.61ms`, sampled peak process RSS `657.36MB`. Paired bootstrap10,000 resamples, seed20261101: reranking-minus-BM25 MRR delta `0.1008333`, CI95 `[0.0416667,0.1708333]`; nDCG delta `0.0768771`, CI95 `[0.0321896,0.1297930]`. These compare retrieval with the existing reranker, not two trained models.

**Scope limitation:** deliberately simple questions, with32/40 from the two laws; the set meets the agreed minimum independent-source gate but is not a representative all-domain or multi-turn benchmark. Its high score cannot establish that prior hard-case failures were fixed.

**Ruling — controlled improvement-branch stop:** baseline nDCG `0.9815465` plus the already locked absolute improvement target `0.02` requires `1.0015465`, above metric maximum1. Added feasibility checking and emit `STOP_NOT_MET_VALIDATION_HEADROOM`; do not lower the target after seeing the baseline. Case authoring/preflight is PASS, model-improvement selection is stopped, no candidate trained or promoted. Preserve this edition as an independent easy-regression anchor. Cost if this ruling is wrong: an improvement experiment is deferred; existing model and data remain recoverable. Training on these40 validation cases is prohibited.

**Verification:** focused suite `py -3.12 -m pytest tests/test_question_pool_train_v1_independent_validation.py tests/test_question_pool_train_v1_baseline.py tests/test_question_pool_train_v1_dataset.py -q` →36 passed. Observed RED→GREEN regression coverage for missing/corrupt citation/document/component/scope binding, boolean provider count and unreachable selection target. Artifacts: case edition, baseline and separate preflight receipts named above. `review.html` in the v2 case edition presents all40 questions, facts and exact source text.

**Next locked action:** retain current model; do not start a model-selection training run against the unreachable +0.02 target. Any later improvement experiment needs a prospectively designed harder evaluation protocol and feasible selection target frozen before candidate scores. The current user-requested simple40 trial ends at this evidenced `STOP_NOT_MET_VALIDATION_HEADROOM`; the remaining original train/release tasks are not claimed complete. Separately, resolve exact question/fact lineage for the existing TRAIN subset before any training bundle is certified; do not assume four ledger issues mean four invalid questions.

**Document-count correction (user clarification, 2026-11-01):** the full two-collection inventory is37 Markdown files /33 canonical documents: base `GP-corpus-clean-v2/data/laws/workspace_v2/documents/normative` has19 files/18 documents; expansion `reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-source-edition-v3/documents` has18 files/15 documents. Count canonical identity by removing base `-P1/-P2` and expansion `-PART<number>` suffixes; no cross-collection duplicates found. The earlier19 count covered the old base corpus only. Inventory presence does not establish expansion ingestion into runtime, whole-source approval or TRAIN admission. The validation40 trial and its baseline used the old19-ID base corpus, not the entire37-file source inventory; future coverage planning must name both collections explicitly.

**Relation-status clarification (2026-11-01):** amendment artifacts exist for the expansion: `integrated-v10/summary.json` records533 extracted relation rows (adds35/amends188/repeals73/replaces237),433 verified-scope rows and100 discovery-blocked; this historical aggregate is not full current-law acceptance. Its timeline contains provision/source/date evidence for some events. Later `source-relative-authoring-eligibility-v2/summary.json` explicitly allows source-relative authoring scope (422 eligible,70 blocked), while `current_law_certified=false` and `train_admitted=false`. The separate1450-edge source-relation split closure includes explicit citations and lexical/source-group links; do not report all of them as verified legal amendments. Runtime has temporal-validity code, but this inspection did not verify a complete37-file law-effect graph ingested into live runtime. The validation40 benchmark used base19 only. Preserve user-approved literal source references and do not revive historical NĐ236 internal-conflict flags as OCR errors or automatic whole-source exclusions.

## 2026-11-02 checkpoint — source-relative next50 follow-on v5

**Result: PASS_SOURCE_RELATIVE_NEXT50_TRAIN_ADMISSION.** Added 50 new source-relative questions, 50 exact-source positives, and 100 verified zero-fact negatives (two per query). The prior package had 182 queries/591 pairs; the new derived package has 232 queries/741 pairs. This is a reranker TRAIN-data admission only, not model training, promotion, current-law certification, or an update to the active V72 question controller (66 active rows remain; 0 added here).

**Question/source gates:** v4's 7-fact row `next50-086` violated the shared 1–4 fact contract. V5 groups its complete answer into 4 facts without changing the query's four requested aspects; independent review is 50/50 PASS. All 50 questions have distinct source families and exact source/split witnesses. Pair384 truncations: 0; Gold, heldout, validation, and test overlaps: 0 each. The batch touches all 9 topic buckets but is uneven (licensing/transport dominate); do not call it corpus-balanced or representative.

**Negative receipt correction:** the carried v4 negative explanations had corrupted `?` characters in 178 per-fact reasons across 98 pairs. Those old explanations/verdicts were preserved but not used. The intermediate `source-relative-question-next50-followon-negative-review-agent-v5-combined-v1/` is marked `INVALIDATED_DO_NOT_USE_FOR_LABEL_ADMISSION`; its PASS booleans were not used. Fresh receipts rejudged all 100 pairs/186 fact decisions against the exact v5 query, facts, candidate passage, source hash, split witness, and tokenizer. All 100 are zero-support, with no partials or replacements; reasons have 0 malformed `?`/replacement-character markers. The two #086 candidates also pass. A v5 delta had one explanation attached to the wrong fact index; a Codex derivative corrected that explanation while retaining the original receipt. Negatives are easy cross-question passages, not hard negatives mined from production retrieval.

**Verified artifact:** `reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-question-next50-followon-train-admission-v2/`; manifest verification has 0 errors. Supporting receipts: v5 draft, combined question review, and `source-relative-question-next50-followon-negative-review-agent-v5-rejudged-combined-v2/`. Admission harness regression tests: 3 passed; tests include the max-4 facts contract and target-query negative token counting. Provider calls: 0.

**Next boundary:** this requested50-question batch is admitted. Do not start model training from this checkpoint alone. Before another batch or training run, reconcile proposition/topic coverage and the independent validation/test protocol; keep Gold/heldout sealed and report this package separately from active V72 membership.


## 2026-11-02 topic lineage correction

Read-only audit found all 58 missing top-level topics still present in positive.topic and the frozen source. Legacy counts: traffic_rules36, road_infrastructure15, fees5, inspection2. train-package-v1 serialization omitted topic/style from the outer row; subsequent merges retained this shape. Topic completeness was not an admission gate and topic_counts summarized new rows only. Earlier claim that these58 were not classified is withdrawn. No labels/data modified. Keep legacy taxonomy until an explicit reviewed mapping derivative reconciles it with the current taxonomy. Evidence: source-relative-question-topic-lineage-audit-v1.json beside the admission packages. Provider calls0.


## 2026-11-02 topic restoration complete

Metadata-only derivative source-relative-question-train232-topics-v1 restores58 missing outer topics from positive.topic. Reviewed58 legacy query intents; preserved original labels in topic_original and per-row provenance. Existing174 topics retained except insurance alias. Legacy traffic_rules was too broad and included licensing, procedures and administration; explicit ID-level intent mapping avoids blindly merging it. Result232 rows,0 missing topics,10 buckets. Training-pairs bytes identical, source/labels/splits unchanged; provider calls0. This does not recertify semantic taxonomy for all232. Manifest verification0 errors. Next use this derivative for distribution; any comprehensive rebalance requires consistent review of all232, not just restored58.


## 2026-11-02 checkpoint — restore Vietnamese query diacritics

Created `reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-question-train232-query-diacritics-v2/` from the immutable topic-restoration package. Audited all232 queries: restored accents in8 fully unaccented items and normalized `ko` to `không` in3 more;221 already accented queries remain text-identical. Also updated all232 review HTML headings.

The derived package has232 questions and741 pairs (232 positive,509 negative). Query strings are synchronized across question rows, positive/negative candidate metadata and training pairs; all509 negative query hashes were rebound. The pinned tokenizer was rerun for every pair: all fit384 tokens with full passage visibility. Facts, passages, labels, source identities, topics and split decisions remain unchanged. The manifest has0 hash errors. Provider calls0; reviewer Codex. This is data preparation only: no model was trained or promoted and no current-law certification is implied.

Reusable command: `py -3 tools/data/restore_train232_query_diacritics_v1.py`. It refuses to overwrite a revision and checks the parent package, correction scope, tokenizer hash, query/candidate synchronization, evidence visibility and pair limit before writing.


## 2026-11-02 checkpoint ? next50 coverage reconciliation and wave v6 source gate

**Coverage reconciliation:** the 232-row current source-relative package has 333 required facts. All 333 quotes are exact in their pinned positive passages. Of the 267 facts whose canonical family is in the 486-article coverage inventory, 257 resolve to a unique deepest answer-unit ID and 10 remain ambiguous; 66 additional facts belong to 58 rows outside that inventory and are excluded from its denominator. This is a bounded inventory result, not a whole-corpus legal coverage claim. The inventory has 174/486 article families represented (35.8%) and 312 uncovered. Exact topic counts and mapping are pinned in `source-relative-question-train232-proposition-coverage-v1/`.

**Topic audit:** a metadata-only derivative reviewed all 232 labels: 49 clear reclassification candidates, 11 legacy `traffic_rules` labels mapped (5 infrastructure, 6 other), 6 boundary-sensitive crosswalks retained by query intent, and 166 retained. The derivative preserves question/evidence/split/label bytes. New topic counts: fees33, infrastructure31, inspection6, licensing31, other17, procedures43, sanctions1, state27, transport29, validity14. No source or legal-validity certification changed.

**Wave v6 allocation:** generated `source-relative-question-wave-v6-50/` with 50 distinct uncovered article-family source packets, one per family. Topic allocation follows uncovered inventory gaps: fees2, infrastructure8, licensing6, other6, procedures4, state9, transport3, validity12. The uncovered inventory has no new eligible inspection family; sanctions candidates are not present in the accepted-source authoring eligibility pool, so neither category is forced into this wave. Parent manifests and accepted source file hashes were verified; the pinned tokenizer placeholder-pair gate is <=384. `ND-67-2023::dieu_7` was excluded because the chunk and family-component admission witnesses conflict.

**Admission boundary:** all selected source families are currently quarantine (`new_source_requires_labeling`, `train_admitted=false`). This is an authoring packet only, not 50 questions, not TRAIN admission, and not an update to the active V72 controller (66 rows). Next steps: author and source-review 50 questions/facts; construct/review two exact zero-fact negatives per question; verify query+passage token visibility and exact current source/group witnesses; create a new split/admission revision only after protected-scope audit. Do not mark any row TRAIN from eligibility or historical batch booleans alone. Provider calls0.

**Evaluation boundary:** Validation40 remains simple and no independent Test40 has been admitted. Authoring this wave does not clear model-selection or model-training gates. Keep Gold/heldout/test sealed; build a hard, source-group-disjoint evaluation set and freeze its protocol before selecting a model. Current action is question authoring only.

**Artifacts:** coverage verifier `py -3.12 tools/data/verify_train232_proposition_coverage_v1.py` -> `PASS_TRAIN232_PROPOSITION_COVERAGE_VERIFY`; topic audit manifest `89aef186d2469c4facfe8543d31c949e0a3c74ca77c5f980cb2cbfcd339b25a1`; wave v6 source-packet builder `tools/data/build_source_relative_question_wave_v6_50.py`; wave summary gate `PASS_50_UNIQUE_UNCOVERED_SOURCE_PACKETS; QUESTION_AND_SPLIT_ADMISSION_PENDING`. Provider calls0.


## 2026-11-03 checkpoint ? wave v6 next 50 question drafts and PDF audit

Current derivative: `reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-question-wave-v6-question-review-v6/`. It contains 50 unique source-family question candidates, 50 question review rows, a single HTML page, exact source/split/hash witnesses, and the 17 out-of-domain/unresolved original drafts invalidated with 17 replacements. All 50 queries were checked for full Vietnamese diacritics. The largest query-passage pair is 211/384 tokens. Provider calls: 0.

**PDF audit:** all 50 question rows were compared to the exact source PDF pages; 49 unique scanned pages were rendered and hash-pinned, plus 7 source rows were checked via trustworthy PDF text layer. Receipt: `source-relative-question-wave-v6-pdf-verification-v2/`. Result: 48 PDF quote/fact passes, 2 blocked. `wave6-train-016` had a wrong TT citation in its first draft; this derivative corrects it to TT-14-2025-BXD. `wave6-train-017` remains blocked because the OCR passage says `thi?t k?` while PDF p.37 says `thi?t k?`. `wave6-train-050` remains blocked because its required quote/fact is from another provision and is unsupported by its cited passage.

**Source alignment gate:** only 30/50 facts/quotes match both the current runtime passage and pinned Markdown transcript; 20 remain blocked for source/passage alignment despite PDF review. All nine source Markdown editions remain unapproved, with `manual_review_required=true`, `image_confirmed=false`, and `train_eligible=false`. Thus this is a question-candidate batch, not 50 source-valid or TRAIN-ready questions. All families remain quarantine; TRAIN admissions=0; active V72 stays at 66; no negative labels, split promotion, training, or current-law certification was added. Manifest verification reports 0 hash errors.

**Next locked action:** reconcile the 20 passage/transcript mismatches against their hash-pinned PDF pages in a new source/chunk revision, correct the two PDF-blocked rows with exact evidence, then rejudge the affected questions. Only after that build two exact zero-fact negatives per question and run protected-scope/exact split admission gates. Do not use this batch for training before those gates pass.
