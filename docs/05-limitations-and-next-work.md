# 05. Giới hạn Trung thực & Hướng Phát triển Tiếp theo

Tài liệu này trình bày minh bạch các giới hạn đã được xử lý ở bản **`v1.1`**, các giới hạn hiện tại còn tồn tại trong hệ thống production và lộ trình cải tiến tiếp theo.

## 1. Các Giới hạn từ `v1.0` Đã Khắc phục ở `v1.1`

Theo [`FINAL_E2E_REPORT.md`](../reports/v1.1/FINAL_E2E_REPORT.md) và [`expanded90_v1_1_summary.json`](../reports/v1.1/expanded90_v1_1_summary.json), 3 giới hạn kỹ thuật chính của `v1.0` đã được giải quyết:
1. **Độ trễ CPU của P4 trên truy vấn đa mệnh đề:** Batch hóa theo độ dài động và khử trùng lặp cặp `(text_a, text_b)` trong `claim_evidence_union` + `onnx_reranker` đã đưa `exceeded_5000ms_count` trên `Expanded90` từ `6/87 → 0/87`, giảm `Retrieval+Rerank P95` từ **`5691.18 ms → 2827.30 ms`** (nhóm đa mệnh đề `P95 = 3499.92 ms`).
2. **4 ca biên `Expanded90` & `Unseen Slang`:** Đã xử lý tổng quát (`gqv2_val_037`, `gqv2_rag_tt47`, `slang_04`, `multi_01`), nâng hoàn tất offline `Expanded90` từ `85/87 → 87/87 (100.00%)` và `Unseen Slang` từ `14/16 → 16/16 (100.00%)`.
3. **Đánh giá Live LLM & mở Locked Test 1 lần chính thức:** Đã chạy phủ `Live Gemini` (`gemini-3.1-flash-lite`) trên Defense Demo (`6/6`), Unseen Slang (`16/16`) và toàn bộ `Expanded90` (`90/90`: `85/87 = 97.70%` hoàn tất, `3/3` OOS, `0` trích dẫn bịa, `0` lỗi provider — [`live_gemini_summary.json`](../reports/v1.1/live_gemini_summary.json)). Locked Test `100` câu (`test_open_count = 1`, [`locked_test_receipt.json`](../reports/v1.1/locked_test_receipt.json)) cho ứng viên P5 `Case2A` INT8 đạt `0.8828` nDCG@10 (vượt `Canonical INT8` `0.8167`), nhưng có 2 group drop (`ND-166-2024`, `TT-155-2025-BTC`) so với `bundle-v5/base-model` (`0.8803`) nên giữ `RESEARCH_ONLY` và tiếp tục dùng `Canonical INT8` (`112.76 MB`) cho production.

## 2. Giới hạn Kỹ thuật Hiện Còn Tồn đọng

1. **Khác biệt `Live LLM` (`85/87`) vs `Offline Deterministic` (`87/87`):** Trên `Expanded90` ở chế độ gọi LLM trực tiếp (`live_gemini_summary.json`), vẫn còn `2/87` (`2.30%`) câu trả lời sai lệch hoặc cần hỏi lại khi sinh ngôn ngữ tự nhiên phụ thuộc vào model LLM bên ngoài, dù `0` ca bịa trích dẫn.
2. **Bão hòa thông lượng khi tải đồng thời cao trên CPU:** Dưới tải đồng thời `10` workers (CPU 12 nhân), độ trễ `P95` đạt `8234.63 ms` và throughput đạt `1.5016 req/s` (`expanded90_v1_1_summary.json`). Ở quy mô lưu lượng lớn hơn, reranker cross-encoder vẫn nên chuyển sang GPU hoặc dịch vụ ONNX chuyên biệt.
3. **Tọa độ trang PDF trong runtime corpus:** Hiện có **`0/4.825`** chunk trong [`corpus_v1_chunks.jsonl`](../data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl) mang metadata `page_start`/`page_end`. Do đó trình xem [`CitationPdfViewer.tsx`](../frontend/src/components/CitationPdfViewer.tsx) mở PDF ở trang mặc định `#page=1` (khi bật `TRAFFIC_RAG_PDF_BASE_URL`) và tô sáng nguyên văn điều luật trong khung `<mark>Đoạn luật áp dụng</mark>`, thay vì nhảy thẳng tới đúng số trang bên trong file PDF nhiều trang.
4. **Phạm vi corpus 12 văn bản & bảng/quan hệ nguồn mở rộng:** Tập 37 file / 33 văn bản chuẩn hóa (`unified37/v1/`, lưu trên nhánh `archive/research-full`) chưa hợp nhất lên runtime do cổng nối bảng/quan hệ nguồn chưa khép kín 100%, nên corpus phục vụ trực tuyến giữ bộ **12 văn bản** đã kiểm chứng hiệu lực đầy đủ.

## 3. Hướng Phát triển Tiếp theo

1. **Khắc phục 2 group drop (`ND-166-2024`, `TT-155-2025-BTC`) ở mô hình Reranker P5:** Bổ sung cặp hard negative & distillation có trọng số nhóm cho `Case2A` và tái đánh giá trên tập validation trước khi thay thế model Canonical `112.76 MB` trong bản phát hành tương lai (với điều kiện giữ `model-int8.onnx` gọn `<= 500 MB`).
2. **Gán tọa độ trang PDF (`page_start` / `page_end`) chính xác cho runtime corpus:** Khôi phục ánh xạ vị trí trang từ quá trình chunking để `/viewer` cuộn thẳng tới đúng trang văn bản luật khi người dùng bấm vào trích dẫn.
3. **Mở rộng corpus 33 văn bản & hoàn thiện bảng biểu:** Hoàn tất kiểm định nguồn đối chiếu chéo cho các phụ lục bảng biểu và quan hệ sửa đổi/bãi bỏ còn lại trong `archive/research-full` để hợp nhất lên corpus runtime thế hệ tiếp theo.
4. **Tách dịch vụ inference ONNX (GPU / Triton / Dedicated Worker):** Tách bước cross-encoder khỏi process FastAPI khi cần mở rộng tải vượt `10+` concurrent requests/sec.
