# Báo Cáo Tổng Kết End-to-End: Traffic-RAG `v1.0 → v1.1.0` (`2026-12-07`)

**Nhánh phát triển:** `feat/overnight-2026-12-07` → hợp nhất Git Flow cục bộ vào `develop` và `main` (tag `v1.1.0`)  
**Phạm vi:** Tối ưu CPU ONNX P4 & sửa 4 ca biên (`38eeb2b8`, `38095911`), kiểm chứng Live Gemini E2E & sửa lỗi runtime (`c362be6d`), vòng lặp P5 Reranker trên Colab Pro+ GPU, mở **Locked Test 1 lần chính thức (`test_open_count = 1`)**, benchmark tài nguyên VPS P6, cập nhật tài liệu, chạy đủ 4 cổng kiểm chứng phát hành và đóng release `v1.1.0`.  
**An toàn & niêm phong:** Không chỉnh sửa `models/legal-reranker-int8/`, `data/laws/unified37/v1/`, `data/laws/runtime/corpus/current/`, `bundle-v5/`, `13-frozen-context-evaluation-v2/`; không làm rò rỉ `.env`, `config/gemini.keys.env` hoặc khóa riêng; `wsl colab sessions` = `0` phiên hoạt động; cổng `8011` đã đóng.

---

## 1. Kết luận Điều hành (Executive Verdict)

| Hạng mục | Kết quả / Trạng thái | Quyết định |
|---|---|---|
| **Bản phát hành Production (`v1.1.0`)** | **`READY_FOR_PRODUCTION_V1_1`** | **Phát hành `v1.1.0` với Canonical ONNX INT8 (`112.76 MB`)** + **Direction B** (P4 batched/dedup ONNX + 4 edge cases) + **Track 1 Live Gemini fixes**. Toàn bộ BE (`134/134`), FE (`127/127`, `oxlint 0/0`, `vite build`), `VerifyOnly` và `bundle-v5` contract đều **PASS**. |
| **Đánh giá thay thế Reranker P5 (`Case2A_HighAnchor_2xS431-ep2-lam100`)** | **`RESEARCH_ONLY`** (sau Locked Test 1 lần, `test_open_count=1`) | Bản distill `Case2A` INT8 (`388.14 MB`, `candidate-onnx-v2/model-int8.onnx`) vượt chuẩn trên `validation70` (`70/70`), vượt `Expanded90+P4` (`Unit MRR@10 = 0.903576`) và **thắng áp đảo `Canonical INT8` trên Locked Test 100 câu** (`nDCG@10`: **`0.882806`** vs `0.816729`, `100/100` vs `98/100`). Tuy nhiên, khi đối chiếu `bundle-v5/base-model` (`0.880283`), `locked_test_gate_vs_base` **FAIL** vì `CI95` cận dưới = **`-0.017987 < -0.01`** và tụt `>0.02` ở 2 nhóm `source_edition` (`ND-166-2024`: `-0.022336`, `TT-155-2025-BTC`: `-0.034749`). Do đó **giữ `Case2A` ở trạng thái `RESEARCH_ONLY`** và giữ nguyên Canonical `112.76 MB` INT8 cho production `v1.1.0`. |

---

## 2. So sánh Hiệu năng Hệ thống: `v1.0` Baseline vs `v1.1.0` Production

Dữ liệu đối chiếu trực tiếp giữa [`reports/phase4-final-acceptance/summary.json`](../phase4-final-acceptance/summary.json) (`v1.0`), [`reports/overnight-2026-12-07/integrated-benchmark/summary.json`](integrated-benchmark/summary.json) (`v1.1` Canonical INT8 + Direction B) và [`reports/overnight-2026-12-07/live-llm-eval/live_summary.json`](live-llm-eval/live_summary.json) (Track 1 Live Gemini).

