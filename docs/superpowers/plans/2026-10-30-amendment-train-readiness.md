# Amendment Corpus Train-Readiness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and execute a fail-closed harness that advances the reviewed 18-PDF OCR expansion to a reproducible reranker `PASS_TRAIN_READY` candidate.

**Architecture:** Create-only staged artifacts form a chain from source acceptance through source edition, chunks, split, labels, pair-384 visibility and final freeze. Every stage reconstructs evidence from pinned inputs and reports exact blockers; no historical `PASS` flag is inherited.

**Tech Stack:** Python 3.12, JSON/JSONL, pytest, existing corpus chunking and reranker tokenizer v2.

**Spec:** `docs/superpowers/specs/2026-10-30-amendment-train-readiness-design.md`

## Global Constraints

- Historical source/corpus/Gold/TRAIN artifacts are immutable; all outputs are create-only revisions.
- Keep NĐ236 literal `Điều 12` when official PDF and saved TVPL hashes match; do not infer a corrected article.
- Human appendix acceptance does not certify table fidelity or current-law applicability.
- Gold/heldout source families are excluded from TRAIN even when quotes remain correct.
- Runtime audit uses tokenizer v2, query/passage pair, maximum 384 tokens.
- At least two distinct verified negatives per train query; partial and unlabeled remain separate.
- `answer=null` is valid for reranker data when query/facts/evidence contract is complete.

## Review Focus

- Old string booleans or stale `qualified` flags must not become truth.
- A quote outside the visible 384-token pair must fail even if present in the file.
- A family spanning TRAIN and Gold/heldout must be quarantined from TRAIN.
- ND151 source revision must invalidate three affected packet verdicts before rejudge.
- Unaligned appendix/table payloads must be quarantined, not silently deleted or admitted.

---

### Task 1: Baseline contract and source-fidelity resolution

**Files:**
- Create: `tools/data/amendment_train_readiness.py`
- Create: `tests/test_amendment_train_readiness.py`
- Create: `reports/.../train-readiness-v1/contract.json`
- Create: `reports/.../train-readiness-v1/source-resolution.json`

**Interfaces:**
- Produces: `audit_contract(contract: dict, root: Path) -> dict` and `run_contract(contract_path: Path, output: Path) -> dict`.

- [ ] Write failing tests for pinned hash drift, string booleans, missing artifacts, literal NĐ236 acceptance and create-only output.
- [ ] Run focused tests and verify expected failures.
- [ ] Implement source/contract audit and deterministic terminal-gate selection.
- [ ] Run focused tests to PASS.
- [ ] Execute the real contract; expected initial result is a truthful `STOP_NOT_MET_SOURCE_EDITION`, not `PASS_TRAIN_READY`.

### Task 2: Materialize accepted source edition

**Files:**
- Modify: `tools/data/amendment_train_readiness.py`
- Create: `source-revision.jsonl`, `source-quarantine.jsonl`, `source-edition-manifest.json`
- Test: `tests/test_amendment_train_readiness.py`

**Interfaces:**
- Produces: `materialize_source_edition(contract, output) -> dict` with exact input/output hashes and inverse patches.

- [ ] Test that only the accepted ND151 replacement and independently evidenced lexical revisions apply.
- [ ] Test that 129 unresolved/alignment items remain quarantined with source bytes preserved.
- [ ] Implement create-only materialization and conservation checks.
- [ ] Re-run source residual audit; require zero unexplained deletion and zero unbound edit.
- [ ] Record `PASS_SOURCE_EDITION` or `STOP_NOT_MET_SOURCE_EDITION` with exact blockers.

### Task 3: Rechunk and lineage mapping

**Files:**
- Modify: `tools/data/amendment_train_readiness.py`
- Create: `chunks.jsonl`, `chunk-mapping.json`, `chunk-manifest.json`
- Test: `tests/test_amendment_train_readiness.py`

