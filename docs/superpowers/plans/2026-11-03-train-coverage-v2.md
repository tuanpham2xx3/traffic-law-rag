# All-33 Legal Corpus Coverage v2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Account for all 33 legal instruments and build a leakage-safe, duplicate-adjusted question dataset whose coverage is measured at legal answer-unit level rather than by raw question count.

**Architecture:** Treat `data/laws/unified37/v1` as the immutable 37-file/33-instrument source universe. Extract answer units, close amendment/duplicate relations into indivisible components, freeze a new component split before authoring, then allocate and admit questions only from assigned units. Keep TRAIN332 and old Gold immutable; where equivalent facts enter new TRAIN, old Gold becomes exposed regression rather than blind evaluation.

**Tech Stack:** Python 3.12, JSON/JSONL, pytest, unified37 source/relation/table ledgers, SHA-256 manifests, current reranker training harness.

**Spec:** `reports/train332-quality-audit-v3/DANH_GIA.md`, `reports/train33-eligibility-ledger-v4/instrument-ledger.json`, `reports/train332-final-acceptance-v1/BAO_CAO.md`, and this plan's coverage contract.

## Global Constraints

**Bounded draft handoff:** `2026-11-03-luna-draft50-handoff.md` permits source-bound question/answer drafts from 50 reviewed facts across 13 instruments. This separate phase does not satisfy or relax global coverage/TRAIN gates below. Protected documents remain locked; full semantic denominator/closure and admission are pending. Global preflight stays STOP. If the requested outcome is 50 admitted TRAIN questions, the draft handoff is not completion.

**Latest continuation (2026-11-03):** Superseding status is `reports/all33-coverage-v2-r5/STATUS.md`. Parser now distinguishes wrapped appendix/form references from actual headings. Inventory15564 spans/37 files; independent span audit0 errors.50 source scopes reviewed (not questions/slots), baseline73-query/975-pair provenance recovered and exact model hash verified from original Drive bundle. Use `reports/all33-lineage-repaired-split-v2` for the repaired proposal and `reports/all33-baseline-lineage-v1/audit-v2` for provenance. Baseline overlap is repaired; semantic denominator/alias/table review, allocation and split freeze remain pending. Earlier r4 checkpoint below is historical.

**Implementation checkpoint (2026-11-03):** Current artifacts are `reports/all33-coverage-v2-r4/`; read its `STATUS.md`. Task2 has a source-bound structural inventory and full-span audit; atomic-fact/domain/table-context review is pending. Task3 has a conservative article/span/duplicate graph with unresolved groups quarantined; semantic equivalence review is pending. Task4 is a seeded proposal, not a frozen authoring split. Task5 has2160 proposed review slots,0 authorized authoring slots. Do not mark these tasks fully done from artifact existence. Implemented modules: `all33_answer_units.py`, `all33_component_closure.py`, `all33_split_v2.py`, `all33_source_span_audit.py`, and `all33_wave_authoring_preflight.py`. Every output stage refuses overwrites. Content review must also check existing TRAIN332 fact overlap and prior baseline train lineage. No new question was authored in this implementation.

- Never mutate unified37/v1, TRAIN332, old Gold, validation, test, or prior admission packages.
- The universe is 37 source files representing 33 logical instruments; multipart files count once.
- “All-document coverage” means 33/33 instruments have a verified disposition and all eligible answer units enter a split or reasoned quarantine; it does not mean forcing every document into TRAIN.
- Split by relation/duplicate component, never by question or chunk.
- Original provisions, amendment/repeal/replacement effects, equivalent facts, and overlapping evidence spans stay in one component.
- Blank form fields are not legal facts. Form purpose/field meaning/instructions need exact source evidence.
- No question generation before denominator ledger, relation closure, and split manifest pass.
- No fixed “next 50” quota; derive the final target after unit allocation.
- LLM output is draft-only until deterministic gates and semantic review pass.

## Review Focus

