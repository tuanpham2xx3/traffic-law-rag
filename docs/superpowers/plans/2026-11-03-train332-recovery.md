# TRAIN332 recovery and controlled experiment plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task. Track checkboxes and evidence in this file. Continue automatically to the next eligible task. Stop only at completion or a concrete external blocker; never manufacture PASS to advance.

**Goal:** Produce a corrected, traceable reranker dataset and an executable controlled training experiment, preserving locked evaluation data.

**Architecture:** Keep the existing 332-query package immutable. Build a derivative with explicit source units, current label receipts and source-context checks, then account for all33 instruments against both core and expansion protection registries. Mine candidate negatives only from allowed training sources and admit them only after fact review. Export an experiment with unchanged heldout data and measurable promotion criteria.

**Tech Stack:** Python 3.12, JSONL/manifests, existing tokenizer and split audit, local retrieval; existing Colab reranker training pipeline.

**Spec:** `reports/train332-quality-audit-v3/DANH_GIA.md` plus fresh core P1 protection evidence gathered during execution.

## Constraints and branches

- Do not edit or overwrite the parent TRAIN package, source PDFs, accepted Markdown editions, Gold, validation or test.
- A nonempty corpus file is not automatically TRAIN-eligible. All33 means every instrument has a justified disposition, not33 forced training instruments.
- New evidence: 13 missing base instruments have only `gold_blocked` families in P1; TT11 has3 quarantine and2 gold-blocked families. TT73 is relation-protected. Recheck before allocating new questions.
- Keep source-relative interpretation; no current-law certification, active question-controller updates or provider credentials in artifacts.
- Record counts honestly if a row must be held. Do not fill quotas with duplicates or relabel a candidate negative to bypass a gate.
- No model-quality claim until the same locked evaluation set is scored for baseline and candidate.
- Parent dirty repo files are outside this task. No broad cleanup or automatic unrelated commit.

## Review focus

- A task actor inferred from a heading must match that heading, not a remembered user flow.
- Appendix tables must retain appendix/table identifiers; a preceding article is not their legal parent.
- Repeated amendment text needs a witness inside the intended article range; first global text match is insufficient.
- Legacy chunk-text hashes and Markdown-file hashes have different meanings.
- A candidate with any target fact is not a zero-fact negative; protected sources cannot become training examples through negative mining.

## Tasks and gates

- [x] **T1 — Corrected derivative and regression checks.** Add `tools/data/recover_train332.py`; consume the immutable parent and source/context receipts. Correct wave9-019, rebind wave9-036 and next50-015 to verified appendix units, propagate locator changes to candidate consumers, and restore wrong article promotions to quarantine where no remaining admitted query justifies them. Review15 context-dependent questions and map assembled/repeated spans. Verify the old actor/appendix assignments fail the new source-context gate, while corrected assignments pass. Check labels, quotes, pair384 and protected families for all rows/candidates. Output `reports/train332-recovery-v1/` and a change ledger. If any source mapping is uncertain, hold that row rather than count it admitted.
- [x] **T2 — Unified33 eligibility ledger and bounded quota.** Add `tools/data/build_train33_ledger.py`; join the37-source/33-instrument registry, core P1, expansion split/eligibility and relation graph. Every instrument must have a source hash and an explicit disposition with witnesses. For any remaining eligible under-covered family, allocate at most4 distinct source facts per newly represented document initially. If no permissible source remains, output `NO_ADDITIONAL_QUESTIONS_WITH_CURRENT_LOCKED_SPLIT` and continue with repaired data; do not unlock evaluation data.
- [x] **T3 — Training-only negative retrieval and review.** Mine a ranked candidate pool for each corrected query from permitted training sources; record retriever/rank/scores and exact source/split witnesses. Review candidate support fact by fact; remove any candidate supporting a target fact. Keep existing verified negatives when no safe harder candidate exists and report hardness distribution. Do not call these production-retriever hard negatives unless that retriever actually supplied them.
- [x] **T4 — Freeze and experiment export.** Verify all manifests,332 lineage or explicit holds, source units, zero protected overlap, unique splits and pair384. Export training data and the existing Colab training/evaluation code with a dependency preflight, baseline config, candidate config, fixed seed and checkpoints. No new hyperparameter search until one valid comparison completes.
- [x] **T5 — Controlled run and decision.** Run the available authorized training environment. Measure Recall@10/@20, MRR@10, nDCG@10, all-hit and latency on the unchanged locked evaluation set. Promote only if MRR/nDCG improve without reducing all-hit or introducing wrong-accepts; otherwise retain baseline and report the observed failure direction. If Colab requires an active user runtime, prepare the complete bundle and give the exact single user action required; mark `EXTERNAL_RUNTIME_REQUIRED`, not done.

