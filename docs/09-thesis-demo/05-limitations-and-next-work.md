# 05. Giới hạn Trung thực & Hướng Phát triển Tiếp theo

Báo cáo nghiệm thu v1.0 công bố đầy đủ các giới hạn kỹ thuật quan sát được từ dữ liệu đo kiểm thực tế, không che giấu hoặc phóng đại phạm vi kiểm chứng.

## 1. Cập nhật Khắc phục ở `v1.1` (sau mốc `v1.0.0-final`)

Từ nhánh nâng cấp `v1.1` ([`FINAL_E2E_REPORT.md`](../../reports/overnight-2026-12-07/FINAL_E2E_REPORT.md)), ba giới hạn kỹ thuật của `v1.0` đã được xử lý và kiểm chứng:
- **Độ trễ CPU của P4:** Batch hóa và khử trùng lặp các cặp `(claim_i, candidate_j)` trong `claim_evidence_union` + `onnx_reranker` đã đưa `exceeded_5000ms_count` trên `Expanded90` từ `6/87 → 0/87` và giảm `Retrieval+Rerank P95` từ `5691.18 ms → 2827.30 ms` (nhóm đa mệnh đề `P95 = 3499.92 ms`).
- **4 ca biên `Expanded90` & `Unseen Slang`:** Đã xử lý tổng quát toàn bộ 4 ca (`gqv2_val_037`, `gqv2_rag_tt47`, `slang_04`, `multi_01`), nâng `Expanded90` từ `85/87 → 87/87 (100%)` và `Unseen Slang` từ `14/16 → 16/16 (100%)`.
- **Kiểm chứng Live LLM & mở Locked Test 1 lần:** Đã chạy đầy đủ `Live Gemini` (`gemini-3.1-flash-lite`) trên Defense Demo (`6/6`), Unseen Slang (`16/16`) và toàn bộ `Expanded90` (`90/90`: `85/87 = 97.70%`, `3/3` OOS, `0` trích dẫn bịa). Locked Test `100` câu (`test_open_count=1`) cho bản P5 `Case2A` INT8 đạt `0.8828` nDCG@10 (vượt `Canonical INT8` `0.8167`), nhưng có 2 group drop (`ND-166-2024`, `TT-155-2025-BTC`) so với `bundle-v5/base-model` (`0.8803`) nên giữ `RESEARCH_ONLY` và tiếp tục dùng `Canonical INT8` cho production.

## 2. Giới hạn về Phương pháp Đánh giá (Mốc `v1.0` Lịch sử)

- Benchmark Phase 4 trên `Expanded90` (`90` câu) và bộ `Unseen Slang` (`16` câu) được chạy ở chế độ **offline deterministic extractive generator** (`0` lời gọi API LLM trả phí, `offline_generator_calls=70` ghi nhận trong [`summary.json`](../../reports/phase4-final-acceptance/summary.json)), kết hợp với `RuntimeRetriever`, CPU `OnnxCrossEncoderReranker`, P4 `claim_evidence_union` và toàn bộ các cổng kiểm chứng Phase 2 thật.
- **Hệ quả:** Các chỉ số truy hồi (`Unit Recall@10 = 0.9061`, `All-Required-Unit Hit@10 = 0.8506`) và cổng trạng thái (`85/87 = 97.70%`) phản ánh chính xác hành vi của bộ truy hồi, P4 và các gate lập kế hoạch/xác minh, nhưng **không thay thế** đánh giá tổng hợp văn phong tự nhiên của LLM live ở quy mô lớn (nơi chất lượng phụ thuộc thêm vào prompt, model sinh câu trả lời và độ trễ mạng nhà cung cấp).
- Tập **locked test** của `TRAIN431` vẫn được giữ đóng hoàn toàn (`locked_test_read=false`, `model_promoted=false`, `test_open_authorized=false`) theo đúng kỷ luật dừng `RETAIN_BASELINE_FINAL`.

## 2. Độ trễ CPU của P4 trên Truy vấn Đa mệnh đề