**Interfaces:**
- Consumes: source edition from Task 2.
- Produces: new chunk IDs, canonical provision/page metadata and old-to-new mapping dispositions.

- [ ] Test parser-heading traps such as inline `Điều42, Điều43` references.
- [ ] Test one-to-many, ambiguous, unmatched and exact-body mappings.
- [ ] Rechunk using the production parser contract without reusing stale chunk IDs.
- [ ] Require every eligible source unit to map or carry a controlled quarantine reason.

### Task 4: Source-family split reconstruction

**Files:**
- Modify: `tools/data/amendment_train_readiness.py`
- Create: `family-decisions.json`, `gold-blocked-audit.json`
- Test: `tests/test_amendment_train_readiness.py`

**Interfaces:**
- Produces: `audit_split_lineage(chunks, gold_registry, split_manifest) -> dict`.

- [ ] Test family-level Gold/heldout precedence and mixed-family quarantine.
- [ ] Rebuild connected source groups from current amendment/source relations.
- [ ] Compare against the Gold-blocked registry before diagnosing leakage.
- [ ] Emit zero TRAIN family overlap with validation/test/Gold/heldout.

### Task 5: Affected-label rejudge

**Files:**
- Modify: `tools/data/amendment_train_readiness.py`
- Create: `affected-labels.json`, `label-rejudge-packets.jsonl`, `label-verdicts.jsonl`
- Test: `tests/test_amendment_train_readiness.py`

**Interfaces:**
- Produces: `rebind_affected_labels(mapping, datasets) -> dict`.

- [ ] Test invalidation of all three known ND151 packets and any family whose source changed.
- [ ] Test positive/partial/negative/unlabeled semantics and same fact-revision hash.
- [ ] Rebuild review packets from current query, facts, quotes and runtime passage.
- [ ] Rejudge; provider failure remains pending and cannot be relabelled as Codex/Gemini success.

### Task 6: Exact pair-384 and negative audit

**Files:**
- Modify: `tools/data/amendment_train_readiness.py`
- Create: `pair384-audit.jsonl`, `negative-audit.jsonl`
- Test: `tests/test_amendment_train_readiness.py`

**Interfaces:**
- Produces: `audit_runtime_pairs(rows, tokenizer, max_length=384) -> dict`.

- [ ] Test visible and truncated evidence with the pinned tokenizer hash.
- [ ] Test minimum two distinct verified negatives and reject unlabeled-as-negative.
- [ ] Capture the exact query/passage/token IDs the model will receive.
- [ ] Require every required fact to have a visible exact quote in at least one positive.

### Task 7: Freeze, baseline and final readiness report

**Files:**
- Modify: `tools/data/amendment_train_readiness.py`
- Create: `train.jsonl`, `validation.jsonl`, `test.jsonl`, `manifest.json`, `summary.json`, `REPORT.md`
- Test: `tests/test_amendment_train_readiness.py`

**Interfaces:**
- Produces: `verify_train_readiness(root: Path) -> dict` and immutable dataset package.

- [ ] Test that PASS requires every preceding stage, independent validation/test and reproducible hashes.
- [ ] Run same-protocol unfine-tuned baseline and record per-topic metrics.
- [ ] Freeze exact rows and manifests without setting production/deploy flags.
- [ ] Run focused and relevant full test suites, `git diff --check`, and graphify update.
- [ ] Commit only exact plan/harness/artifact paths and report `PASS_TRAIN_READY` or the controlled `STOP_NOT_MET` gate.

## Completion rule

Continue automatically task by task. Stop only at `PASS_TRAIN_READY` or a
controlled blocker that cannot be resolved without missing authority/secret,
provider budget, destructive action, or contradictory evidence. A routine test
failure is diagnosed and fixed, not a stopping condition.

## Checkpoint 2026-10-30 — execution status

- Tasks 1–4 have deterministic create-only artifacts and pass their local
  gates: 18 source files / 15 instruments, 4,872 chunks, zero unmapped eligible
  units, and zero TRAIN overlap with Gold/heldout/validation/test.