- Multipart instruments must not be double-counted or split incorrectly.
- Amendment effects bind to exact affected article/clause; do not block a whole related document by default.
- Tables must preserve row, column, unit, and condition semantics.
- Equivalent facts across consolidated/original/amending editions must not cross splits or inflate coverage.
- Short or form-heavy instruments use their real eligible-unit counts; never invent questions to meet a minimum.

## Coverage contract and done conditions

1. **Source accountability:** 33/33 instruments and 37/37 files have dispositions.
2. **Unit accounting:** 100% extracted units are eligible, excluded, or quarantined with reason; zero `unknown`.
3. **Relation closure:** 100% eligible units have one component; unresolved effects remain quarantined.
4. **Leakage:** zero component, normalized-fact, evidence-span, or protected-family overlap across splits.
5. **Presence:** every training-designated instrument with eligible TRAIN units has at least one admitted question; report raw presence out of 33 separately.
6. **Content:** at least 80% of priority-A TRAIN units and 60% of all eligible TRAIN units have one verified question after duplicate closure. If infeasible, stop with blockers rather than paraphrases.
7. **Quality:** every admitted row has exact witness, positive label, token check, reviewed negatives, split receipt, and zero protected overlap.
8. **Evaluation:** at least 50 independent evaluation questions when component capacity permits; freeze validation/test before TRAIN authoring.
9. **Reporting:** report instrument-, topic-, unit-, and split-level coverage; raw question count is never the coverage percentage.

---

### Task 1: Freeze the source universe and canonical registry

**Files:**
- Create: `tools/data/all33_coverage_registry.py`
- Create: `tests/test_all33_coverage_registry.py`
- Create: `reports/all33-coverage-v2/01-registry/{instruments.jsonl,source-files.jsonl,manifest.json}`

**Interfaces:**
- Consumes unified37 sources/manifests and `train33-eligibility-ledger-v4`.
- Produces `build_registry(source_root: Path, prior_ledger: Path) -> RegistryResult` with exactly 37 files and 33 instruments.

- [x] Write failing tests for 37/33 counts, multipart collapse, duplicate symbols, source hashes, and missing files.
- [x] Run `py -3.12 -m pytest tests/test_all33_coverage_registry.py -q`; expected missing-module failure observed.
- [x] Implement immutable registry preserving edition, symbol, multipart membership, hashes, and relation groups.
- [x] Generate `01-registry`; require zero hash errors and focused tests PASS.
- [ ] Commit: `data: freeze all33 coverage registry`.

**Execution checkpoint (2026-11-03):** Registry implementation is `tools/data/all33_coverage_registry.py`; focused tests are `tests/test_all33_coverage_registry.py`. Verification: `4 passed`; generated `reports/all33-coverage-v2/01-registry/` with 37 verified source files and 33 instruments. This only verifies identity and bytes; it does not approve the documents, close legal relations, or allocate any new TRAIN question.

**Follow-up verification (2026-11-03):** Expanded focused tests to cover duplicate source IDs and missing pinned Markdown; final result is `4 passed`. The 33 instrument rows contain 4 multipart instruments. Replaying the v4 disposition ledger yields `new_question_quota_under_locked_split=0` for all 33 instruments. The input registry has no official-symbol field, so this step preserves canonical instrument/source IDs and does not infer official legal symbols. The v6 50-question draft remains 0 TRAIN admissions; its 20 alignment blockers, two PDF blockers, and unapproved source editions are unchanged.

### Task 2: Build the complete legal answer-unit ledger

**Files:**
- Create: `tools/data/all33_answer_units.py`
- Create: `tests/test_all33_answer_units.py`
- Create: `reports/all33-coverage-v2/02-answer-units/{answer-units.jsonl,unit-dispositions.jsonl,summary.json,manifest.json}`

**Interfaces:**
- Consumes Task 1 registry, Markdown, verified table bindings, obligation ledger, appendix/form metadata.
- Produces `extract_answer_units(registry: RegistryResult) -> list[AnswerUnit]` with source hash, physical page, exact offsets/quote, legal parent, type, topic, priority, and disposition.

