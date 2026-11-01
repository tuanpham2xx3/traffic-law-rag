# Question-pool controller plan

## Objective

Build a source-relative TRAIN pool through exact source, bounded-unit, semantic-label, runtime-token, split-witness, and protected-scope gates. Keep Gold/validation/test isolated. TRAIN admission does not certify current legal validity, whole-corpus coverage, or model-training completion.

## Latest checkpoint: merged150-r7

- Current pointer: `reports/question-pool-controller-v2/current-controller.json` -> `current-merged150-r7`.
- The r7 wave added **50/50 TRAIN questions**. Current total: **148 TRAIN questions / 150 lifecycle rows**, with the 2 reviewed r6 blockers preserved; **755 pairs** (148 positive, 607 negative), maximum pair **268/384 tokens**.
- New questions cover **4 PDFs and 12 articles**: ND-166 (32), Law TTATGTDB part 2 (12), TT-11 (4), and Law Đường bộ (2). This is not broad coverage of all 37 source PDFs; ND-166 is 64% of this batch.
- Every new question has one required fact, one positive, and five distinct cross-topic negatives. Positive source-unit overlap and normalized passage overlap with current TRAIN are both 0. Exact split/protected checks covered 54 source units in 5 source groups; no exact Gold-family overlap or validation/test conflict was found.
- Source checks bind each row to the admitted source unit, base corpus chunk, Markdown hash, PDF hash, and physical page bounds. Physical PDF counts: ND-166 40, Law TTATGTDB part 2 61, Law Đường bộ 69, TT-11 4. Images were **not** visually re-reviewed; do not claim page-image verification.
- 19 queries were narrowly rewritten because the authored wording named a subject supplied only by an implied heading. Original wording and reason are retained on each derivative row; facts and source text were not rewritten. One point d/đ candidate was kept out of this batch for manual locator review.
- Two earlier r6 rows remain blocked: `unified37-b02-b-006` (bounded Silver-unit gap) and `unified37-b02-a-031` (Appendix I family mismatch). Neither was reused or silently promoted.
- Preflight and publish simulation passed; actual current-controller verifier passed with one current registry entry and no issues. Targeted tests: **16 passed**. Provider calls: 0; Gold/test text unopened; no OCR rerun, model training, or model promotion.
- Review artifact: `reports/question-pool-controller-v2/merged150-r7/review.html`. Machine-readable receipt: `reports/question-pool-controller-v2/merged150-r7/run-result.json`.

## Document-level coverage and quota guardrails (2026-11-02)

- Current r7 TRAIN has 148 admitted questions across **17/37 physical PDF parts** and **17/33 canonical instruments**. Twenty PDF parts have zero current TRAIN questions; this is a count-status, not evidence that each is eligible or has useful road-law propositions.
- Concentration: ND-166 has 32/148 (21.6%); ND-156 and ND-158 P1 have 19 each; seven covered PDF parts have only 1–4. Current-positive inventory also has two repeated chunk IDs, each used for different scoped facts; do not deduplicate by chunk ID or exact fact phrase alone.
- Semantic capacity is still unknown: `question-pool-coverage-inventory-v2` says `STOP_DENOMINATOR_NOT_VERIFIED` with 0 verified denominator units; source-body inventory has no verified semantic denominator. Structural chunk/body counts cannot justify an optimal lifetime quota per law.
- Quota report/harness: `tools/data/question_pool_document_coverage.py`; outputs `reports/question-pool-controller-v2/document-coverage-r1/` (coverage inventory) and `document-coverage-r2/` (same inventory plus machine selection contract). HTML is `document-coverage-r2/index.html`; full counts and hashes are in `coverage.json`.
- For each future 50-question wave, cap at **5 per physical PDF part**, **8 per canonical instrument across its parts**, and **2 per article family**. A part has a provisional cumulative stop at **40 TRAIN** unless a hash-pinned distinct-proposition capacity review authorizes an exception. Prioritize eligible zero-count parts, then least-covered parts/articles. If fewer than 50 candidates pass all evidence and quotas, underfill; never relax caps or paraphrase to fill.
- The selector accepts only candidates with source review, road-domain, exact TRAIN witness, protected-scope, distinct-proposition, semantic-label, and pair384 gates true, plus a SHA-256 receipt per gate and hashes of the query and positive passage. It is a quota layer after evidence review, not a substitute for those gates.
- Source metadata inventory lists 37 PDF parts and 33 instruments, but 38 source files (37 PDF bundle copies and one Markdown copy) are absent from the local `unified37/v1` bundle. Exact-hash originals were found at the manifest-pinned external paths; report status is `PARTIAL_WITH_EXACT_HASH_ALTERNATE`. Source approval and current legal validity remain `not assessed`.
- No new questions were generated or admitted in this coverage-control step; controller remains **148 TRAIN / 150 lifecycle / 755 pairs**. Gold/test unopened, provider calls 0, no OCR or training.

## Next 50 feasibility checkpoint (2026-11-02)