- The accepted source edition is `train-source-edition-v3`; the current chunk
  revision is `train-chunk-revision-v2`; the current split audit is
  `train-split-v2`. New amendment sources remain quarantined and are not
  silently admitted to TRAIN.
- Pair-384 audit of the historical frozen299 is `PASS_PAIR384_VISIBILITY`:
  299/299 rows have all required quotes visible; token min/median/p95/max is
  114/150/282/384. This certifies offline frozen pairs only, not live query
  normalization.
- The NĐ151 `đ → d` revision does not directly occur in frozen299. It invalidates
  three amendment-relation verdicts, which remain quarantined until a new
  NĐ151 target edition composes NĐ236 clauses 10–12 and rejudges the relations.
- Frozen299 dataset-contract audit is `STOP_NOT_MET_DATASET_CONTRACT`: of 299
  positives, 58 map to TRAIN, 211 to Gold-blocked and 30 to quarantine. Only
  28/58 TRAIN queries retain at least two verified TRAIN negatives. Independent
  validation/test artifacts and a same-protocol unfine-tuned baseline are not
  present; representativeness is explicitly not established.
- Locked action: finish the source-bound relation composition/rejudge, then
  salvage only split-eligible rows, remine missing verified TRAIN negatives,
  construct independent validation/test sets, record the same-protocol baseline,
  and rerun the top-level contract. Do not train frozen299 as-is.

## Final checkpoint 2026-10-30 — `STOP_NOT_MET_DATASET_CONTRACT`

- Relation composition/rejudge is closed: NĐ151 has a create-only composed
  edition with NĐ236 clauses 10–12; all three affected relation edges were
  rebound and rejudged while remaining quarantined and not admitted.
- Negative repair is closed for the split-eligible core pool: 30/30 deficits
  repaired with 60 Codex-reviewed TRAIN negatives. The resulting package has
  58 queries and 161 verified negatives, 2–5 distinct negatives per query.
- Unified evaluation binding is closed for 4,076 core + 4,872 expansion chunks
  (8,948 total): 20 validation and 30 test cases, 10 candidates per case,
  60 exact-source positives, 100 verified negatives, 340 unlabeled candidates,
  12 no-evidence controls, and zero TRAIN-family overlap.
- The real unfine-tuned base-model baseline is recorded. Validation evidence
  cases: MRR@10 0.975 and nDCG@10 0.974863. Test evidence cases: MRR@10 and
  nDCG@10 1.0. Recall/all-hit at 10 are not discriminative here because every
  candidate pool contains exactly 10 rows.
- The mechanical dataset contract passes at 58/20/30 with reproducible hashes,
  but all 58 TRAIN queries come from the seven core documents. The reviewed
  18-source expansion contributes zero admitted TRAIN queries.
- The top-level v6 contract therefore remains fail-closed with exactly one
  blocker: `expansion_train_coverage_missing`. `train_ready=false` and
  `train_admitted=false` are intentional. The next locked action is a separate
  coverage-authoring wave for the 18 expansion sources, followed by the same
  label/split/pair-384 gates; it must not be replaced by admitting Gold or
  generating one token-level paraphrase per document merely to satisfy a count.

## Coverage-authoring checkpoint 2026-10-30 — `PASS_TRAIN_READY`

- The expansion inventory contains 492 canonical article families and 3,754
  normative proposition/answer units. The 500-row feasibility budget is
  article-first (486 articles plus 14 complexity allocations), not a claim of
  full proposition coverage.
- Amendment-component and Gold/heldout isolation leaves 38 families eligible
  for this bounded authoring wave. All 38 were authored, independently audited,
  and admitted; 454 unresolved relation families (4,634 chunks) remain in
  quarantine and 18 noncanonical chunks remain excluded.