| Nhóm chỉ số | `v1.0` Baseline | `v1.1.0` Production (Canonical INT8 + P4/Track 1) | Chênh lệch / Ghi chú |
|---|---:|---:|---|
| **Expanded90 P4 (`n=87`, CPU `threads=2`)** | | | |
| — `Unit Recall@10` | `0.906130` | **`0.906130`** | Giữ nguyên ngưỡng đỉnh truy hồi |
| — `All-Required-Unit Hit@10` | `0.850575` (`74/87`) | **`0.850575`** (`74/87`) | Ổn định |
| — `Unit MRR@10` | `0.868199` | **`0.879693`** | **`+0.011494`** |
| — `Unit nDCG@10` | `0.848685` | **`0.855529`** | **`+0.006844`** |
| — Độ trễ `Retrieval+Rerank P50 / P95` | `1609.83 / 5691.18 ms` | **`1677.74 / 2827.30 ms`** | **`P95` giảm `-50.32%` (`-2863.88 ms`)** |
| — Số câu vượt `5000 ms` (`exceeded_5000ms_count`) | `6 / 87` | **`0 / 87`** | **Xóa bỏ 100% ca chậm >5s** |
| — Nhóm Multi-claim (`n=9`) `P50 / P95` | `5691.18 / 7327.24 ms` | **`2827.30 / 3499.92 ms`** | `P95` giảm **`-52.23%`**, `Unit MRR@10`: `0.8333 → 0.8889` |
| — `reranker_fallback_count` | `0` | **`0`** | `0` fallback ở mọi truy vấn |
| **Cổng Phase 2 (`Expanded90`, `n=90`)** | | | |
| — `answerable_completed` | `85/87` (`97.70%`) | **`87/87` (`100.00%`)** | Fix `1` false refusal + `1` over-clarification |
| — `expected_refusal_preserved` (OOS) | `3 / 3` | **`3 / 3`** | Bảo toàn từ chối ngoài phạm vi |
| — `transition_forbidden_claim_triggered` | `0 / 2` | **`0 / 2`** | Bảo toàn cổng điều khoản chuyển tiếp |
| **Unseen Slang (`n=16`, offline)** | `14/16` (`87.50%`) | **`16/16` (`100.00%`)** | `12/12` answerable + `4/4` OOS |
| **Live Gemini E2E (`gemini-3.1-flash-lite`)** | | | |
| — Defense Demo (`n=6`) | *(chưa chạy đầy đủ ở v1.0)* | **`6/6` (`100%`)** | `4/4` answerable, `2/2` OOS, `0` lỗi |
| — Unseen Slang Live (`n=16`) | *(offline only)* | **`16/16` (`100%`)** | `12/12` answerable, `4/4` OOS, `0` lỗi |
| — `Expanded90` Slice 30 (`n=30`) | *(chưa có)* | **`30/30` (`100%`)** | `27/27` answerable, `3/3` OOS |
| — Full `Expanded90` Live (`n=90`) | *(offline only)* | **`87/90` (`96.67%`)** | **`85/87 (97.70%)`** answerable, `3/3` OOS, `0/2` transition forbidden, **`0`** trích dẫn bịa, **`0`** lỗi numeric guard, **`0`** provider errors (`69` live calls / `58` cases; E2E `P50 = 2886.46 ms`, `P95 = 19847.74 ms` có paced backoff) |
| **Concurrent Load Test (`1w / 5w / 10w`)** | | | |
| — Throughput (`req/s`) | `0.4878 / 1.2262 / 1.1671` | **`0.6090 / 1.3898 / 1.5016`** | Tăng **`+24.8% / +13.3% / +28.7%`** |
| — Độ trễ `P95` (`ms`) | `3492.68 / 7210.82 / 12069.64` | **`2403.21 / 4715.44 / 8234.63`** | Giảm mạnh trên cả 3 mức tải |
| — Peak RSS (`MB`) & Errors | `733.09 / 1157.32 / 1696.19` (`0` err) | `742.61 / 1144.82 / 1721.41` (`0` err) | Không rò rỉ bộ nhớ, `0` lỗi |

### 2.1. Các bản sửa lỗi trọng yếu trong nhánh `feat/overnight-2026-12-07`
1. **`38eeb2b8` — Batch & dedup ONNX P4 (`onnx_reranker.py`, `claim_evidence_union.py`):** Gom batch suy luận cross-encoder và loại trùng cặp `(text_a, text_b)` trước khi chấm điểm ONNX.
2. **`38095911` — Sửa 4 ca biên v1.0 (`gqv2_val_037`, `gqv2_rag_tt47`, `slang_04`, `multi_01`):** Đưa offline `Expanded90` lên `87/87` và `Unseen Slang` lên `16/16`.
3. **`c362be6d` — 3 sửa lỗi runtime khi chạy Live Gemini:**
   - [`traffic_rag/runtime/gemini.py`](../../traffic_rag/runtime/gemini.py): Nhận diện HTTP `400 API_KEY_INVALID` là `invalid_api_key` để xoay vòng key ngay thay vì kẹt key pool (`tests/test_gemini_runtime.py`).
   - [`traffic_rag/runtime/__init__.py`](../../traffic_rag/runtime/__init__.py): Bổ sung `_resolve_corpus_chunk_ids` ánh xạ chunk ID pre-rebuild sang chunk ID corpus hiện hành (`tests/test_traffic_rag_runtime_api.py`).
   - [`traffic_rag/runtime/legal_candidate_gate.py`](../../traffic_rag/runtime/legal_candidate_gate.py): Miễn trừ nhãn ngày tháng/năm (`năm YYYY`) lặp lại từ chính truy vấn trong ngữ cảnh phi định lượng (`tests/test_candidate_reference_numbers.py`).
