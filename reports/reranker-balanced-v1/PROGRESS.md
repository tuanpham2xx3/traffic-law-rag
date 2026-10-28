# Balanced dataset execution checkpoints

## 2026-10-28 — inventory and split revision

Plan: `docs/superpowers/plans/2026-10-28-balanced-legal-reranker-dataset.md`.
No provider request, question generation, training, or deployment has occurred.

- Task 1: `PASS_INVENTORY`. Actual corpus: 5,616 rows, 5,015 canonical
  article chunks, 507 canonical article families, 582 table facts and 19
  non-article context rows. All rows have a disposition. Semantic proposition
  count and pair-384 verification remain pending.
- First harness invocation: Task 1 passed; Task 2 failed before export because
  `utf8-sig` was an invalid codec name. An integration regression reproduced
  the failure, corrected to `utf-8-sig`, then passed. Resume retained Task 1.
- Task 2 v1 exported `PASS_SPLIT` from structural graph checks. Independent
  review **withdraws permission to use that result for admission or API**:
  `ND-241-2026::dieu_16` remained train although its amendment relation to
  `ND-165-2024::dieu_30` reaches a Gold component. The stage omitted the pinned
  document amendment metadata. No data had been admitted to training.
- A second defect excluded all 582 table facts from split because they lacked
  canonical article headings. They require their own source nodes or explicit
  quarantine with provenance. Generic absence of reference witnesses must not
  be reported as verified closure.
- P0/P1 v1 bytes and the old execution ledger are preserved. New registry
  `tools/ops/balanced_dataset_pipeline_v2.json` uses a separate ledger and
  P0/P1 output paths. This is a corrected edition, not a downstream hash reset.

The v1 graph counts (398 Gold / 84 quarantine / 19 train / 3 validation /
3 test families) are **withdrawn as admission evidence**. Its default-cap
diagnostic of 114 queries is not corpus capacity: cap exceptions and tables
were unresolved. Do not conclude that the corpus has no remaining knowledge.

Next locked action: finish and independently review source split v2; run it
through the separate registry, then follow its actual PASS/STOP gate before
authoring any proposition.