- [ ] Write failing tests for normative clauses, amendment effects, verified table rows, form definitions, blank-form exclusion, source offsets, and complete dispositions.
- [ ] Implement deterministic extraction for `normative`, `amendment_effect`, `verified_table_fact`, and `form_definition`; everything unsafe is excluded/quarantined.
- [ ] Generate ledger; require 33/33 processed, zero unknown, and exact evidence/page for every eligible row.
- [ ] Publish real per-instrument denominators before choosing any question total.
- [ ] Commit: `data: inventory all33 legal answer units`.

### Task 3: Close amendment, duplicate-fact, and span relations

**Files:**
- Create: `tools/data/all33_component_closure.py`
- Create: `tests/test_all33_component_closure.py`
- Create: `reports/all33-coverage-v2/03-components/{components.jsonl,unit-membership.jsonl,unresolved-relations.jsonl,manifest.json}`

**Interfaces:**
- Consumes Task 2 plus unified37 relation, temporal/effect, and table ledgers.
- Produces `build_components(units, relations) -> ComponentClosure`.

- [ ] Test that amended/repealed/replaced variants, equivalent facts, overlapping spans, and table/text aliases unite.
- [ ] Test that a document-level relation alone does not collapse unrelated articles.
- [ ] Implement exact article/clause/effect union-find closure; quarantine unresolved targets/timeline.
- [ ] Require every eligible unit in exactly one component and stable duplicate-adjusted denominators.
- [ ] Commit: `data: close legal fact components`.

### Task 4: Freeze a leakage-safe split before authoring

**Files:**
- Create: `tools/data/all33_split_v2.py`
- Create: `tests/test_all33_split_v2.py`
- Create: `reports/all33-coverage-v2/04-split/{component-split.jsonl,exposed-old-evaluation.jsonl,split-audit.json,manifest.json}`

**Interfaces:**
- Consumes Task 3 and all protected Gold/validation/test registries.
- Produces `assign_components(closure, seed=20261103) -> SplitResult`, approximately 70/15/15 where capacity permits.

- [ ] Test deterministic assignment, component integrity, fact/span leakage, protected exposure, topic representation, and short sources.
- [ ] Mark old evaluation facts entering TRAIN as `exposed_regression`; never call them blind.
- [ ] Fail closed on any leak and repair by moving the whole component only.
- [ ] Freeze split before authors can see validation/test questions.
- [ ] Commit: `data: freeze all33 component split v2`.

### Task 5: Derive content quotas from the frozen split

**Files:**
- Create: `tools/data/all33_question_allocation.py`
- Create: `tests/test_all33_question_allocation.py`
- Create: `reports/all33-coverage-v2/05-allocation/{question-slots.jsonl,coverage-targets.json,blockers.jsonl,manifest.json}`

**Interfaces:**
- Consumes Tasks 2–4.
- Produces `allocate_questions(units, components, split) -> AllocationResult` with exact unit/component/type/difficulty slots.

- [ ] Test one independent fact before paraphrases, instrument presence, 80% priority-A, 60% overall, short-document caps, and zero quota for blocked units.
- [ ] Implement two passes: instrument presence first, then content priority/retrieval-miss weighting.
- [ ] Calculate total from the ledger; do not hardcode 50, 332, or 550.
- [ ] Emit blockers instead of recycling easy facts when targets are infeasible.
- [ ] Commit: `data: allocate all33 coverage questions`.

### Task 6: Author, review, and admit questions split-safely

**Files:**
- Create: `tools/data/all33_question_author.py`, `tools/data/all33_question_gate.py`
- Create: `tests/test_all33_question_author.py`, `tests/test_all33_question_gate.py`
- Create: `reports/all33-coverage-v2/06-questions/{train-admitted.jsonl,review.html,manifest.json}` and isolated split drafts.

**Interfaces:**
- Consumes Task 5 slots; TRAIN author sees only TRAIN evidence.
- Produces query, actor/condition, expected facts, exact witness, positive, reviewed candidate labels, tokens, reviewer receipt, and component split.

