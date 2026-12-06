# Traffic-RAG v1.0 — Overnight Sprint Report (`2026-12-07`)

**Branch:** `feat/overnight-2026-12-07` (branched from `develop` at `e30e9666`; local commits only — `develop` and `main` untouched)  
**Final Decision:** **`RETAIN_BASELINE_WITH_P4_UPGRADES`**  
**Safety & Seals:** `locked_test_read=false` | `model_promoted=false` | `test_open_authorized=false` | `wsl colab sessions` = `0` active | Canonical `models/legal-reranker-int8/model-int8.onnx` SHA-256 unchanged (`6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`)

---

## 1. Executive Summary

- **Direction B (Local P4 Latency & Edge Cases) — PASSED ALL GATES:**
  - **B1 (`38eeb2b8`):** Implemented batched ONNX cross-encoder pair scoring (`score_pairs`), `(text_a, text_b)` deduplication, and dynamic-length batching in `traffic_rag/runtime/onnx_reranker.py` and `traffic_rag/runtime/claim_evidence_union.py`. On `Expanded90`, `exceeded_5000ms_count` dropped from **`6/87` → `0/87`**, `Retrieval+Rerank P95` dropped from **`5691.18 ms` → `2827.30 ms`** (multi-claim slice `P95 = 3499.92 ms`), and `Unit MRR@10` rose from **`0.8682` → `0.8797`** with `0` reranker fallbacks.
  - **B2 (`38095911`):** Resolved all 4 remaining v1.0 edge cases cleanly via general query-understanding / candidate-gating logic (zero hardcoded query-ID workarounds): `Expanded90` `answerable_completed` rose from **`85/87` → `87/87` (`100.00%`)** (`false_refusal=0`, `over_clarification=0`, `expected_refusal_preserved=3/3`, `transition_forbidden_claim_triggered=0/2`), and `Unseen Slang` rose from **`14/16` → `16/16` (`100.00%`)**.
- **Direction A (Colab Pro+ GPU P5 Reranker & Distillation) — `validation70` IMPROVED, `Expanded90` REGRESSED → RETAIN BASELINE:**
  - Ran on Colab Pro+ `Tesla T4` (`A100 → L4 → H100 → T4` fallback) using **`1.39` Compute Units** (`2496.30 → 2494.91`), strictly on `TRAIN431` + `S431`-only BM25 hard candidates (`6,521` pairs, zero validation/Gold/test overlap) with `BAAI/bge-reranker-v2-m3` as teacher.
  - Best distilled student (`A1_3_sharper_distill-epoch1` INT8 at `reports/overnight-2026-12-07/candidate-onnx/model-int8.onnx`, SHA-256 `91fa9a48afcafa6049302e35fbd1fbf085f9932a79a4d8214115adfcdb43c452`) beat the frozen baseline on `validation70`: `MRR@10 = 0.8782` (`+0.0139`), `nDCG@10 = 0.9135` (`+0.0224`), `All-fact@10 = 70/70`, `DocMis@10 = 0`, `17/17` role guards passing.
  - **Crucial independent verifier catch:** When benchmarked end-to-end with P4 on `Expanded90`, `candidate-onnx/model-int8.onnx` regressed vs the canonical baseline (`Unit Recall@10`: `0.8831` vs `0.9061`; `All-Required-Unit Hit@10`: `0.8276` vs `0.8506`; `Unit MRR@10`: `0.7997` vs `0.8797`; `Unit nDCG@10`: `0.7830` vs `0.8555`). Therefore, the canonical INT8 baseline is **retained**, and locked test remains closed.

---

## 2. Phase B — Before / After Verification Table (Canonical INT8 + P4)

Source: `reports/phase4-final-acceptance/summary.json` (before) vs `reports/overnight-2026-12-07/integrated-benchmark/summary.json` (after).

