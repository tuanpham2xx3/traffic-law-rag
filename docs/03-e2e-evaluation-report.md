# 03. Báo cáo Đánh giá End-to-End (`v1.0 → v1.1`)

Tài liệu này tổng hợp các số liệu đo kiểm đã được xác nhận trong [`FINAL_E2E_REPORT.md`](../reports/v1.1/FINAL_E2E_REPORT.md) cùng các tệp biên nhận JSON gốc tại [`reports/v1.1/`](../reports/v1.1/expanded90_v1_1_summary.json).

---

## 1. Kết luận Phát hành Production (`v1.1`)

- **Cấu hình phát hành:** `Canonical ONNX INT8` ([`models/legal-reranker-int8/model-int8.onnx`](../models/legal-reranker-int8/MANIFEST.json), `112,76 MB`, `sha256=6e40bc00...`) + **P4 batched/deduplicated ONNX** + **4 bản vá ca biên** + **3 bản vá runtime Live Gemini**.
- **Trạng thái P5 Reranker mới (`Case2A` INT8, `388,14 MB`):** **`RESEARCH_ONLY`** sau **Locked Test 1 lần chính thức** (`test_open_count = 1`, `100` câu / `5.000` cặp). Bản `Case2A` vượt `Canonical INT8` (`nDCG@10 = 0.8828` vs `0.8167`, `100/100` vs `98/100`) nhưng chưa đạt cổng nhóm so với `bundle-v5/base-model` (`0.8803`) tại `ND-166-2024` (`-0.0223`) và `TT-155-2025-BTC` (`-0.0347`), với cận dưới `CI95 = -0.0180 < -0.01`.

---

## 2. Bảng So sánh Hiệu năng `v1.0` Baseline vs `v1.1` Production

Nguồn JSON đối chiếu trực tiếp: [`expanded90_v1_0_summary.json`](../reports/v1.1/expanded90_v1_0_summary.json), [`expanded90_v1_1_summary.json`](../reports/v1.1/expanded90_v1_1_summary.json), [`live_gemini_summary.json`](../reports/v1.1/live_gemini_summary.json).

| Nhóm chỉ số | `v1.0` Baseline | `v1.1` Production | Thay đổi |
|---|---:|---:|---|
| **`Expanded90` + P4 (`n=87`, CPU `threads=2`)** | | | |
| `Unit Recall@10` | `0.906130` | **`0.906130`** | Bảo toàn đỉnh truy hồi |
| `All-Required-Unit Hit@10` | `0.850575` (`74/87`) | **`0.850575`** (`74/87`) | Ổn định |
| `Unit MRR@10` | `0.868199` | **`0.879693`** | **`+0.011494`** |
| `Unit nDCG@10` | `0.848685` | **`0.855529`** | **`+0.006844`** |
| `Retrieval+Rerank P50 / P95` | `1609.83 / 5691.18 ms` | **`1677.74 / 2827.30 ms`** | **`P95` giảm `50.32%`** |
| Số ca vượt `5000 ms` (`exceeded_5000ms_count`) | `6 / 87` | **`0 / 87`** | **Xóa 100% ca >5s** |
| Multi-claim (`n=9`) `P50 / P95` | `5691.18 / 7327.24 ms` | **`2827.30 / 3499.92 ms`** | `P95` giảm **`52.23%`** |
| `reranker_fallback_count` | `0` | **`0`** | Không có fallback |
| **Cổng Logic & Ca biên (`n=90` / `n=16`)** | | | |
| `Expanded90` `answerable_completed` | `85/87` (`97.70%`) | **`87/87` (`100.00%`)** | Fix `gqv2_val_037` & `gqv2_rag_tt47` |
| `Unseen Slang` (`n=16`) | `14/16` (`87.50%`) | **`16/16` (`100.00%`)** | Fix `slang_04` & `multi_01` |
| OOS / Transition Forbidden | `3/3` / `0/2` | **`3/3` / `0/2`** | Không hồi quy |
| **Live Gemini E2E (`gemini-3.1-flash-lite`)** | | | |
| Defense Demo (`n=6`) | *(chưa chạy đầy đủ)* | **`6/6` (`100%`)** | `0` lỗi |
| Unseen Slang Live (`n=16`) | *(offline only)* | **`16/16` (`100%`)** | `0` lỗi |
| Full `Expanded90` Live (`n=90`) | *(offline only)* | **`85/87` (`97.70%`)** | `3/3` OOS, `0/2` transition forbidden, **`0` trích dẫn bịa**, **`0` provider errors** |
| **Concurrent Load (`1 / 5 / 10` workers)** | | | |
| Throughput (`req/s`) | `0.4878 / 1.2262 / 1.1671` | **`0.6090 / 1.3898 / 1.5016`** | Tăng `+13.3%` đến `+28.7%` |
| Độ trễ `P95` (`ms`) | `3492.68 / 7210.82 / 12069.64` | **`2403.21 / 4715.44 / 8234.63`** | Giảm `31%–35%` |
| Peak RSS (`MB`) / Errors | `733.1 / 1157.3 / 1696.2` (`0`) | `742.6 / 1144.8 / 1721.4` (`0`) | `0` lỗi trên mọi mức tải |

---

## 3. Đánh giá P5 Locked Test (`100` câu) & Tài nguyên VPS P6

- **Biên nhận Locked Test 1 lần:** [`locked_test_selection.json`](../reports/v1.1/locked_test_selection.json) & [`locked_test_receipt.json`](../reports/v1.1/locked_test_receipt.json) (`test_open_count = 1`, `100` queries / `5.000` pairs, không chứa văn bản thô câu hỏi/đoạn luật).
- **Benchmark tài nguyên VPS P6 ([`p6_vps_benchmark.json`](../reports/v1.1/p6_vps_benchmark.json)):**
  - `Canonical INT8` (`112,76 MB`): `threads=2` → Peak RSS **`479,32 MB`**, Top-20 `P95 = 493,54 ms`; `threads=4` → Peak RSS **`480,23 MB`**, Top-20 `P95 = 298,99 ms` (đạt xa ngưỡng P6: `≤ 500 MB`, `≤ 2048 MB` RAM, `≤ 2000 ms` P95).
  - Tham khảo nghiên cứu `Case2A` INT8 (`388,14 MB`): [`p5_v2_verified_summary.json`](../reports/v1.1/p5_v2_verified_summary.json) (`threads=2`, `Unit MRR@10 = 0.9036`, `P95 = 4869,51 ms`) và [`p5_v2_t4_summary.json`](../reports/v1.1/p5_v2_t4_summary.json) (`threads=4`, `P95 = 3415,55 ms`, `0/87 >5s`).