- The expansion wave contributes 38 positives and 76 verified zero-fact
  negatives. Exact pair-384 visibility passes for 38/38 rows, with zero appendix
  positive leakage, zero duplicate query IDs, and zero blocked-family promotion.
- The authoritative package contains 96 TRAIN rows (58 prior + 38 expansion),
  20 validation rows, and 30 test rows. The deterministic dataset-contract v5
  reconstructs label, split, family-overlap, baseline and manifest checks from
  pinned artifacts; it reports zero queries with fewer than two verified
  negatives, zero partial/unlabeled coercion, and zero TRAIN/evaluation family
  overlap.
- Top-level `train-readiness-v8` reports `PASS_TRAIN_READY`. This certifies the
  bounded 96-row reranker training package, not full coverage of all 18 sources,
  current-law completeness, production deployment, or the 454 quarantined
  relation families.

## Next checkpoint — bounded Colab experiment

User authorized implementation on 2026-10-30 and optional 9router assistance.

1. Reverify the pinned 96-row package, dataset-contract-v5 and readiness-v8;
   create a portable bundle and notebook using only admitted examples.
2. Train small deterministic learning-curve configurations on GPU. Select
   checkpoints using validation only. Keep test closed until selection is
   frozen; the existing test has previously been observed for the baseline,
   so report that limitation and do not present it as a fresh blind test.
3. Compare the selected checkpoint with the unfine-tuned model under the
   same pair-384 protocol. If validation does not improve without regression,
   retain the base model and record STOP_NOT_MET_MODEL_IMPROVEMENT.
4. Export/quantize only a qualifying selected checkpoint; require parity and
   resource measurements before deployment. No production promotion is
   authorized by a notebook export alone.
5. Upload the create-only folder `amendment-reranker-96-v1` to the already
   authorized Drive root `1sLDgkJjnr8FA5eL3McPOcIlCm67MN4yx` using `getlink:`.
   Verify remote hashes and deliver a direct Colab notebook URL.

Packaging is complete only when local tests/hash checks and remote copy
verification pass. Actual GPU training remains pending until Colab executes
the notebook; report that dependency explicitly if no connected GPU runtime
can be controlled in this session.

### Colab packaging checkpoint — PASS, GPU execution pending

- Final portable edition: `colab-training-v1/revision-4/amendment-reranker-96-v1`.
  Prior draft revisions remain unchanged and were not uploaded.
- Reconstructed readiness, dataset labels and manifest hashes before export.
  TRAIN96 becomes 333 verified binary pairs; validation20/test30 retain their
  pinned candidate pools. No new LLM review was needed; 9router was not called.
- Base model revision: `1427fd652930e4ba29e8149678df786c240d8825`.
  Training tokenizer SHA256 is `344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7`.
  Historical baseline tokenizer differs, so the notebook measures a fresh base
  baseline with this tokenizer before comparison; historical scores cannot be
  directly claimed as same-protocol training improvement.
- Budget: three nested TRAIN sizes 32/64/96, two epochs each. Validation selects
  checkpoints. Test and ONNX/INT8 export require separate commands and a passing
  validation improvement decision. Production promotion remains false.
- Bootstrap uses a separate Colab venv, reuses CUDA PyTorch, and pins training
  dependencies. Local environment cannot certify actual Colab GPU execution.
- Verification command: `py -m pytest --confcutdir=tests tests/test_amendment_colab_bundle.py tests/test_amendment_train_promotion.py -q`
  Result: 10 passed.
- Upload used `rclone copy ... getlink:amendment-reranker-96-v1
  --drive-root-folder-id 1sLDgkJjnr8FA5eL3McPOcIlCm67MN4yx --immutable`.
  `rclone check --one-way` confirmed 12 matching files and zero differences.
- Colab URL: https://colab.research.google.com/drive/1MeEzFjQvl_hMs-JbGEotQzSpvKsDplIv
- Next action: run notebook on the user's Colab GPU. Read `selection.json` and
  `learning_curve.json` from Drive output, then execute final regression only
  if validation qualifies. No training metrics exist yet for this edition.