4. **Kiểm tra HTTP `uvicorn` cục bộ (`127.0.0.1:8011`):** `/health/live` (`200`), `/health/ready` (`200`, `warmed=true`), `/api/chat` live Gemini (`200`), `/v1/citations/resolve` (`2/2` có `pdf_url` & `/viewer?citation=...`), sau đó tắt sạch tiến trình và xác nhận cổng `8011` đã đóng.

---

## 3. Hành trình P5 Reranker, Locked Test 1 Lần & Benchmark P6 VPS

### 3.1. Vòng lặp Colab Pro+ GPU & Hai ứng viên vượt Gate 1 + Gate 2 (Dual-Gate Quality PASS)
- **Tài nguyên Colab Pro+:** Tiêu thụ `34.87 CU` (`2494.91 → 2460.04 CU`), toàn bộ phiên GPU đã đóng sạch (`wsl colab sessions` = `0`).
- **Phát hiện nguyên nhân gốc:** Chạy `Iter 0` (`A1_3`), `Iter 1`, `Iter 2` (`R1-epoch2` từ `bundle-v5/base-model`) và `Iter 3` cho thấy gốc `bundle-v5/base-model` (`mmarco-mMiniLMv2`) chỉ đạt `0.8755 Recall / 0.7616 MRR` trên `Expanded90` (thua xa miền runtime của Canonical FP32 trên `TT-79`, `TT-65`, `LUAT-35/36`). Khi **khởi tạo từ `Canonical FP32`** (`TRAIN_COLAB/traffic-rag-reranker-v2`) kết hợp **Strong Anchor Replay + S431 BGE-M3 distillation** và xuất **MatMul-only INT8 (`388.14 MB`)**, hai ứng viên vượt đồng thời Gate 1 (`val70`) và Gate 2 (`Expanded90+P4`):
  - **Winner #1 (`Case2A_HighAnchor_2xS431-ep2-lam100` — [`reports/overnight-2026-12-07/candidate-onnx-v2/model-int8.onnx`](candidate-onnx-v2/model-int8.onnx), `sha256=879af97d7b2ceb68c2894848bfa65643a4ed154ab2cfea7b7c38f79f59f0fd4b`):**
    - **Gate 1 (`validation70`, 70 câu):** `All-fact@10 = 70/70 (1.0)`, `Doc mismatch@10 = 0.0`, `MRR@10 = 0.869048`, `nDCG@10 = 0.907247`, `0/17` role group drops (`CI95 delta nDCG@10 vs Base = [+0.002725, +0.033096]`), quyết định `SELECT_VALIDATION_WINNER`.
    - **Gate 2 (`Expanded90 + P4` tại CPU `threads=2`, [`p5-v2-verified/summary.json`](p5-v2-verified/summary.json)):** `Unit Recall@10 = 0.906130`, `Hit@10 = 0.850575 (74/87)`, **`Unit MRR@10 = 0.903576`** (`+0.023883` vs Canonical), **`Unit nDCG@10 = 0.871670`** (`+0.016141` vs Canonical), `87/87`, `16/16`, `0` fallbacks, `P50 = 2469.46 ms`, `P95 = 4869.51 ms`, `exceeded_5000ms_count = 3/87` (`multi_claim P95 = 6429.31 ms`).
    - **Gate 2 kiểm chứng tại CPU `threads=4` ([`final-locked-test/candidate_v2_t4_gate2/summary_t4.json`](final-locked-test/candidate_v2_t4_gate2/summary_t4.json)):** Khi nâng lên `threads=4`, chất lượng giữ nguyên (`Unit Recall@10 = 0.906130`, `Hit@10 = 0.850575`, `Unit MRR@10 = 0.903576`, `Unit nDCG@10 = 0.871670`, `87/87`, `16/16`, `0` fallbacks) và độ trễ giảm mạnh xuống **`P50 = 1876.56 ms`**, **`P95 = 3415.55 ms`**, **`exceeded_5000ms_count = 0/87`**, **`multi_claim P95 = 4404.36 ms`** (`<5s`).
  - **Runner-up (`c4-R1-lam035`):** `val70 MRR@10 = 0.8714`, `Expanded90+P4 Unit MRR@10 = 0.9017`.

