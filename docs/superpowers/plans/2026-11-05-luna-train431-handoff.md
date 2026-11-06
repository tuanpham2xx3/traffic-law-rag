# Luna handoff — TRAIN431 controlled learning curve

This handoff implements P2–P3 of `2026-11-05-train431-controlled-learning-curve.md`. Read `reports/train431-learning-curve-v1/CURRENT.md` first and obey it as the current checkpoint.

## Deliverable

Produce a hash-bound Colab GPU preflight and the six declared learning-curve runs, then select at most one checkpoint using validation only. Return the exact output directory, receipts, validation table and one of:

- `RETAIN_BASELINE`; or
- `VALIDATION_WINNER_FROZEN` with `selection.json`; or
- `NEEDS_USER_COLAB_RUN` with the exact notebook path and the minimum action the user must perform.

## Commands

Local verification:

```powershell
py -3.12 -m tools.eval.verify_train431_learning_curve --bundle reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5 --cpu-fixture reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json
```

The bundle runner is `reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5/train431_learning_curve.py`. It supports `cpu-fixture`, `gpu-preflight`, `train-all`, and `select-validation`. Use the notebook in the same directory for the Colab run. Do not invent a second runner.

## Non-negotiable safeguards

The test is absent from the bundle. Do not locate it, inspect it or implement final-test in this task. Do not modify data to make a run pass. Do not call any provider. Do not change model, seed, learning rate, batch size, epochs, subset membership or selection thresholds. When an operational error occurs, preserve logs, fix only the environment/runner defect, and resume.
