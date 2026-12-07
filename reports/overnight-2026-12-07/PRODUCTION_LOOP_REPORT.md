# Traffic-RAG v1.0 → v1.1 — Production Threshold Loop Report (`2026-12-07`)

**Branch:** `feat/overnight-2026-12-07` (local commits only; `develop` at `e30e9666` and `main` at `2b82c510` untouched)  
**Seals & Safety:** `locked_test_read=false` | `model_promoted=false` | `test_open_authorized=false` | `wsl colab sessions` = `0` active across all 6 CLI configs | Canonical `models/legal-reranker-int8/model-int8.onnx` untouched (`sha256=6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052`)

---

## 1. Executive Decision Summary

| Track | Verdict | Key Outcome |
|---|---|---|
| **Track 1: Live LLM & Production Readiness v1.1** (`c362be6d` + full 90/90 Live Gemini) | **`READY_FOR_PRODUCTION_V1_1`** | Fixed 3 live-runtime bugs (`gemini.py`, `runtime/__init__.py`, `legal_candidate_gate.py`); **134/134** BE pytest, **127/127** FE Vitest, `oxlint` 0/0, `vite build` PASS; Defense Demo **`6/6`**, Unseen Slang **`16/16`**, Full `Expanded90` Live Gemini **`85/87 (97.70%)`** completed (`3/3` OOS, `0/2` transition forbidden, `0` ungrounded citations, `0` provider errors); local `uvicorn` API + `/viewer` smoke PASS |
| **Track 2: Reranker P5 Dual-Gate Loop** (`candidate-onnx-v2/` vs Canonical) | **`CANDIDATE_V2_READY_FOR_LOCKED_TEST_REVIEW` (with `MatMul`-only CPU latency trade-off)** | **`Case2A_HighAnchor_2xS431-ep2-lam100`** (`388.14 MB` `MatMul`-only INT8) **cleared BOTH quality gates simultaneously**: Gate 1 (`val70`) `70/70`, `MRR=0.8690`, `nDCG=0.9072`, `0/17` role drops; Gate 2 (`Expanded90+P4`) `Unit Recall=0.906130`, `Hit@10=74/87 (0.850575)`, **`Unit MRR=0.903576` (`+0.0239` vs Canonical)**, **`Unit nDCG=0.871670` (`+0.0161`)**, `87/87`, `16/16`, `P95=4869.51 ms (<5s)`. Runner-up `c4-R1-lam035` also cleared both quality gates (`val70 MRR=0.8714`, `Expanded90 MRR=0.9017`). Trade-off: `3/87` multi-claim queries exceed `5000 ms` on `threads=2` local CPU (`multi_claim P95=6429.31 ms` vs Canonical `113 MB` `0/87` and `3499.92 ms`). |

---

## 2. Track 1 — Live LLM End-to-End Verification & Production Fixes

Source: [`reports/overnight-2026-12-07/live-llm-eval/LIVE_PROD_REPORT.md`](live-llm-eval/LIVE_PROD_REPORT.md) and [`live_summary.json`](live-llm-eval/live_summary.json).

### Live Gemini Suites (`gemini-3.1-flash-lite`, Canonical INT8 + Direction B P4)
| Suite | Total | Passed / Completed | OOS Refused | Transition Forbidden | Ungrounded / Guard / Provider Errors | E2E Latency (`P50 / P95`) |
|---|---:|---:|---:|---:|---:|---|
| Defense Demo | `6` | **`6/6` (`100%`)** (`4/4` answerable) | `2/2` | `—` | `0 / 0 / 0` | `9.99 ms / 3544.36 ms` |
| Unseen Slang | `16` | **`16/16` (`100%`)** (`12/12` answerable) | `4/4` | `—` | `0 / 0 / 0` | `2837.37 ms / 9707.85 ms` |
| `Expanded90` Stratified Slice | `30` | **`30/30` (`100%`)** (`27/27` answerable) | `3/3` | `0/2` | `0 / 0 / 0` | `19.08 ms / 5866.07 ms` |
| **Full `Expanded90` (`90/90` resumed)** | `90` | **`87/90` (`96.67%`)** (`85/87 = 97.70%` answerable) | **`3/3`** | **`0/2`** | **`0 / 0 / 0`** | `2886.46 ms / 19847.74 ms` (incl. paced RPM backoff) |