| Metric | v1.0 Baseline (`develop`) | Overnight Integrated (`feat/overnight-2026-12-07`) | Delta |
|---|---:|---:|---:|
| `Expanded90` `exceeded_5000ms_count` | `6/87` | **`0/87`** | **`-6`** |
| `Expanded90` Retrieval+Rerank `P95` | `5691.18 ms` | **`2827.30 ms`** | **`-2863.88 ms (-50.3%)`** |
| `Expanded90` Multi-claim slice (`n=9`) `P95` | `>5000 ms` (`6/9`) | **`3499.92 ms`** (`0/9`) | **All `<5s`** |
| `Expanded90` `Unit Recall@10` | `0.9061` | **`0.906130`** | Preserved |
| `Expanded90` `All-Required-Unit Hit@10` | `0.8506` (`74/87`) | **`0.850575`** (`74/87`) | Preserved |
| `Expanded90` `Unit MRR@10` | `0.8682` | **`0.879693`** | **`+0.0115`** |
| `Expanded90` `Unit nDCG@10` | `0.8487` | **`0.855529`** | **`+0.0068`** |
| `Expanded90` `answerable_completed` | `85/87` (`97.70%`) | **`87/87` (`100.00%`)** | **`+2`** (`0` false refusal, `0` over-clarification) |
| `Expanded90` `expected_refusal_preserved` | `3/3` | **`3/3`** | Preserved |
| `Expanded90` `transition_forbidden_claim_triggered` | `0/2` | **`0/2`** | Preserved |
| `Unseen Slang` suite | `14/16` (`87.50%`) | **`16/16` (`100.00%`)** | **`+2`** (`12/12` answerable, `4/4` OOS) |
| Load Test (`1w / 5w / 10w`, `0` errors) `P95` | `3492.68 / 7210.82 / 12069.64 ms` | **`2403.21 / 4715.44 / 8234.63 ms`** | Faster across all levels |
| `reranker_fallback_count` | `0` | **`0`** | Preserved |

### Automated Test & Verification Suite (All Green)
- `powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -VerifyOnly`: **4/4 PASS** (`Python 3.12.10`, `node v24.22.3`, corpus valid, 6/6 canonical ONNX SHA-256 verified).
- `py -3.12 -B -m tools.eval.verify_train431_learning_curve --bundle reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5 --cpu-fixture reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json`: **`PASS_ROLE_AWARE_SELECTION_CONTRACT`**, `role_rows=70`, `optimizer_steps=0`, `test_labels_exported=false`.
- Backend acceptance `pytest` (6 files): **`111 passed in 28.09s`** (`tests/test_claim_evidence_union.py`, `tests/test_p4_runtime_integration.py`, `tests/test_phase2_refusal_and_transition_fixes.py`, `tests/test_phase3_packaging.py`, `tests/test_phase4_benchmark.py`, `tests/test_traffic_rag_runtime_api.py`).
- Frontend (`Node v22.17.0`): `npm.cmd test` (**16 files / 127 passed**), `npm.cmd run lint` (`oxlint` **0 errors / 0 warnings**), `npm.cmd run build` (`tsc -b && vite build` **PASS**).

---

## 3. Phase A — Colab Pro+ GPU P5 Run Log

- **Colab Hardware:** `Tesla T4` (`gpu-t4-s-use1c0-11jj3xfclycpt`, fallback `A100 → L4 → H100 → T4`).
- **CU Balance:** `2496.30` before → `2494.91` after (**`1.39` CU spent**); `wsl colab sessions` = `No active sessions found on server`.
- **Detail report:** [`reports/overnight-2026-12-07/colab-p5/DIRECTION_A_REPORT.md`](colab-p5/DIRECTION_A_REPORT.md).

### Validation70 Results (17 Role-Group Guards)

| Run / Model | MRR@10 | nDCG@10 | All-fact@10 | DocMis@10 | Role Gate | `v3-val-007` `{f1,f0}` | `v3-val-026` `{f1,f0}` |
|---|---:|---:|---:|---:|---|---|---|
| Base PyTorch (frozen) | `0.8643` | `0.8911` | `70/70` | `0` | baseline | `{'1': 1, '0': 6}` | `{'1': 1, '0': 4}` |
| Teacher zero-shot (`BAAI/bge-reranker-v2-m3`) | `0.8862` | `0.9323` | `70/70` | `0` | `RETAIN_BASELINE` | `{'1': 1, '0': 4}` | `{'1': 1, '0': 2}` |
| `A1_1_listkl-epoch1` | `0.8714` | `0.9052` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | `{'1': 1, '0': 8}` | `{'1': 1, '0': 4}` |
| `A1_1_listkl-epoch2` | `0.8719` | `0.9066` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | `{'1': 1, '0': 7}` | `{'1': 1, '0': 4}` |
| `A1_2_marginmse-epoch1` | `0.8714` | `0.9070` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | `{'1': 1, '0': 10}` | `{'1': 1, '0': 4}` |
| `A1_2_marginmse-epoch2` | `0.8714` | `0.9092` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | `{'1': 1, '0': 8}` | `{'1': 1, '0': 4}` |
| `A1_3_sharper_distill-epoch1` | `0.8786` | `0.9153` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | `{'1': 1, '0': 10}` | `{'1': 1, '0': 4}` |
| `A1_3_sharper_distill-epoch2` | `0.8738` | `0.9125` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | `{'1': 1, '0': 8}` | `{'1': 1, '0': 4}` |
| `A2_1_pairmargin_rankanchor-epoch1` | `0.8714` | `0.8995` | `69/70` | `0` | `RETAIN_BASELINE` (0 drops) | `{'1': 1, '0': 11}` | `{'1': 1, '0': 4}` |
| `A2_1_pairmargin_rankanchor-epoch2` | `0.8714` | `0.9006` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | `{'1': 1, '0': 10}` | `{'1': 1, '0': 4}` |
| `A2_2_hybrid_lowlr-epoch1` | `0.8643` | `0.8955` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | `{'1': 1, '0': 8}` | `{'1': 1, '0': 4}` |
| `A2_2_hybrid_lowlr-epoch2` | `0.8643` | `0.8974` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | `{'1': 1, '0': 6}` | `{'1': 1, '0': 4}` |
| `A1_3_epoch1` FP32 ONNX | `0.8786` | `0.9153` | `70/70` | `0` | `SELECT_VALIDATION_WINNER` (0 drops) | — | — |
| `A1_3_epoch1` INT8 ONNX (`model-int8.onnx`) | **`0.8782`** | **`0.9135`** | **`70/70`** | **`0`** | **`SELECT_VALIDATION_WINNER`** (0 drops) | `{'1': 1, '0': 9}` | `{'1': 1, '0': 4}` |