## End condition

All executable gates above have evidence and the training comparison has an accept/reject decision. An external runtime dependency is a reported blocker with a ready artifact, not successful completion. Do not stop after writing a plan or intermediate PASS.

## Execution ledger

- 2026-11-03: Started. Parent package332/1041 is immutable. Fresh audit found3 confirmed errors. Core P1 evidence refined the earlier missing-document explanation;13 base instruments are fully Gold-blocked, TT11 has3 quarantine families, and TT73 is relation-protected.

- T1 complete: reports/train332-recovery-v4;332 queries/1041 pairs,26 question edits,1041 candidate source bindings,2 appendix positives rebound,7 consumer rebindings,1067 prior split rows reconciled after source/protected checks. Parent3-defect regression rejected; corrected cases pass; all actual candidate IDs resolve TRAIN;0 protected family hits;0 ASCII-only queries.
- T2 complete: reports/train33-eligibility-ledger-v4;37 source files hash verified,33/33 instruments dispositioned.18 represented,15 protected/relation-protected; quota0. Branch NO_ADDITIONAL_QUESTIONS_WITH_CURRENT_LOCKED_SPLIT executed.
- T3 complete pending final independent review:332 runtime retrieval pools;50 candidate pairs reviewed,33 admitted and17 rejected/uncertain. reports/train332-freeze-v1 preserves332/1041 with33 mined replacements.
- T4 complete: reports/train332-colab-v1 exported (~144MB) and reports/train332-local-preflight-v1 passed real tokenizer/base/ONNX forwards on GTX1650 4GB. No package upgrades used locally.
- Ruling T5: available regression splits have10 candidates/case. Recall@10/@20 and all-hit@10 are non-discriminative, so report that explicitly, add Recall/all-hit@3/@5, and forbid production promotion based on this small observed regression set alone.
- T5 running: reports/train332-experiment-local-v1, fixed seed20261103,2 epochs,20 validation and30 unchanged regression-test cases; checkpoint selected on validation only. Local GPU passed preflight, so no user Colab action required for this bounded run.

- T5 complete: reports/train332-experiment-local-v1 ran2 epochs on GTX1650. Validation MRR1.0 ->0.975;18-evidence test MRR0.972222 ->1.0. Final acceptance RETAIN_CURRENT_BASELINE_VALIDATION_REGRESSION; no production promotion.
- Final review: independent reviewer /root/review_train332_recovery found no important/critical defect in the reviewed data and original experiment implementation; scope/limits saved under reports/train332-final-acceptance-v1/independent-review.md.
- Final fix: actual results exposed an overoptimistic test-only acceptance hint. Added a validation-nonregression gate and4 regression checks (RED import failure -> GREEN4/4). Applied the gate to saved metrics without retraining or editing the raw run; portable corrected runner exported as train332-colab-v2.
- End condition met for this bounded recovery/experiment: source repair,33-source disposition, reviewed mined replacements, frozen dataset, actual training run and conservative reject decision. New coverage/split design is recorded separately in 2026-11-03-train-coverage-v2.md and has not been executed.
