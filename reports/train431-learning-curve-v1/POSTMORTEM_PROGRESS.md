# Two-query diagnostic checkpoint — 2026-11-06

Local audit confirms both coverage regressions are queries requiring union of distinct partial-evidence chunks. No candidate SUPPORTS_ALL exists in either 50-candidate pool. v3-val-007 has eight PARTIAL and 42 ZERO passages; each of its two required facts has exactly one fully supporting chunk. v3-val-026 has two PARTIAL and 48 ZERO passages; again each fact has exactly one fully supporting chunk. None of those four supporting chunks is truncated.

TRAIN431 contains 431 positive and 918 negative binary labels, with no explicit intermediate label. Mining-kind counts are 427 audited-handoff positives, four repaired positives, 899 audited-handoff negatives, 11 reviewed runtime-BM25 zero-fact negatives and eight repaired negatives. These names are not a semantic difficulty classification, and do not prove that partial passages were mislabelled.

Confirmed: coverage deterioration affects complementarity of multiple partial passages. Hypothesis: binary training/data composition does not sufficiently reward complementary evidence. Exact crossing ranks and TRAIN semantic analogue review remain pending; do not declare label errors or overfitting established.

D0 external artifact blocker: no train431 report archive was found in local Downloads. The supplied runs.json contains per-query aggregate metrics, but no per-candidate trained scores. Those scores are retained only in the live Colab runtime. Prepared `tools/eval/export_train431_colab_diagnostic.py` to print top20 and full supporting-evidence ranks for both baseline and S431 epoch2. It loads no model and makes no optimizer steps. Next action is run that exporter on the existing Colab session and return its JSON. No repeat training is necessary.

## Superseding rank evidence received

User returned the diagnostic JSON in attachment `57a8c561-94a5-4c91-9b74-01232efab6ad`. Validation hash matches the frozen bundle. The exporter reports test unread and zero optimizer steps.

| Query | Evidence | Base rank | S431 epoch2 rank |
|---|---|---:|---:|
| v3-val-007 | ND158 Article10 clause4, vehicle badge | 1 | 1 |
| v3-val-007 | ND158 Article10 clause1, transport licence scope | 6 | 23 |
| v3-val-026 | ND168 Article25 clause1, monetary penalty | 1 | 1 |
| v3-val-026 | ND168 Article25 clause2, licence points | 4 | 12 |

D1 rank cause confirmed: primary evidence remains first while complementary evidence is demoted outside top10. v3-val-007 is not recovered by merely expanding to top20. The experiment has conditional reranking regressions, not missing candidate evidence for these cases. Raw logits across different model checkpoints are not calibrated probabilities and should not be interpreted as confidence percentages.

Next is D2: audit TRAIN analogues and partial-evidence supervision. A full query with multiple facts paired to a single passage needs clear handling of useful partial evidence. This finding does not authorize relabelling validation passages as TRAIN or adding these validation questions to training. Preserve baseline and frozen gates. Consider claim-wise ranking or partial-aware supervision only after TRAIN-only audit and a predeclared experiment contract.

## D2 TRAIN-only supervision audit complete

Reproducible receipt: `postmortem-v1/train-partial-supervision-audit.json`, produced by
`tools/eval/audit_train431_partial_supervision.py` from immutable bundle-v5.

- TRAIN rows: 1,349; questions: 431.
- Positive rows: 431; negative rows: 918.
- Positive-passage distribution: every one of the 431 questions has exactly one positive.
- Questions with more than one positive passage: **0**.
- The nearest TRAIN analogues to v3-val-007 cover the same vehicle/business domain, but each
  teaches one passage as the complete target for its own question. The nearest lexical rows for
  v3-val-026 are weak and do not teach the fine-plus-points two-passage composition.

This explains the observed failure mode without asserting bad labels: the independent binary
cross-encoder is trained to score one query-passage pair at a time and receives no direct signal
that two individually partial passages must both survive Top-10 for a multi-claim query. S431e2
keeps the primary passage at rank 1 but suppresses the complementary passage. Validation rows are
not copied into TRAIN, and locked test remains unread.

### D3 bounded intervention decision

Do not author more questions, loosen gates, or fine-tune again with the unchanged binary objective.
The next experiment must be a derivative and must preserve the frozen baseline and validation:

1. Add base-model anchoring/distillation over TRAIN-only pairs so fine-tuning cannot freely erase
   useful pretrained ordering for rows not explicitly labelled positive.
2. Keep the existing binary loss for admitted TRAIN labels; predeclare one anchoring weight and one
   S431 run (maximum two epochs), not a sweep.
3. Evaluate with the unchanged full-validation and role-group gates. Specifically require both
   v3-val-007 and v3-val-026 to recover complete evidence in Top-10, with no new coverage loss.
4. If it fails, terminate `RETAIN_BASELINE_FINAL`; do not spend another tuning round on this
   objective. Claim-wise retrieval/ranking becomes a separate architecture experiment rather than
   another reranker checkpoint.

This is an evidence-based hypothesis, not yet a proven fix. The current production choice remains
the baseline model.

Detailed Colab Pro+ execution and escalation plan:
`docs/superpowers/plans/2026-11-06-train431-colab-pro-plus-roadmap.md`.