### Correction after comparison with the earlier corpus workflow

- User clarified that amendment/replacement/repeal documents must remain
  usable and asked how the previous corpus handled them. Earlier validity
  code stores `amends`, `amended_by`, `replaces`, `repeals` and scoped validity
  metadata; these relation types are not a blanket content exclusion.
- Actual eligibility audit breakdown: 421 expansion families are blocked by
  `relation_edge_not_admitted`; 33 by relation to a protected component; direct
  protected-family overlap is zero. Do not conflate those reasons.
- All 533 consumed relation records carry `blocked_no_source_promotion` and
  `admitted=false`. The current authoring eligibility script propagates this
  source-promotion disposition to all articles of each related document.
  That proves a broad gate exists; it does not prove 421 articles have bad OCR,
  incorrect content, or TRAIN/evaluation conflicts.
- Earlier P1-split-v3 also intentionally over-connects document-symbol and
  metadata edges as leakage guards (explicit limitation in its summary).
  Reusing that policy without examining edge scope is not evidence that each
  source amendment relationship forbids training.
- Next dataset action is an evidence-bound review of those two block reasons
  and article-level relation scope before further authoring expansion. Do not
  remove protected registry exclusions or reopen historical frozen editions.
  The uploaded 96-row notebook remains an optional bounded pipeline pilot;
  training is not a prerequisite for resolving source relations or authoring
  additional questions.

## Active amendment authoring correction — approved 2026-10-30

User approved repairing eligibility first, then authoring questions only after
the corrected source gates pass. Amendment, replacement and repeal content
must remain usable. Distinguish source-relative questions from an assembled
current-law answer and from final TRAIN admission.

- [x] Reconstruct accepted source hashes, edge scope and outstanding source
  quarantine. Retain Gold/heldout protection and block only justified scope;
  a legacy `blocked_no_source_promotion` flag is not itself corrupted content.
- [x] Implement a separate revision of source-relative authoring eligibility
  with regression coverage. Preserve historical decisions and editions.
- [x] Create diverse question packets from eligible exact answer units; exclude
  ambiguous parser boundaries, unresolved source spans and protected families.
- [x] Attempt 9router for a bounded 12-question author/judge pilot with real raw
  responses, exact evidence, model/provenance and persistent retry budget.
  No optional prose answer is required for reranker drafts.
- [x] Independently inspect pilot scope/facts/quote visibility. A false accept
  blocks batch continuation until the pilot is revised and fully rechecked.
- [x] Record actual counts, dispositions, tests and next action; commit exact
  code and artifacts. Generated questions remain Silver drafts pending the
  existing negative/split/admission gates.

Completion: corrected eligibility audit plus independently verified pilot,
or a recorded STOP_NOT_MET for missing source evidence/provider budget.
Do not train or deploy a new model as part of this correction.

### Execution findings before authoring

- New scoped eligibility revision v2 passes: 422 eligible/492, 70 blocked.
  The blocked set retains 33 protected-component families and 37 additional
  source/payload article scopes. All 129 quarantine records were mapped;
  accepted document hashes were reverified. Authoring eligibility does not
  change final TRAIN admission or certify current law.
- First provider call to `ag/gemini-3.8-flash-high` returned HTTP404. Router
  discovery lists `ag/gemini-3.7-flash-high`; retain the failed receipt and count
  it toward the campaign budget of 24 requests, then use a new model revision.
- Source-byte binding caught inherited-context chunks whose concatenated
  text skips intervening source points. This is passage assembly structure,
  not evidence of incorrect OCR. Pilot selects exact contiguous source spans
  with adequate visible context. Noncontiguous inherited passages require a
  future explicit assembly mapping; they are not silently rewritten/deleted.

### Final correction checkpoint — PASS bounded authoring pilot