### 3.2. Kết quả Locked Test 1 Lần Chính Thức (`test_open_count = 1`, `100` câu / `5.000` cặp)

Đóng băng [`selection.json`](final-locked-test/selection.json) (`sha256=3a13e6237c9121d3175e387fe9cd951c00caaa9eb498d85aa4436a61e20170d0`) và chạy đúng 1 lần trên tập test niêm phong (`locked-test.jsonl`, `sha256=1f1ea96d633c5828e89a1ea87764ad2b4d07cd358eebcbbee4c850aee7f19c03`). Biên nhận chi tiết tại [`locked_test_receipt.json`](final-locked-test/locked_test_receipt.json) (không chứa văn bản thô câu hỏi/đoạn luật):

| Mô hình (trên Locked Test 100 câu / 5.000 cặp) | `nDCG@10` | `MRR@10` | `All-Fact Cov@10` | `Fact Recall@20` | `Doc Mismatch@10` |
|---|---:|---:|---:|---:|---:|
| **`bundle-v5/base-model` (PyTorch)** | `0.880283` | `0.852000` | `1.00` (`100/100`) | `1.00` | `0.00` |
| **`Canonical INT8` (`112.76 MB`)** | `0.816729` | `0.778802` | `0.98` (`98/100`) | `0.99` | `0.02` |
| **`Case2A` INT8 (`candidate-onnx-v2`, `388.14 MB`)** | **`0.882806`** | **`0.850667`** | **`1.00` (`100/100`)** | **`1.00`** | **`0.00`** |

- **Cổng đối chiếu `Case2A` INT8 vs `Canonical INT8` (`locked_test_gate_vs_canonical`): `PASSED` (`passed: true`)**
  - `delta_ndcg10 = +0.066078` (`CI95 = [+0.031214, +0.103282]`)
  - `delta_mrr10 = +0.071865` (`CI95 = [+0.027238, +0.120714]`)
  - `delta_all_fact_coverage10 = +0.02`, `delta_document_mismatch10 = -0.02`
  - `min_group_delta_ndcg10 = +0.024737`, `group_drops = []` (`0` nhóm bị tụt).
- **Cổng đối chiếu `Case2A` INT8 vs `bundle-v5/base-model` (`locked_test_gate_vs_base`): `FAILED` (`passed: false`)**
  - `delta_ndcg10 = +0.002524`, nhưng **`CI95 = [-0.017987, +0.023292]`** (chạm dưới ngưỡng `-0.01`) và `delta_mrr10 = -0.001333` (`CI95 = [-0.031667, +0.030333]`).
  - Có **2 nhóm `source_edition` tụt quá `0.02` nDCG@10** (`min_group_delta_ndcg10 = -0.034749`):
    - `ND-166-2024` (`n=8`): `0.993363 → 0.971027` (`-0.022336`)
    - `TT-155-2025-BTC` (`n=25`): `0.854284 → 0.819536` (`-0.034749`)
- **Kết luận cổng P5:** Vì không vượt `locked_test_gate_vs_base`, trạng thái chính thức của hướng thay thế reranker P5 là **`RESEARCH_ONLY`**; không quảng bá `candidate-onnx-v2` vào `models/legal-reranker-int8/`.

### 3.3. Benchmark Tài nguyên VPS Mục tiêu P6 ([`p6_vps_benchmark.json`](final-locked-test/p6_vps_benchmark.json))

Ngưỡng P6 theo kế hoạch: Artifact `<= 500 MB`, Peak RSS `<= 2048 MB`, Top-20 (`batch_size=4`, `warmup=5`, `100` lần lặp) `P95 <= 2000 ms`.