### 3 Production Bugs Fixed in `c362be6d` (All Covered by Regression Tests)
1. [`traffic_rag/runtime/gemini.py`](../../traffic_rag/runtime/gemini.py): Classify HTTP `400 API_KEY_INVALID` as `invalid_api_key` and rotate/cooldown invalid keys instead of stalling the key pool ([`tests/test_gemini_runtime.py`](../../tests/test_gemini_runtime.py)).
2. [`traffic_rag/runtime/__init__.py`](../../traffic_rag/runtime/__init__.py): Map pre-rebuild reviewed-contract chunk IDs onto active corpus IDs via `_resolve_corpus_chunk_ids` ([`tests/test_traffic_rag_runtime_api.py`](../../tests/test_traffic_rag_runtime_api.py)).
3. [`traffic_rag/runtime/legal_candidate_gate.py`](../../traffic_rag/runtime/legal_candidate_gate.py): Exempt query-echoed calendar dates and `năm YYYY` temporal labels in non-quantity context ([`tests/test_candidate_reference_numbers.py`](../../tests/test_candidate_reference_numbers.py)).
4. **Local `uvicorn` (`127.0.0.1:8011`) Smoke Check:** `/health/live` (`200`), `/health/ready` (`200`, `warmed=true`), `/api/chat` live Gemini (`200`), `/v1/citations/resolve` (`2/2` resolved with `pdf_url` + `/viewer?citation=...`), then terminated cleanly with port `8011` verified closed.

---

## 3. Track 2 — Reranker P5 Dual-Gate Loop (Colab Pro+ GPU)

- **Colab Balance:** `2494.91` (start of Track 2 loop) → `2460.04` CU (`34.87` CU spent across all parallel A100/L4/T4 tracks; `Active assignments: 0`, `Usage rate: 0.00/hr`).
- **Root-Cause Discovery:**
  1. `Iter 0` (`A1_3` FP32): regressed on `Expanded90` (`Unit MRR=0.8091`, `Recall=0.8831`) → proved **catastrophic forgetting** on runtime domains (`TT-79`, `TT-65`, `LUAT-35/36`), not INT8 quantization alone.
  2. `Iter 1` & `Iter 2` (`bundle-v5/base-model` provenance): `bundle-v5/base-model` (`mmarco-mMiniLMv2`) natively scored only `0.8755 Recall / 0.7616 MRR` on `Expanded90` (while Canonical INT8 scored `0.9061 / 0.8797` on `Expanded90` and `0.7728 / 69/70` on `val70`). `BGE-M3`-only Replay (`R1-epoch2`) reached `0.8905 MRR` on `val70` but stopped at `0.8831 Recall / 0.8479 MRR` on `Expanded90`, and `Iter 3` (`base-model` + Dual-Teacher) peaked at `0.8889 Recall / 0.8638 MRR`.
  3. **Breakthrough (`Canonical FP32` Initialization + Replay + WiSE-FT Bridge):** Initializing directly from `Canonical FP32` (`getlink:TRAIN_COLAB/traffic-rag-reranker-v2/output/model/model.safetensors`, zero `bundle/` access) and training with strong Canonical anchoring + `S431` (`BGE-M3`) produced **two candidates that cleared BOTH Gate 1 (`val70`) AND Gate 2 (`Expanded90 + P4`) quality thresholds**:

### Iteration & Candidate Comparison Table