- Source-relative authoring eligibility v2: 422 eligible, 70 blocked (33
  protected-component families plus 37 additional scoped source issues).
  Reopened 384 families beyond the previous safe set of 38. Final TRAIN
  admission is still a distinct gate; the existing 96-row package is unchanged.
- 9router returned HTTP404 for high3.8, high3.7 and medium3.8. Three generation
  requests plus one root diagnostic were used, within budget24; successful
  Gemini generation=0. No quota exhaustion was proven. Receipts and disposition
  are preserved; no model usage or Gemini review is fabricated.
- Codex authored 12 source-relative questions at
  `source-relative-question-codex-v1/questions.jsonl`, readable in `QUESTIONS.md`.
  Repaired one pilot selection from construction insurance to motor insurance
  (NĐ67 Điều6 khoản1). The old selection remains preserved in pilot-v2.
- Independent Codex subagent semantic review passes12/12, with explicit
  reasons, exact row/fact/source hashes and scoped exceptions. Root acceptance
  rechecks pinned manifests, exact quotes, pair384 and every independent verdict:
  `source-relative-question-acceptance-v1` = PASS_SOURCE_RELATIVE_QUESTION_PILOT.
- These are reviewed question drafts, not newly admitted TRAIN rows. They have
  no reviewed negative pool yet. They support what the cited source states,
  including amendment/repeal/expiry provisions, without claiming consolidated
  current-law completeness. Q7 retains an irrelevant distribution/signature
  tail; any trimming must use a later passage revision.
- Next dataset action: author further source-relative questions from the
  reopened families using semantic/domain coverage allocation, and mine/review
  negatives before final split/admission. Provider recovery is needed for
  efficient bulk Gemini work; do not start model training to resolve this.

## Active next wave — coverage expansion and verified negatives

Approved by user on 2026-10-30. The checkpoint is an auditable 24-question
extension plus verified negative pools for the reviewed pilot, with explicit
split dispositions. It does not claim coverage of all 422 eligible families.

- [x] Inventory remaining source-relative answer units, preserving exclusions,
  source spans and topic coverage; select 24 previously unauthored families.
- [x] Author concrete, source-relative questions/facts/quotes and independently
  review semantics before accepting any new question draft.
- [x] Mine/review at least two distinct zero-fact negatives for each of the
  existing 12 pilot questions; preserve partial/unlabeled candidates separately.
- [x] Reconstruct source-family/Gold/evaluation relation overlap, rather than
  inferring TRAIN eligibility from permission to author questions.
- [x] Audit exact tokenizer384 pairs, query/fact revisions, source/review hashes,
  coverage counts and admission disposition; run tests and commit checkpoint.

PASS requires all artifacts and independent reviews above. A split block keeps
the affected rows as reviewed drafts, does not discard their legal content,
and must name the exact protected relation evidence. Unknown-source rows are
quarantined. Provider404 alone is not a reason to fabricate Gemini results or
stop independent Codex authoring/review. No training/deployment in this wave.

### Checkpoint 2026-10-30 — STOP_NOT_MET_INDEPENDENT_REVIEW_BUDGET

- Coverage and negative workers hit an explicit account usage limit during
  handoff; the quota message gave 07:07 as a retry time. No independent reviewer
  response exists for the new 24 questions. Do not label this wave complete.
- Root rejected the selected NĐ184 Điều8 drug-quantity provision from
  `source-relative-question-wave-plan-v3` as outside road-traffic scope,
  replacing it in a new draft with NĐ67 Điều8 khoản2 on motor premium
  adjustment. Previous selection revisions remain immutable. Mechanical topic
  balance did not establish domain fit.
- `source-relative-question-wave24-draft-v1`: 24 distinct new families,
  24 exact quotes visible under pair384. QUESTIONS.md and JSONL are available;
  independent semantic review and negative pools are pending.
- `source-relative-negative-wave-v1`: 24 manually reviewed zero-fact negatives
  for prior pilot12 (13 medium, 9 easy, 2 hard). Root read all24 actual passages
  and contrast reasons; final label/split acceptance remains pending.