- The request for another 50 was checked against the current controller and source universe before authoring. Current controller remains 148 TRAIN / 150 lifecycle / 755 pairs.
- Of the 93 source-authored drafts, r7 has already used 50; **43 remain**, concentrated in ND-166 (55 positive rows), LAW-TTATGTDB P2 (5), and LAW-DUONGBO (3). These are still drafts, not current admissions; 11 have a non-single-positive shape and need a separate multi-positive review rather than silent rejection.
- The source-universe queue has 278 structural `train_source_review_candidate` bodies. They are not semantically reviewed answer units and do not yet provide question-level source/split/protected witnesses.
- Applying the frozen caps (5 per physical PDF part/wave, 8 per canonical instrument/wave, 2 per article family/wave, and cumulative soft stop) gives an **upper bound of 22 source bodies**, not 22 questions or TRAIN admissions: LAW-TTATGTDB P1 5 + P2 3, TT-40 2, LAW-DUONGBO 5, TT-11 2, ND-166 5. No cap was relaxed.
- Of 20 zero-TRAIN PDF parts, only LAW-TTATGTDB P1 (21) and TT-40 (11) have structural train-review-candidate bodies in the present queue. Most remaining zero-count parts are structurally protected or lack a train-source-review candidate; some have split-pending bodies. Appendix/form status and relation scope are not yet assessed. Do not treat structural status as an admission decision.
- Feasibility receipt: `reports/question-pool-controller-v2/next50-r8-feasibility/feasibility.md` and `feasibility.json`. No questions were authored, labeled, or admitted in this checkpoint; Gold/test content remained unopened and provider calls were 0.
- Exact source-group check: 63 substantive bodies have an exact v4 source-unit admission and belong to one of the five current r7 TRAIN relation groups without overlapping a current positive. Under the same caps, only **10 source bodies** can be selected for further semantic review. They remain body candidates, not questions. Among the 43 unused source-authored rows, only **6 one-fact/one-positive drafts** fit the caps; they still need current source/semantic re-review, negatives, pair384, and current-controller admission.
- **STOP_NOT_MET for the requested 50 under current admissions and caps.** Next action: semantically review the 10 selected source bodies and re-review the 6 drafts, while creating a separate hash-pinned source-group/split revision for additional non-protected components from the split-pending inventory. Do not publish 50 until that expansion has exact relation, Gold/validation/test, source and split witnesses; underfill rather than reuse or paraphrase.

### Relation-coverage follow-up

- A read-only coverage check found the pinned `reranker-source-correction-20261027/relations-v2/family-decisions.json` contains 507 canonical article families across 18 documents, while the source-body inventory contains 33 canonical instruments. Fifteen inventory instruments have no matching family keys in that relation graph: ND-151, ND-156, ND-158, ND-176, ND-184, ND-218, ND-236, ND-67, TT-12-2025-BCA, TT-12-2025-BXD, TT-14, TT-155, TT-17, TT-19, and TT-73. This is a mapping-coverage gap, not evidence that these instruments are unassigned and safe for TRAIN.
- The relation graph's missing family keys make a global 50-question TRAIN wave unsafe to assemble from the broad 10,403-row structural inventory. The exact-current-group queue remains 10 bodies and the current-cap-selected old drafts remain 6; none has been semantically reviewed or admitted in this step. The other 242-body dry-run result was diagnostic only and is not an admission or a usable split witness.
- Before widening question authoring, build a new immutable canonical-family crosswalk/relation-closure revision for all 33 instruments, bind it to current source hashes and PDF parts, reconcile Gold/validation/test and amendment-connected components, then issue exact split witnesses. A missing family, split, or protected-scope witness stays blocked; do not infer that it is train-safe. Re-run document/article caps after this revision and then author only from admitted, semantically reviewed answer units.
- This checkpoint added **0 questions**. Current controller remains **148 TRAIN / 150 lifecycle / 755 pairs**. Provider calls: 0. Gold/test content: unopened.

## Next work

1. Before authoring the next questions, classify the 20 zero-count PDF parts by road-law substance, appendix/form status, relation/protected status, and exact TRAIN split eligibility. Then inventory distinct propositions and source witnesses. Do not use question count or chunk count as semantic coverage.
2. The current source-authored pool contains only 93 drafts; r7 used 50. Check the remaining candidates for source-unit uniqueness, document balance, Gold/heldout overlap, and exact split witnesses. If fewer than 52 additional eligible propositions remain, author new questions from other admitted source groups rather than paraphrasing or reusing the same passages.
3. Keep the 200–250 TRAIN count as a working target, not a quota. There are 52 more admissions to reach 200; add only independently supported propositions. Apply `document-coverage-r2` caps and prioritize eligible zero/low-count PDF parts before any additional ND-166 admissions.
4. Preserve source-group isolation. Do not use Gold/test text or move an amendment-connected component between splits. Maintain at least two verified negatives per question; five is the current batch target, not a reason to label partial evidence negative.
5. Keep the two r6 blockers separate. For `unified37-b02-b-006`, prepare a hash-pinned question-scoped source-unit revision without mutating the Silver ledger. For `unified37-b02-a-031`, correct the Appendix I family mapping and rejudge with a new exact witness; never reuse the Article 29 witness.
6. After TRAIN coverage is stable, run separate train-readiness gates: independent validation/test, baseline/learning curve, export parity, and resource checks. Do not call the current pool train-ready or claim a trained model.

## Target and split policy

- Working target: **200–250 distinct source-supported TRAIN questions**, subject to proposition inventory and leakage-safe split feasibility. Never fabricate or paraphrase only to reach the count.
- Count TRAIN, validation, and test separately. Keep Gold and heldout protected; verify exact hashes and split membership before any use.
- Assign source groups and relation components to one split before question authoring. Keep amendment-connected instruments together. Never split individual questions, passages, chunks, or paraphrases from the same source group across TRAIN/validation/test.
- Report coverage at physical PDF part, legal instrument/relation group, and distinct answer proposition levels. Classify form-only appendices separately; do not force them into the train pool.
- LLM-generated/judged data, if ever reintroduced by a later user decision, remains Silver until its raw response, actual model wire, packet hashes, and independent source/label gates pass. Current r7 provenance is Codex-only.

## Stop condition

The r7 batch is complete at **50 newly admitted + 2 previously blocked**, with the current pointer verified at **148 TRAIN / 150 lifecycle / 755 pairs**. The next batch may publish only after its own exact source, labels, runtime pair, split, protected-scope, duplicate, and manifest gates pass. Admission alone is not model training or full project completion.