- Do P4 chấm điểm tuần tự trên CPU cho từng claim con (`per-claim scoring`) bên cạnh lượt chấm điểm toàn câu, độ trễ `Retrieval+Rerank P95` trên `Expanded90` tăng từ **`2205.87 ms`** (`v83-Base`) lên **`5691.18 ms`** (`v1.0-P4`).
- Trong `Expanded90`, **`6/87`** truy vấn (toàn bộ nằm trong lát cắt `9` câu đa mệnh đề) **vượt ngưỡng mặc định `5000 ms`** (`TRAFFIC_RAG_RERANKER_MAX_LATENCY_MS=5000`) khi chạy trên CPU (`exceeded_5000ms_count=6` trong [`summary.json`](../../reports/phase4-final-acceptance/summary.json) và [`BENCHMARK_REPORT.md`](../../reports/phase4-final-acceptance/BENCHMARK_REPORT.md); khi chạy benchmark phải nâng `eval_reranker_max_latency_ms=15000.0` để tránh fallback nhân tạo).
- Dưới tải đồng thời `10` workers trên CPU 12 nhân, `P95` đạt `12069.64 ms` và thông lượng bão hòa ở `1.167 req/s` (`load_test.json`).

## 3. Các Ca Lỗi Còn Tồn đọng

1. **Trên `Expanded90` (`85/87` completed):** Còn lại đúng **`1` false refusal** và **`1` over-clarification**:
   - False refusal (`1/87`, `1.15%`): `gqv2_val_037_alcohol_car_penalty_levels`
   - Over-clarification (`1/87`, `1.15%`): `gqv2_rag_tt47_motorbike_emission_over_5_years`
2. **Trên bộ `Unseen Slang` (`14/16` pass):** Còn `2/16` ca chưa đạt:
   - `slang_04_car_alcohol_low`: truy hồi/trích dẫn lệch sang `TT-13-2025-BCA` thay vì `ND-168-2024`.
   - `multi_01_motorbike_speed_over20_fine_points`: trả về `needs_clarification` thay vì hoàn tất trực tiếp (do mẫu `"trên 20 km/h"` chưa gắn vào nhánh biên trên `20 km/h` của `ND-168-2024` cho xe mô tô).

## 4. Giới hạn Dữ liệu Bảng, Quan hệ Pháp lý & Tọa độ Trang PDF

- **Tọa độ trang PDF trong runtime corpus:** Hiện có **`0/4.825`** chunk trong [`data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl`](../../data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl) mang metadata `page_start`/`page_end`. Do đó trình xem [`CitationPdfViewer.tsx`](../../frontend/src/components/CitationPdfViewer.tsx) mở PDF ở trang mặc định `#page=1` (khi bật `TRAFFIC_RAG_PDF_BASE_URL`) và tô sáng đoạn văn bản trích dẫn trong thẻ `<mark>Đoạn luật áp dụng</mark>` ở khung bên cạnh, chứ chưa tự động nhảy tới số trang chính xác trong file PDF nhiều trang.
- **Bộ nguồn `unified37/v1/` chưa hợp nhất lên runtime:** Theo [`data/laws/unified37/v1/README.md`](../../data/laws/unified37/v1/README.md), cổng gom nguồn 37 file / 33 văn bản đã đạt `PASS`, nhưng cổng bảng & quan hệ hiện dừng ở `STOP_NOT_MET_TABLE_OR_RELATION_BINDING` (còn `25` fact bảng bị khóa, `170` quan hệ chưa nối được quote nguồn duy nhất), nên corpus phục vụ trực tuyến vẫn sử dụng bộ 12 văn bản đã kiểm chứng hiệu lực.

## 5. Hướng Phát triển Tiếp theo

1. **Giảm độ trễ P4 trên CPU:** Batch hóa các cặp `(claim_i, candidate_j)` trong cùng một lần forward ONNX hoặc chuyển reranker lên GPU/ONNX CUDA Execution Provider; xem xét distill cross-encoder đa mệnh đề để cắt giảm số lượt forward.
2. **Xử lý nốt 2 ca biên `Expanded90` & 2 ca `Unseen Slang`:** Bổ sung profile đa mức nồng độ cồn (`gqv2_val_037`), tách rạch ròi điều kiện kiểm định khí thải xe mô tô quá 5 năm (`TT-47-2024-BGTVT`), và mở rộng pattern khoảng tốc độ `"trên 20 km/h"` cho xe mô tô.
3. **Bổ sung `page_start`/`page_end` cho runtime corpus:** Kết nối tọa độ trang từ `unified37/v1/` vào `corpus_v1_chunks.jsonl` và gắn `TRAFFIC_RAG_PDF_BASE_URL` ổn định để trình xem `/viewer` nhảy đúng trang PDF của từng điều khoản.
4. **Hoàn thiện hợp nhất `unified37/v1/` & kiểm chứng ngữ nghĩa câu trả lời live:** Giải quyết `25` fact bảng còn khóa và chạy kiểm chứng trích dẫn + completeness trên tập live LLM đầy đủ.