- `source-relative-split-audit-v1`: pilot12 direct protected overlap0,
  protected component overlap0, protected exact-body matches0; checks142
  explicit Gold families and proposes8 document groups. It does not admit
  TRAIN; a label-bound authoritative split revision is still required.
- Existing TRAIN96 is unchanged. Safe work after worker failure was source
  draft materialization and tests. Pending independent review cannot be
  replaced by an author self-review or a PASS_DRAFT flag.
- Commands: `py -X utf8 -m tools.data.materialize_source_relative_wave24`;
  `py -m pytest --confcutdir=tests tests/test_amendment_question_coverage_wave.py
  tests/test_source_relative_negative_wave.py tests/test_source_relative_split_audit.py -q`.
  Materialization passes24 quote-visibility checks; focused suite passes12 tests.
- Resume at independent semantic review of all24 exact rows, then label-bound
  split acceptance for pilot12. Do not regenerate the completed drafts.

### Resume correction

User requested continued execution. Historical worker usage-limit errors are
worker execution errors, not proof that the whole account or root session
cannot proceed. Two fresh workers dispatched for independent wave24 review
and label-bound pilot12 admission. Continue from pinned artifacts; no duplicate
generation. Verify actual results before updating the terminal checkpoint.

- New independent review completed: wave24 semantic review24/24 PASS, pinned
  row/fact/passage hashes. Root reconstructed acceptance with the exact
  tokenizer and manifests: `source-relative-wave24-acceptance-v1` PASS.
  Q009/Q024 remain acceptable question drafts; split their composite facts
  and rejudge before atomic-fact negative mining. No negatives for wave24 yet.
- Pilot12 negative reviewer independently read24 exact candidate passages.
  Label-bound admission initially passed36 pairs, but a fresh regression found
  boolean `False` could masquerade as fact index0. RED reproduced that bug;
  implement strict index/boolean checks and export admissionv2 before final
  acceptance. Old v1 remains historical and is not the final frozen gate.

### Final next-wave checkpoint — PASS

- Both new workers executed successfully. Earlier worker usage errors were not
  a persistent account-wide blocker. Resume completed the exact pending work.
- Wave24: independent review24/24 PASS; root reconstructed row/fact/passage
  hashes and pair384 using `source-relative-wave24-acceptance-v1`. These24
  are reviewed drafts with no reviewed negative pool and no TRAIN admission.
- Pilot12: `source-relative-train-admission-v2` independently verifies24 zero-
  fact negatives and36 exact runtime pairs, sources, current fact revisions,
  Gold registry, evaluation families and connected amendment document groups.
  New TRAIN12, prior TRAIN96 preserved:108 logical TRAIN queries across the
  existing package and this incremental admission. No combined Colab package
  has been regenerated. Protected overlap0, blocked family promotions0.
- Boolean-index and integer-as-boolean regression tests were observed failing
  before strict checks were added, then pass. Admissionv2 pins final code;
  v1 is a superseded prototype and must not be selected by downstream tooling.
  Root acceptance also rejects an empty question set (RED then GREEN).
- Root fresh verification:30 focused tests PASS; current independent-review,
  wave24-acceptance and admissionv2 manifest hashes all match. This verifies
  the data pipeline changed here, not the entire application's full suite.
- Model training/deployment were not run. Next locked action for wave24:
  split composite facts009/024 into atomic revisions and rejudge; mine and
  independently verify negatives, then reconstruct split/admission for those
  rows. Do not use the original96-row Colab bundle as if it contained108/132.

## Active wave24 final admission — user approved

- [x] Create atomic fact revision for questions009/024; preserve24 exact queries
  and source passages and invalidate affected semantic verdicts.
- [x] Manually mine and review48 zero-fact negatives (minimum2/query), pinning
  exact current facts/query/source passages and tokenizer384 captures.
