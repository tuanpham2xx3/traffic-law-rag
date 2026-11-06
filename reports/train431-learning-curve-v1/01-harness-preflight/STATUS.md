# TRAIN431 controlled learning curve — implementation checkpoint

> **SUPERSEDED:** This file records the historical bundle-v4 role-label HOLD. Current execution authority is `../CURRENT.md`; use `bundle-v5/` with `../00-contract-v2/contract.json`. Its verifier returns `PASS_ROLE_AWARE_SELECTION_CONTRACT` with 70 role rows, zero optimizer steps and no exported test labels.

Date: 2026-11-05

## Completed

- P0 experiment contract: `../00-contract/contract.json`; validates the READY_TO_TRAIN authority, frozen evaluation snapshot, parent bundle hashes, S150/S300/S431 nested subsets, 70 validation queries and absence of test labels from the training bundle.
- P1 harness: `bundle-v4/` is the current immutable Colab bundle (17 files, 502,794,137 bytes). It contains the pinned model/tokenizer, S150/S300/S431, validation only, the runner, notebook, README and contract. Earlier bundle/bundle-v2/bundle-v3 folders are superseded build attempts; use v4 only.
- Runner actions: `cpu-fixture`, `gpu-preflight`, `train-all`, `select-validation`. Training requires CUDA; CPU mode cannot silently start training. Baseline and all six trained checkpoints are evaluated against the same frozen 70x50 validation pools. Selection never reads test data.
- Metrics: MRR@10 first SUPPORTS_ALL; graded nDCG@10; all-fact coverage@10; fully-supported fact recall@10/@20; document mismatch@10; per-query and macro results; paired query bootstrap with fixed seed.
- Output binding: manifest hashes, create-only outputs, checkpoint receipts, complete validation score coverage, test-exclusion checks and a separate read-only verifier.
- Tests: `py -3.12 -m pytest tests/test_train431_learning_curve.py -q` — 9 passed. Python compile passed. CPU fixture covers all 70 queries/3,500 candidates; verifier passed; optimizer steps=0.
- Existing TRAIN431/432 regression selection: `py -3.12 -m pytest tests -q -k "train432 or train431"` — 85 passed, 5,538 deselected.

## Gate still closed

The frozen validation rows do not contain authoritative topic/risk labels. The harness does not infer them from question wording. Per the predeclared selection gate, `select-validation` returns `HOLD_MISSING_TOPIC_RISK_LABELS` until a reviewed evaluation revision provides those labels. Therefore do not spend Colab GPU time on the six training runs yet; first add and review those labels in a new evaluation derivative, then rebuild/re-freeze the contract and bundle.

Colab GPU preflight has not run. No optimizer step, provider call, test opening, model promotion or production change occurred. The next executable task is the reviewed topic/risk label augmentation and contract revision; after its verification, run Colab GPU preflight, then the six runs.

The executable plan for that augmentation is `docs/superpowers/plans/2026-11-05-train431-question-role-stratification.md`. It separates immutable process roles from topic, diagnostic role, difficulty and legal-risk labels; TRAIN, validation, locked test, exposed regression and engineering fixtures cannot be interchanged.

## Immutable artifacts

- Contract: `reports/train431-learning-curve-v1/00-contract/`
- Current Colab package: `reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4/`
- CPU fixture: `reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v4.json`
- Read-only verifier command:

```powershell
py -3.12 -m tools.eval.verify_train431_learning_curve --bundle reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4 --cpu-fixture reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v4.json
```
