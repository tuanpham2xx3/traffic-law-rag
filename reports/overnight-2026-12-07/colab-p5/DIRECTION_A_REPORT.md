# Direction A (Colab Pro+ GPU P5 Reranker & Distillation) Report

**Verdict:** `CANDIDATE_READY_FOR_LOCKED_TEST_REVIEW`
**Seals:** `locked_test_read=false`, `model_promoted=false`, `test_open_authorized=false`, canonical `models/legal-reranker-int8/model-int8.onnx` untouched.

## 1. Colab Compute & Safety

- **GPU:** `Tesla T4` (`gpu-t4-s-use1c0-11jj3xfclycpt`) after `A100 -> L4 -> H100 -> T4` fallback.
- **Compute Units:** `2496.30` before -> `2494.91` after (**`1.39` CU spent**).
- **Sessions at completion:** `No active sessions found on server` (`0` leaked VMs).
- **Training data:** Strictly `bundle-v5/S431` (431 queries) + BM25 hard candidates mined exclusively from the 456 unique S431 passages (`6,521` pairs, max 330 tokens, zero truncation, zero validation70/Gold/test overlap).
- **Teacher:** `BAAI/bge-reranker-v2-m3` (`scale_ratio=0.9687`), scored on TRAIN431 only for distillation targets.

## 2. Validation70 Run Table (All 17 Role Groups Checked)

| Run / Model | MRR@10 | nDCG@10 | All-fact@10 | DocMis@10 | Role Gate (17 groups) | Drops | `v3-val-007` `{f1, f0}` | `v3-val-026` `{f1, f0}` |
|---|---:|---:|---:|---:|---|---:|---|---|
| Base PyTorch (frozen) | 0.8643 | 0.8911 | 70/70 (1.0000) | 0 | baseline | — | {'1': 1, '0': 6} | {'1': 1, '0': 4} |
| Teacher zero-shot (`BAAI/bge-reranker-v2-m3`) | 0.8862 | 0.9323 | 70/70 (1.0000) | 0 | RETAIN_BASELINE | n/a | {'1': 1, '0': 4} | {'1': 1, '0': 2} |
| `A1_1_listkl-epoch1` | 0.8714 | 0.9052 | 70/70 (1.0000) | 0 | SELECT_VALIDATION_WINNER | 0 | {'1': 1, '0': 8} | {'1': 1, '0': 4} |
| `A1_1_listkl-epoch2` | 0.8719 | 0.9066 | 70/70 (1.0000) | 0 | SELECT_VALIDATION_WINNER | 0 | {'1': 1, '0': 7} | {'1': 1, '0': 4} |
| `A1_2_marginmse-epoch1` | 0.8714 | 0.9070 | 70/70 (1.0000) | 0 | SELECT_VALIDATION_WINNER | 0 | {'1': 1, '0': 10} | {'1': 1, '0': 4} |
| `A1_2_marginmse-epoch2` | 0.8714 | 0.9092 | 70/70 (1.0000) | 0 | SELECT_VALIDATION_WINNER | 0 | {'1': 1, '0': 8} | {'1': 1, '0': 4} |
| `A1_3_sharper_distill-epoch1` | 0.8786 | 0.9153 | 70/70 (1.0000) | 0 | SELECT_VALIDATION_WINNER | 0 | {'1': 1, '0': 10} | {'1': 1, '0': 4} |
| `A1_3_sharper_distill-epoch2` | 0.8738 | 0.9125 | 70/70 (1.0000) | 0 | SELECT_VALIDATION_WINNER | 0 | {'1': 1, '0': 8} | {'1': 1, '0': 4} |
| `A2_1_pairmargin_rankanchor-epoch1` | 0.8714 | 0.8995 | 69/70 (0.9857) | 0 | RETAIN_BASELINE | 0 | {'1': 1, '0': 11} | {'1': 1, '0': 4} |
| `A2_1_pairmargin_rankanchor-epoch2` | 0.8714 | 0.9006 | 70/70 (1.0000) | 0 | SELECT_VALIDATION_WINNER | 0 | {'1': 1, '0': 10} | {'1': 1, '0': 4} |
| `A2_2_hybrid_lowlr-epoch1` | 0.8643 | 0.8955 | 70/70 (1.0000) | 0 | SELECT_VALIDATION_WINNER | 0 | {'1': 1, '0': 8} | {'1': 1, '0': 4} |
| `A2_2_hybrid_lowlr-epoch2` | 0.8643 | 0.8974 | 70/70 (1.0000) | 0 | SELECT_VALIDATION_WINNER | 0 | {'1': 1, '0': 6} | {'1': 1, '0': 4} |
| **`A1_3_epoch1` FP32 ONNX** | 0.8786 | 0.9153 | 70/70 (1.0000) | 0 | `SELECT_VALIDATION_WINNER` | 0 | — | — |
| **`A1_3_epoch1` INT8 ONNX (`model-int8.onnx`, 112.96 MB)** | **0.8782** | **0.9135** | **70/70 (1.0000)** | **0** | **`SELECT_VALIDATION_WINNER`** | **0** | `{'1': 1, '0': 9}` | `{'1': 1, '0': 4}` |

## 3. Direction A3: ONNX Export, Parity & CPU Latency

- **PyTorch -> FP32 ONNX parity:** `max_abs_diff = 1.96e-5`, `mean_abs_diff = 2.11e-6`, `min_spearman = 1.0`, `top1_agreement = 1.0`, `top10_jaccard = 1.0`.
- **Quantization method:** `quant_pre_process(..., skip_symbolic_shape=True)` + `quantize_dynamic(..., weight_type=QInt8, per_channel=True, op_types_to_quantize=['MatMul', 'Gather'])` (`112.96 MB`, SHA-256 `91fa9a48afcafa6049302e35fbd1fbf085f9932a79a4d8214115adfcdb43c452`).
- **INT8 ONNX vs FP32 parity (`rust_tok`, `batch_size=4`):** `mean_abs_diff = 0.1717`, `max_abs_diff = 1.1105`, `mean_spearman = 0.9857`, `min_spearman = 0.9309`, `top1_agreement = 0.9571`, `mean_top10_jaccard = 0.8891`.
- **nDCG@10 bootstrap vs PyTorch baseline:** `mean_delta = +0.0224`, 95% CI `[+0.0095, +0.0384]` (`5000` resamples).
- **CPU Latency (50 candidates/query, `threads=2, bs=4`):** Candidate INT8 `P50 = 3575.06 ms`, `P95 = 4631.63 ms` (vs baseline INT8 `P50 = 3629.17 ms`, `P95 = 4741.53 ms`).

## 4. Artifact Paths

- Candidate ONNX derivative: `reports/overnight-2026-12-07/candidate-onnx/` (`model-int8.onnx`, `model-fp32.onnx`, `MANIFEST.json`, `int8_mg_report.json`, `onnx_parity_report.json`, tokenizer files).
- Winning PyTorch checkpoint: `reports/overnight-2026-12-07/colab-p5/checkpoints/A1_3_sharper_distill-epoch1/` (and backup `epoch2/`).
- Run metrics & Step 0 cache: `reports/overnight-2026-12-07/colab-p5/runs_extracted/`, `step0_summary.json`, `train431_teacher_cache.jsonl`, `gpu-preflight.json`, `DIRECTION_A_SUMMARY.json`.
- Helper scripts: `reports/overnight-2026-12-07/scripts/`.