| Mô hình ONNX INT8 | Dung lượng | Threads | Peak RSS (MB) | Top-20 `P50` (ms) | Top-20 `P95` (ms) | Top-20 `Mean / Max` (ms) | Cổng P6 |
|---|---:|---:|---:|---:|---:|---:|---|
| `Canonical INT8` (`models/legal-reranker-int8/`) | `112.76 MB` | `2` | `479.32` | `456.97` | **`493.54`** | `457.05 / 503.97` | **PASS (`all_p6_pass=true`)** |
| `Canonical INT8` (`models/legal-reranker-int8/`) | `112.76 MB` | `4` | `480.23` | `277.72` | **`298.99`** | `278.65 / 362.55` | **PASS (`all_p6_pass=true`)** |
| `candidate-onnx-v2` (`Case2A`, `RESEARCH_ONLY`) | `388.14 MB` | `2` | `777.71` | `628.33` | **`658.55`** | `624.11 / 671.92` | **PASS (`all_p6_pass=true`)** |
| `candidate-onnx-v2` (`Case2A`, `RESEARCH_ONLY`) | `388.14 MB` | `4` | `779.24` | `436.28` | **`463.67`** | `437.65 / 511.53` | **PASS (`all_p6_pass=true`)** |

---

## 4. Kết quả 4 Cổng Kiểm Chứng Phát Hành (Pre-Release Gates)

Tất cả 4 cổng kiểm chứng được chạy đầy đủ trước khi đóng release `v1.1.0` (và 2 cổng CLI cốt lõi được chạy lại ngay sau commit cuối cùng):

1. **Khởi tạo & tài nguyên cục bộ (`scripts/verify_and_run_local.ps1 -VerifyOnly`):** **PASS (4/4)** — Python `3.12.10`, Node `v24.22.3` / npm `11.19.1`, legal corpus `data/laws/runtime/corpus/current`, và SHA-256 `6 files` tại `models/legal-reranker-int8/model-int8.onnx` khớp hoàn toàn.
2. **Hợp đồng `TRAIN431` Learning Curve (`tools.eval.verify_train431_learning_curve` trên `bundle-v5` + `cpu-fixture-v5.json`):** **PASS** — `gate = PASS_ROLE_AWARE_SELECTION_CONTRACT`, `cpu_fixture = PASS_CPU_FIXTURE_VERIFICATION`, `role_rows = 70`, `optimizer_steps = 0`, `test_labels_exported = false`, `minimum_group_n = 5`, `selection_implementation = full-validation-macro-plus-reviewed-groups`.
3. **Backend Pytest Acceptance Suite (8 tệp: `claim_evidence_union`, `p4_runtime_integration`, `phase2_refusal_and_transition_fixes`, `phase3_packaging`, `phase4_benchmark`, `traffic_rag_runtime_api`, `gemini_runtime`, `candidate_reference_numbers`):** **`134 passed in 37.86s`**, `0` failures, `0` skipped.
4. **Frontend Quality Gates (`frontend/`, Node `v22.17.0`):**
   - `npm.cmd test` (`vitest run`): **`16 test files / 127 tests passed`** (`0` failures).
   - `npm.cmd run lint` (`oxlint`): **`0 warnings, 0 errors`** trên `48` files (`103` rules).
   - `npm.cmd run build` (`tsc -b && vite build`): **PASS** (`210` modules transformed, built in `634 ms`).

---

## 5. Tài liệu đã Cập nhật, Trạng thái Hệ thống & Hướng dẫn Push GitHub

- **Tài liệu đã đồng bộ số liệu `v1.1`:** [`README.md`](../../README.md), [`docs/09-thesis-demo/README.md`](../../docs/09-thesis-demo/README.md), [`docs/09-thesis-demo/05-limitations-and-next-work.md`](../../docs/09-thesis-demo/05-limitations-and-next-work.md).
- **Trạng thái Colab CLI:** `wsl colab sessions` → `No active sessions found on server.` (`0` phiên hoạt động; số dư `2460.04 CU`).
- **Quy trình Git Flow cục bộ (`v1.1.0`):**
  - Hợp nhất `feat/overnight-2026-12-07` → `develop` (`--no-ff`) → `main` (`--no-ff`), tạo annotated tag **`v1.1.0`**, rồi đưa nhánh làm việc hiện tại về `develop`.
  - Theo quy tắc bảo mật đa tài khoản GitHub (`phamtuan2xx3-alt` đang active, còn repo thuộc `tuanpham2xx3`), **không tự động push**. Khi bạn muốn đẩy bản phát hành `v1.1.0` lên remote `origin`, chạy đúng lệnh sau trong PowerShell 5.1:

```powershell
gh auth switch --user tuanpham2xx3; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; git push origin develop main --tags
```
