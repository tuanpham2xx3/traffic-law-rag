# CURRENT — TRAIN431 controlled learning curve

Date: 2026-11-05
Owner of next stage: Luna
Current stage: terminal RETAIN_BASELINE (user-supplied Colab validation results, 2026-11-06)

## Active follow-up: anchoring-v1

The original six-checkpoint experiment remains terminal RETAIN_BASELINE. The user authorized a
separate bounded anchoring follow-up. Current handoff is `anchoring-v1/contract.json` and
`anchoring-v1/TRAIN431_Anchored.ipynb`. Runner: `tools/eval/train431_anchored.py`.
One S431 run, two epochs maximum, BCE + 0.1 MSE against frozen baseline TRAIN-pair logits.
Local verification: 17 focused tests pass; original role-aware bundle verifier passes.
GPU execution and real loss behavior remain unverified until the user runs Colab.
State: NEEDS_USER_COLAB_RUN. No new optimizer steps have occurred locally.
Detailed scope: `docs/superpowers/plans/2026-11-06-train431-colab-pro-plus-roadmap.md`.
The one-positive-per-query audit supports a supervision-mismatch hypothesis; it does not establish
causality or prove incorrect labels. Anchoring is an experiment, not a guaranteed repair.

Six checkpoint summaries and validation selection were supplied by the user. Decision RETAIN_BASELINE; eligible=[]; locked_test_read=false. S431 epoch2 has the highest nDCG (0.894230 vs base 0.891102), but complete-fact coverage@10 falls from 70/70 to 68/70, exceeding the predeclared 1-percentage-point drop limit. Other five checkpoints have nDCG below baseline. See `COLAB_RESULT_2026-11-06.md`. Checkpoint bytes have not been retrieved independently. The execution instructions below describe the completed experiment and are historical continuation instructions; do not rerun or open test automatically.

## Direct-download bridge — 2026-11-06

The user's Colab account differs from the local rclone Drive account. Use the standalone `colab-launcher-v1/TRAIN431_Direct.ipynb` launcher rather than mounting the source account. Colab URL: https://colab.research.google.com/drive/1alUXGHXubq6SE90GpEYVfKHLvVrDnSWa . Local rclone uploaded the immutable bundle archive; archive SHA256 is `c23eb092b362d53140c8d98481f3dea2723fdb572f88325dba61f77da37f668a`. All 18 manifest entries inside the archive were verified. Anonymous download was tested through Google's confirmation form: HTTP 200 and ZIP signature confirmed. Launcher uses gdown to handle that confirmation, checks archive SHA256, installs pinned dependencies and invokes the existing runner through checked subprocesses. Its code cells parse locally; Colab GPU remains unverified.

Results for this launcher live under `/content/train431-results/<run-id>`, not Drive. The final cell downloads a small JSON report archive. Keep the Colab runtime alive until the selected checkpoint is retrieved; model files are not included in the automatic report download. The pinned bundle-v5 is unchanged. Builder: `tools/data/build_train431_download_notebook.py`.

## Single active path

Run the controlled learning curve from the accepted safeTRAIN431 data. The separate all-case/source-expansion work is parked `HOLD` and is not a prerequisite for this experiment.

- TRAIN derivative: 431 questions / 1,349 pairs.
- Nested editions: S150, S300 and S431.
- Frozen selection set: 70 validation questions, 50 candidates each.
- Reviewed role sidecar: 70/70 rows.
- Locked test: excluded from the bundle and must remain unopened until validation selection is frozen.
- Current contract: `00-contract-v2/contract.json`.
- Current bundle: `01-harness-preflight/bundle-v5/`.
- Current CPU receipt: `01-harness-preflight/cpu-fixture-v5.json`.

The earlier `bundle-v4` and its missing-role HOLD are historical and superseded.

## Authority check

```powershell
py -3.12 -m tools.eval.verify_train431_learning_curve `
  --bundle reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5 `
  --cpu-fixture reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json
```

Expected gate: `PASS_ROLE_AWARE_SELECTION_CONTRACT`, `role_rows=70`, `optimizer_steps=0`, `test_labels_exported=false`.

## Luna execution order

1. Verify the authority check and bundle hashes.
2. Run `gpu-preflight` on Colab T4/L4. Fix environment-only errors and repeat until it passes.
3. Run exactly six candidates: S150/S300/S431 × epoch 1/2, all from the same base revision and seed.
4. Run `select-validation`; use only the frozen validation set and reviewed role metadata.
5. Freeze `selection.json` before any locked-test action.
6. If no candidate passes validation, write `RETAIN_BASELINE` and stop without opening test.
7. If a candidate passes, hand results back for the separate one-time locked-test command. The locked test is not packaged here and Luna must not search for or inspect it.

## Fixed constraints

- No provider/9Router calls.
- No corpus, question, label, split, contract or production changes.
- No hyperparameter search and no extra epochs.
- Do not use bundle-v4 or historical evaluation snapshots.
- Do not treat dependency errors, Colab disconnects or missing output folders as a final outcome; repair and resume the same stage.
- Do not report release readiness from validation alone.

## Allowed stop states

- `RETAIN_BASELINE`: no validation winner; test remains locked.
- `NEEDS_USER_COLAB_RUN`: local work is complete and the only remaining action is for the user to run the prepared notebook on Colab.
- After the later one-time test/export/runtime stages: `RESEARCH_ONLY` or `PASS_RELEASE_CANDIDATE`.

No other status is a completed handoff.