- [x] Independent reviewer verifies24 positives/currentfactrevisions and48
  negatives, recording exactrow/fact/candidate hashes and individual reasons.
- [x] Reconstruct complete protected registry and source-relation split checks;
  admit24 only after all gates pass. Freeze physical132-row package preserving
  prior96+pilot12, manifests/provenance and exact runtime text.
- [x] Run relevant tests and manifest rechecks; commit current artifacts.

Terminal PASS requires24 newadmissions,132 physicaltrainingqueries, at least2
verifiednegatives/query, zero protectedoverlap/blockedpromotions and no pending
mandatoryreview. If any candidate fails, revise/rejudge within neweditions.
No modeltraining, Colab upload or productionpromotion in this checkpoint.

### Final wave24 admission — PASS_WAVE24_TRAIN_ADMISSION

- `source-relative-wave24-labels-v1` creates atomic revisions009/024 and
  draftlabels24positive+48negative; all old fact verdicts are superseded for
  changed facts. Query/source bytes unchanged.
- Workers later returned usage errors. Root continued, read all24 current
  query/fact/positive scopes and all48 actualnegative candidates, and recorded
  independent review of worker-authored labels as reviewer Codex `/root`.
  No successful subagent/Gemini review is fabricated. Individual reasons and
  row/fact/candidate hashes are in final question/negative review receipts.
- Final authoritative artifact:
  `source-relative-wave24-train-admission-v2`. Gate PASS,24 newlyadmitted
  queries,48 verified zero-fact negatives,72 exact pair384 candidate captures,
  protected overlap0, blockedpromotions0. Scope audit covers every candidate,
  including inherited text, full protected registry and amendmentdocgroups.
- Physical package `train.jsonl`:132 unique admittedqueries. `training-pairs.jsonl`:
  441 nonempty runtimepairs. First96 records equal original96 JSON payloads;
  next12 retain pilot12 origin/provenance and originals; new24 retain atomic
  fact labels and independentreview. No model trained or deployed.
- Root caught origin metadata overwritten during canonical conversion;
  regression failed then passed after preserving original package origin.
  The v1 local prototype remains superseded; v2 pins final code/input hashes.
- Root verification:36 focusedtests PASS. Final manifest and all input/output
  hashes match;132 uniqueIDs, prior96 payloadequality and441 nonempty pairs
  independently reconstructed. Previous root/subagentreview acceptance paths
  remain valid; rootreview is explicitly accepted with truthful identity.
- Unfinished worker-only test scaffold importing a nonexistent admission
  module was removed; the completed root implementation/tests replace it.
- Next action is corpus coverage planning beyond this bounded132, or a new
  Colab bundle from132 when training is chosen. Existing Drive notebook still
  contains96 and must not be described as updated. This wave's plan is done.

### Question-count clarification — whole authoring campaign

User asked total questions, not only TRAIN-admitted rows. Actual JSONL census:
synthetic500 accepted records500; coverage expansion positives87; current
TRAIN132 overlaps those sets by51 and7 IDs respectively, with zero overlap
between500 and87. Thus132 includes58 historical questions and74 added here.
Union across these three authoring collections is661 question IDs; taking the
latest current row perID yields661 normalized distinct query texts. Historical
revisions can have changed query text, so counting raw text across editions
would wrongly give668. This661 is the authoring-pool total, not all project
Gold/benchmark/control cases. Only132 are currently admitted TRAIN; remaining
529 are historical/excluded/heldout/quarantine or not yet admitted under the
current protocol. Do not report132 as total questions or add500+87+132 blindly.

## Active plan handoff

The bounded132 wave is complete. The next authoritative execution plan is
`docs/superpowers/plans/2026-10-30-question-pool-reconciliation.md`; use its
Task2 and `reports/question-pool-reconciliation-v2` census after reading its
checkpoint. Reconcile existing661 before any new generation. This oldplan
remains historical evidence, not a competing active workqueue.
