# Báo cáo hoàn tất semantic bảng — 2026-09-09

## Kết quả

- 24 block bảng thật ngoài TT-47 đã được chuyển thành facts deterministic, giữ nguyên ô nguồn và trang PDF.
- 377 facts mới: 370 dòng dữ liệu + 7 facts schema-only cho biểu mẫu rỗng; không sinh giá trị giả.
- Sidecar tổng hợp: 59 bảng logic / 587 facts (gồm batch cũ TT-47 + LAW-DUONGBO).
- 34 bảng và 192 facts của batch cũ còn `needs_semantic_review`; chúng vẫn hiện trong bundle nhưng không được đưa vào candidate index.
- TT-51 vẫn được note cảnh báo STT 16 lặp trong PDF gốc để đối chiếu thủ công.
- Theo xác nhận của mày, semantic TT-51 đã chuẩn hóa Khánh Hòa = 16, Lai Châu = 17; `raw_cells.STT` của Lai Châu vẫn là 16 để truy nguồn PDF.

## Gemini qua 9Router

Đã gửi một mẫu schema + fact qua `http://127.0.0.1:20128/v1/chat/completions` với model `ag/gemini-3.1-pro-low`. Kết quả `pass`, không có issue; Gemini chỉ làm reviewer advisory, không được phép tự thay giá trị nguồn. Chi tiết và usage nằm ở [9router_table_semantic_review_20260909.json](/C:/PROJECT/GP/data/laws/eval/research/9router_table_semantic_review_20260909.json).

## Candidate index (review-only)

- Base corpus mới: 5.197 chunks.
- Candidate dùng 395 facts đã approved (377 mới + 18 fact cũ đã verified): tổng 5.592 chunks.
- Có BM25 candidate; chưa đụng `data/laws/chunks` production.
- Fact `needs_semantic_review` bị chặn bởi `table_fact_chunks.py`; chỉ `verified_visual` hoặc `verified_manual_source` mới được nạp.
- Checkbox OCR dạng private-use được đổi thành `[ ]` trong text review/embedding; `raw_cells` vẫn giữ nguyên khi cần truy nguồn.
- Bản review không còn glyph private-use, ký tự thay thế `�`, hoặc chuỗi ô rỗng `=;`; dấu `=` chỉ còn trong JSON/source machine-readable nếu cần.

## File để review một lần

- [Bundle tổng hợp 59 bảng](/C:/PROJECT/GP/docs/03-corpus-data/table-review-bundle-all-2026-09-09.md)
- [Sidecar tổng hợp](/C:/PROJECT/GP/data/laws/curation/tables_v1/all_20260909/)
- [24 bảng ngoài TT-47](/C:/PROJECT/GP/data/laws/curation/tables_v1/non_tt47_20260909/)
- [Candidate chunks + BM25](/C:/PROJECT/GP/data/laws/chunks-candidates/table-facts-20260909/)
- [Audit ký tự lạ / checkbox](/C:/PROJECT/GP/docs/03-corpus-data/ocr-symbol-audit-2026-09-09.md)

## Gate đã chạy

```text
tests/test_non_tt47_table_semantics.py + tests/test_table_fact_chunks.py: 6 passed
tests/test_table_fact_chunks.py (sau khi siết gate): 4 passed
BM25 smoke: plate code, registration organization, and blank-form schema queries hit table:: chunks
```

Khi mày review xong bundle và đánh dấu PASS/FIX, batch nào PASS mới được promote sang index production.
