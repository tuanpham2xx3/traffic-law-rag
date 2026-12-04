# Báo cáo chạy chuyển hóa semantic toàn bộ bảng

Ngày: 2026-09-07  
Run: `data/laws/curation/tables_v1/all_20260907/`

## Kết quả

- 38/38 vùng bảng accepted được bao phủ.
- 35 bảng logic sau khi ghép 3 cặp nối trang: 43–44, 63–64 và 75–76.
- 210 semantic fact được sinh.
- 35 manifest và 35 file facts/semantic tương ứng.
- `fact_id` unique: 210/210.
- Không còn block `Diễn giải` tự sinh trong facts mới.
- Không còn placeholder `…`/`...` làm chủ thể fact.
- Test converter + ingestion/chunking: **43 passed**.

## Phân loại trạng thái

- 1 bảng (`TT-47-2024-BGTVT::p52-53::t1`) đã được đối chiếu ảnh và đánh dấu `verified_visual` từ pilot.
- 34 bảng còn lại đã chuyển hóa bằng converter xác định, có raw grid, header, source hash và facts; trạng thái là `needs_semantic_review`.
- Các bảng form trống chỉ sinh mô tả trường/cột; không sinh giá trị giả.
- Marker `x`/`---` được diễn giải lần lượt là “có áp dụng”/“không áp dụng”, đồng thời giữ nguyên source cell.

## File chính

- `table_manifest.jsonl`: manifest của 35 bảng logic.
- `table_facts.jsonl`: aggregate 210 fact.
- `semantic_review_queue.md` và `.jsonl`: 34 bảng cần review semantic.
- `conversion_report.json`: số liệu run.
- Mỗi bảng có `.manifest.json`, `.facts.jsonl`, `.semantic.md` riêng.

## Quyết định phát hành

Run này là sidecar curation, **chưa promotion vào BM25/dense index production**. Cần review các mục trong `semantic_review_queue`, chạy fidelity gate và gold retrieval A/B trước khi re-chunk/re-embed. Bản cũ trong `data/laws/preprocessed/_pilot/` vẫn chỉ giữ làm artifact đối chứng.
