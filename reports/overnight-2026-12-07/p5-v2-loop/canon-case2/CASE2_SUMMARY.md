# Case 2 Summary (`p5-canon-case2`)

## Session & Seal Status
- **Colab session:** `p5-case2` (`gpu-t4-s-ass1c1-13brmd8qnodkf`, Tesla T4 fallback after `A100`, `H100`, and `L4` timed out at 120s)
- **Colab cleanup:** Stopped (`canon2-sessions.json` = `{}` / `0` sessions)
- **CU balance:** `2469.76 -> 2460.27` (`-9.49` CU across active concurrent swarm sessions)
- **Seals:** `locked_test_read=false`, `model_promoted=false`, `test_open_authorized=false`

## Step 0 & Training Results (Canonical FP32 Init)
- **Step 0 (`Canonical FP32` + `BAAI/bge-reranker-v2-m3`):**
  - `S431`: `431` queries / `6521` candidates, `scale_ratio_canon_over_teacher = 0.756332`
  - `Runtime Replay`: `920` queries / `13800` candidates, `scale_ratio_canon_over_teacher = 1.005125`, `377.99s` on T4
- **Case 2A (`Case2A_HighAnchor_2xS431`):** `lr=6e-6`, `2` epochs, `freeze_layers=0`, `2x` upsampled `S431`, `920 Replay` (`0.80*Canonical + 0.20*BGE-M3`, `replay_anch=0.60`):
  - `epoch1` (`505.75s`, `loss=1.1628`): `MRR=0.8583`, `nDCG=0.8936`, `AllFact=1.0000`, `Gate1=False` (`1` drop: `style:scenario -0.0247`)
  - `epoch2` (`501.04s`, `loss=0.8799`): **`MRR=0.8726`, `nDCG=0.9032`, `AllFact=1.0000`, `Gate1=True`, `0/17` drops**, `v3-val-007={1:1,0:4}`, `v3-val-026={1:1,0:2}`
- **Case 2B (`Case2B_Freeze6`):** `lr=1.5e-5`, `2` epochs, `freeze_layers=6` (`10.80M/117.64M` trainable), `1x S431`, `920 Replay` (`0.75*Canonical + 0.25*BGE-M3`, `replay_anch=0.25`):
  - `epoch1` (`277.79s`, `loss=0.9343`): `MRR=0.8595`, `nDCG=0.8947`, `AllFact=1.0000`, `Gate1=False` (`1` drop: `style:scenario -0.0243`)
  - `epoch2` (`269.18s`, `loss=0.7209`): `MRR=0.8524`, `nDCG=0.8910`, `AllFact=1.0000`, `Gate1=False` (`1` drop: `style:scenario -0.0243`)
- **WiSE-FT Soup Sweep (`lam in {0.40, 0.55, 0.70, 0.85, 1.00}` across 4 checkpoints):**
  - Only `case2-Case2A_HighAnchor_2xS431-ep2-lam100` (`lam=1.00`) cleared Gate 1 in PyTorch (`MRR=0.8726`, `nDCG=0.9032`, `0/17` drops).

## Winning ONNX INT8 Artifact (`winner-onnx/`)
- **Artifact:** `reports/overnight-2026-12-07/p5-v2-loop/canon-case2/winner-onnx/model-int8.onnx` (`388.14 MB`, `406,989,374` bytes, `MatMul`-only dynamic QInt8 per-channel pre-processed)
- **SHA-256 (`model-int8.onnx`):** `879af97d7b2ceb68c2894848bfa65643a4ed154ab2cfea7b7c38f79f59f0fd4b`
- **Gate 1 (`validation70`, ONNX `MatMul` INT8):**
  - `gate1_pass = true` (`SELECT_VALIDATION_WINNER`)
  - `mrr10 = 0.869048` (`> 0.8643`), `ndcg10 = 0.907247` (`> 0.8911`)
  - `all_fact_coverage10 = 1.0` (`70/70`), `document_mismatch10 = 0`, `role_group_drops = 0/17`
  - `delta_ndcg10_ci95 = [+0.002725, +0.033096]` (`mean_delta = +0.016145`)
  - `diag_ranks`: `v3-val-007={1:1, 0:4}`, `v3-val-026={1:1, 0:2}`
  - (`matmul_gather` `112.91 MB` got `MRR=0.8583`, `nDCG=0.8987`, `gate1_pass=false`)
- **Gate 2 (`Expanded90 + P4 + Unseen Slang`, `--skip-v83 --skip-load-test`, 2-vCPU T4):**
  - `unit_recall_at_10 = 0.90613027` (`>= 0.906130` **PASS**)
  - `unit_all_hit_at_10 = 74/87 = 0.85057471` (exact Canonical `74/87`; `eval_gate2.py` threshold `0.850575` differs by `2.87e-7` rounding)
  - `unit_mrr_at_10 = 0.90357599` (`+0.023883` over `0.879693` **PASS**)
  - `unit_ndcg_at_10 = 0.87148842` (`+0.015959` over `0.855529` **PASS**)
  - `answerable_completed = 87/87`, `expected_refusal_preserved = 3/3`, `transition_forbidden_claim_triggered = 0`, `unseen_passed = 16/16`, `reranker_fallback_count = 0`
  - Latency on 2-vCPU T4: `p50=4452.2ms`, `p95=8614.2ms` (`exceeded_5000ms_count=33`) — requires local 12-vCPU `threads=2` confirmation by `prod-verifier`.