- [ ] Test vague actor, unsupported number, wrong parent, missing quote, no-diacritic Vietnamese, token overflow, positive-as-negative, and heldout leakage.
- [ ] Use LLMs only for bounded drafting/review, never source truth or automatic admission.
- [ ] Mine same-topic hard negatives; aliases are positive, unresolved candidates remain unresolved.
- [ ] Admit only rows passing source, semantic, split, protected-scope, token, positive, and zero-fact-negative gates.
- [ ] Stop only when slots pass or have explicit blockers.
- [ ] Commit: `data: admit all33 split-safe questions`.

### Task 7: Audit coverage and freeze the revision

**Files:**
- Create: `tools/data/all33_coverage_audit.py`
- Create: `tests/test_all33_coverage_audit.py`
- Create: `reports/all33-coverage-v2/07-freeze/{train.jsonl,validation.jsonl,test.jsonl,coverage-by-instrument.jsonl,coverage-by-topic.jsonl,coverage-by-unit.jsonl,summary.json,manifest.json}`

**Interfaces:**
- Consumes Tasks 1–6.
- Produces `audit_coverage(...) -> CoverageAudit` and immutable split datasets.

- [ ] Test all nine done conditions and the distinction between document presence and eligible-unit coverage.
- [ ] Implement duplicate-adjusted coverage and uncertainty for sampled semantic review.
- [ ] Verify 33/33 dispositions, zero unknown, zero leaks, thresholds or explicit blockers, and complete admission receipts.
- [ ] Fail `NOT_READY_TO_TRAIN` with exact unit IDs if any gate fails; never lower thresholds silently.
- [ ] Commit: `data: freeze all33 coverage revision`.

### Task 8: Run one controlled experiment and publish the thesis report

**Files:**
- Create: `tools/training/all33_learning_curve.py`, `tools/training/all33_acceptance.py`
- Create: `tests/test_all33_acceptance.py`
- Create: `reports/all33-coverage-v2/08-experiment/{metrics.json,decision.json}`
- Create: `reports/all33-coverage-v2/FINAL_REPORT.md`, `reports/all33-coverage-v2/manifest.json`

**Interfaces:**
- Consumes Task 7 frozen splits and current retained baseline.
- Produces a validation-selected experiment, one locked-test result, conservative decision, and thesis tables.

- [ ] Test that test gain cannot override validation regression, test cannot select checkpoints, old exposed Gold is regression-only, and Recall@10 on ten candidates is non-informative.
- [ ] Train fixed 25/50/75/100% fractions with identical seed/config; select on validation only.
- [ ] Run locked test once; report Recall@10/@20, MRR@10, nDCG@10, all-hit, topic/instrument slices, latency, and uncertainty.
- [ ] Accept only without predeclared regression; otherwise retain baseline and still report coverage outcome.
- [ ] Publish before/after: historical 18/33 presence, new 33/33 accountability, eligible-unit coverage, leaks, counts, training decision, and quarantines.
- [ ] Commit: `eval: complete all33 coverage experiment`.

## Automatic execution branches

```text
Registry invalid -> repair mapping/hash -> rerun Task 1
Unknown/evidence-less eligible unit -> repair or quarantine -> rerun Task 2
Unresolved eligible relation/duplicate -> repair closure or quarantine exact effect -> rerun Task 3
Split leak -> move whole component -> rerun Task 4
Coverage target infeasible -> complete blocker ledger; never inflate with paraphrases
Allocated slots remain -> author/review next slot; provider timeout is not a terminal state
Freeze gate fails -> NOT_READY_TO_TRAIN with exact unit IDs
Freeze gates pass -> run one controlled experiment and conservatively accept/reject
```

## Permitted terminal states

- `DONE_READY_TO_TRAIN`: Tasks 1–7 pass all applicable gates.
- `DONE_EXPERIMENT_RETAIN_BASELINE`: dataset gates pass; experiment completes; candidate is rejected.
- `DONE_EXPERIMENT_ACCEPT_CANDIDATE`: dataset gates pass and candidate meets all declared metrics; production still needs serving/security gates.
- `BLOCKED_WITH_COMPLETE_LEDGER`: an unrecoverable source/relation deficit makes thresholds impossible, every blocked unit has evidence, and no safe repair remains.

Partial batches, provider failures, or arbitrary question counts are not terminal states.
