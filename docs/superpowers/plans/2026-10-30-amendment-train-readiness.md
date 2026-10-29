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