| Candidate / Run | Gate 1 `val70` (`MRR / nDCG / Fact / Drops`) | Gate 2 `Expanded90+P4` (`Rec@10 / Hit@10 / MRR@10 / nDCG@10`) | `87/87` & `16/16` | CPU Latency (`P95`, `>5s`) | Status |
|---|---:|---:|---|---|---|
| **Canonical Baseline INT8** (`112.76 MB`, `models/legal-reranker-int8/`) | `0.7728 / 0.8309 / 69/70 / 15` | `0.9061 / 0.8506 (74/87) / 0.8797 / 0.8555` | `87/87`, `16/16` | **`2827.30 ms` (`0/87`)** | Production baseline |
| `bundle-v5/base-model` (`MatMul` INT8) | `0.8643 / 0.8936 / 70/70 / 0` | `0.8755 / 0.8161 / 0.7616 / —` | `—` | `—` | Fails Gate 2 |
| `Iter 2 R1-epoch2` (`MatMul` INT8) | **`0.8905 / 0.9229 / 70/70 / 0`** | `0.8831 / 0.8276 / 0.8479 / 0.8208` | `87/87`, `16/16` | `10836 ms` (contention) | Fails Gate 2 |
| `Iter 3 I3C-epoch2` (`MatMul` INT8) | `0.8762 / 0.9114 / 70/70 / 0` | `0.8889 / 0.8391 / 0.8638 / 0.8346` | `87/87`, `16/16` | `3669 ms` (L4 `t=6`) | Fails Gate 2 |
| `Case 3` Multi-Teacher (`Canon+BGE+Jina`) | `0.8595 / 0.8936 / 70/70 / 1` | `—` | `—` | `—` | Fails Gate 1 |
| **`C4 c4-R1-lam035`** (`65% Canon + 35% R1`, `MatMul` INT8, runner-up) | **`0.8714 / 0.9060 / 70/70 / 0`** | **`0.9061 / 0.8506 (74/87) / 0.9017 / 0.8682`** | `87/87`, `16/16` | `2342.2 ms` (L4 `t=6`) | Dual-gate quality PASS |
| **`Case 2A` (`candidate-onnx-v2/model-int8.onnx`, `388.14 MB` `MatMul` INT8)** — **Verified Locally** | **`0.8690 / 0.9072 / 70/70 / 0`** (`ci95=[+0.0027,+0.0331]`) | **`0.906130 / 0.850575 (74/87) / 0.903576 / 0.871670`** | **`87/87`, `16/16`** | **`4869.51 ms` (`3/87 >5s`, local `t=2`)** | **Selected #1 candidate (`+0.0239 MRR` vs Canonical)** |

---

## 4. Independent Final Verification (`@prod-verifier` `#298`)

- `powershell -ExecutionPolicy Bypass -File scripts\verify_and_run_local.ps1 -VerifyOnly`: **PASS (4/4)**
- `py -3.12 -B -m tools.eval.verify_train431_learning_curve --bundle reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5 --cpu-fixture reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json`: **`PASS_ROLE_AWARE_SELECTION_CONTRACT`**, `test_labels_exported=false`
- Backend pytest (8 acceptance + Track 1 regression files): **`134 passed in 37.21s`**
- Frontend (`Node v22.17.0`): `npm.cmd test` **16 files / 127 passed**, `oxlint` **0 warnings / 0 errors**, `npm.cmd run build` **PASS**
- Independent Local CPU (`threads=2`) benchmark of `reports/overnight-2026-12-07/candidate-onnx-v2/model-int8.onnx` (`reports/overnight-2026-12-07/p5-v2-verified/summary.json`): `Unit Recall@10=0.906130`, `Hit@10=0.850575 (74/87)`, `Unit MRR@10=0.903576`, `Unit nDCG@10=0.871670`, `87/87`, `3/3`, `0/2`, `16/16`, `0` fallbacks, `P50=2469.46 ms`, `P95=4869.51 ms`, `exceeded_5000ms_count=3/87` (`multi_claim P95=6429.31 ms`), Load test (`1w/5w/10w`) **`0` errors** (Peak RSS `1137.56 / 1807.22 / 2534.53 MB`).
- Hygiene checks: `wsl colab sessions` = `0` across all 6 configs; port `8011` closed; secret scan `0` hits across `689` files; `git diff develop..HEAD` touches `0` frozen assets.

---

## 5. Recommended Next Decisions for User

1. **Immediate Production Release (v1.1):** Merge Direction B (`38eeb2b8`, `38095911`) + Track 1 Live LLM fixes (`c362be6d`) into `develop` → `main` with the **Canonical `113 MB` INT8 baseline** (`0/87 >5s`, `P95 = 2.83s`, `97.70%` live Gemini completion, `0` ungrounded citations).
2. **Optional Reranker Upgrade (`candidate-onnx-v2`):** Both `Case2A` (`reports/overnight-2026-12-07/candidate-onnx-v2/model-int8.onnx`) and `c4-R1-lam035` (`reports/overnight-2026-12-07/p5-v2-loop/canon-bridge/winner-onnx/model-int8.onnx`) are ready for your explicit approval to run the **one-time locked test (`100` queries)**. Note before promoting `388.14 MB` `MatMul`-only INT8 to CPU production: either run with `TRAFFIC_RAG_RERANKER_THREADS=4` / `MAX_LATENCY_MS=8000` (since `threads=2` had `3/87` multi-claim queries at `~6.4s` vs `P95=4.87s`), or deploy on a 4+ vCPU node.
