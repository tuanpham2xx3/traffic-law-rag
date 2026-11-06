# TRAIN431 postmortem and next experiment

Date: 2026-11-06. Input is the completed validation-only learning curve recorded in `reports/train431-learning-curve-v1/COLAB_RESULT_2026-11-06.md`. The locked test remains closed.

## Evidence

The base model scored nDCG@10 0.891102, MRR@10 0.864286 and complete-fact coverage@10 70/70. S431 epoch2 was the strongest trained checkpoint by aggregate rank metrics: nDCG@10 0.894230 and MRR@10 0.869048. It lost complete-fact coverage for `v3-val-007` and `v3-val-026`, reducing coverage to 68/70 and failing the declared gate.

S431 epoch2 also exceeded the 0.02 group-regression limit in three adequately sized groups:

- `multi_fact_completeness`: nDCG 0.937141 → 0.911787;
- difficulty `D3`: 0.902417 → 0.872374;
- style `resolved_followup`: 0.953130 → 0.909024.

Training loss fell sharply while complete evidence worsened. This establishes a mismatch between the current training objective/data mix and the validation goal; it does not by itself identify whether the cause is label weighting, negative composition, partial evidence treatment or overfitting.

## Execution graph

```text
D0 retrieve reports + selected checkpoint scores
  └─PASS→ D1 trace v3-val-007 and v3-val-026 ranks/scores
            ├─positive truncated/missing from runtime→ repair generic context pipeline, rebuild evaluation, restart contract
            └─positive present but demoted→ D2 inspect nearest TRAIN analogues and labels
                   ├─wrong/ambiguous labels→ create reviewed data derivative
                   └─labels valid→ D3 run one bounded objective experiment
                                      ├─validation gate fails→ RETAIN_BASELINE_FINAL
                                      └─validation gate passes→ freeze selection, open locked test once
```

## D0 — retrieve and bind outputs

Retrieve `runs.json`, `selection.json`, the two affected per-query score/rank lists and only the S431 epoch2 checkpoint if diagnostic scoring requires it. Verify the reported hashes. Do not download all six model checkpoints unless a verifier requires them.

PASS when the local receipt binds the bundle manifest, validation hash, role hash, run hash and the S431 epoch2 model hash. A missing checkpoint does not justify rerunning the six-run experiment; first reproduce the two query score lists from retained Colab output.

## D1 — two-query trace

For each affected query, record the baseline and S431 epoch2 top 20 with candidate ID, label, fully supported fact indices, document, score and rank. Confirm whether every required fact remains model-visible. Compare candidates that crossed the top-10 boundary.

PASS outcome is one evidence-backed cause per query. Do not infer the cause from aggregate metrics.

## D2 — training analogue audit

Using only TRAIN431, locate the closest training questions/passages to the affected facts. Review positive, partial and zero-fact labels, especially multi-fact questions, follow-ups and D3 examples. Report counts and concrete conflicts. Keep validation content out of training.

If errors exist, create a new reviewed data derivative with receipts and rerun the admission verifier. If labels are sound, preserve TRAIN431 and move to D3.

## D3 — one bounded experiment

Choose exactly one intervention from D1/D2 evidence. Likely candidates are fact-aware pair weighting or additional reviewed hard negatives that distinguish full from partial evidence. Freeze its configuration before training. Use S431 and at most two epochs, select by the same 70-query validation contract, and retain the existing base model as comparator.

Do not loosen coverage or group gates. Do not open locked test unless a validation winner passes all existing gates. No broad hyperparameter sweep.

## Stop conditions

- `RETAIN_BASELINE_FINAL`: the bounded revision fails the current validation gates.
- `VALIDATION_WINNER_FROZEN`: one checkpoint passes all current gates; freeze its selection before the one-time locked test.
- `HOLD_DIAGNOSTIC_ARTIFACT_MISSING`: the affected score/rank evidence was not retained and cannot be reconstructed without the still-live Colab runtime. Preserve available reports and retrieve only the necessary artifacts.

Operational failures are repaired and D0–D3 continues. The plan does not authorize production changes.