### Direction A3: ONNX Parity & End-to-End P4 Comparison (`candidate-onnx` vs Canonical Baseline)
- **PyTorch ↔ FP32 ONNX:** `max_abs_diff = 1.96e-5`, `min_spearman = 1.0`, `top1_agreement = 1.0`.
- **INT8 ONNX vs FP32 ONNX (`validation70`, `rust_tok`, `bs=4`):** `mean_spearman = 0.9857`, `min_spearman = 0.9309`, `top1_agreement = 0.9571`, `mean_top10_jaccard = 0.8891`, `P50 = 3575.06 ms`, `P95 = 4631.63 ms`.
- **End-to-End P4 on `Expanded90` (`reports/overnight-2026-12-07/candidate-onnx-p4-benchmark/summary.json`):**
  - `Unit Recall@10`: `0.883142` vs Canonical **`0.906130`** (`-0.0230`)
  - `All-Required-Unit Hit@10`: `0.827586` vs Canonical **`0.850575`** (`-0.0230`)
  - `Unit MRR@10`: `0.799745` vs Canonical **`0.879693`** (`-0.0799`)
  - `Unit nDCG@10`: `0.783002` vs Canonical **`0.855529`** (`-0.0725`)
  - `Retrieval+Rerank P95`: `2978.30 ms` (`0/87 >5s`), `answerable_completed = 87/87`, `Unseen Slang = 16/16`.
  - **Conclusion:** Distilled `A1_3_epoch1` over-specialized toward `S431`/`validation70`-style phrasing and lost zero-shot calibration on broader `Expanded90` statutory retrieval. Retaining canonical `models/legal-reranker-int8/model-int8.onnx` is the scientifically sound choice.

---

## 4. Commits on `feat/overnight-2026-12-07`

- `38eeb2b8` — `perf(p4): batch ONNX cross-encoder scoring and dedup claim-candidate pairs`
- `38095911` — `fix(p2/p4): resolve remaining 4 Expanded90 and Unseen Slang edge cases`
- Report & reproducible scripts commit on `feat/overnight-2026-12-07` (heavy local `.onnx` / `tokenizer.json` / `train431_teacher_cache.jsonl` artifacts stay untracked/excluded locally).

---

## 5. Recommended Morning Action

1. Review `git diff develop..feat/overnight-2026-12-07` (`traffic_rag/` + `tests/` + `reports/overnight-2026-12-07/OVERNIGHT_REPORT.md`).
2. Merge Direction B (`feat/overnight-2026-12-07`) into `develop` when ready — it delivers `0/87` P4 CPU timeouts (`P95 = 2.83s`), `87/87` `Expanded90`, `16/16` `Unseen Slang`, and `111/111` backend + `127/127` frontend tests green.
3. Keep `models/legal-reranker-int8/model-int8.onnx` as canonical (`RETAIN_BASELINE_WITH_P4_UPGRADES`) and keep locked test closed (`locked_test_read=false`). If pursuing P5 further later, expand `TRAIN` coverage/hard-negative diversity beyond `456` `S431` passages before re-testing `Expanded90`.
