# So sánh pilot semantic với bản chuyển hóa bảng cũ

Ngày: 2026-09-07  
Đối tượng: `TT-47-2024-BGTVT`, Mẫu số 02, bảng kiểm định xe máy chuyên dùng, PDF trang 52–53.

## Các bản đã đối chiếu

- Bản cũ: `data/laws/preprocessed/_pilot/TT-47-2024-BGTVT/TT-47-2024-BGTVT.md`.
- Bản OCR được chọn gần đây: `data/laws/preprocessed/_runs/ocr_v2/tt47-token-eval-20260906/candidate_gemini_cleanup_v3/TT-47-2024-BGTVT/TT-47-2024-BGTVT.md`.
- Pilot semantic mới:
  - `data/laws/curation/tables_v1/pilot/TT-47-2024-BGTVT-p52-53-t1.semantic.md`
  - `data/laws/curation/tables_v1/pilot/TT-47-2024-BGTVT-p52-53-t1.facts.jsonl`
  - `data/laws/curation/tables_v1/pilot/TT-47-2024-BGTVT-p52-53-t1.manifest.json`

## Kết quả so sánh

| Tiêu chí | Bản cũ | Pilot semantic mới |
|---|---|---|
| Bảng logic | Bị tách thành 2 block Markdown | Một `table_id` duy nhất cho trang 52–53 |
| Số hàng đánh số | 24 | 18 fact, đúng mục 1–18 |
| Mục 1 | Lặp 3 hàng, mỗi hàng giữ một mảnh | Một fact đủ khối lượng, kích thước bao, động cơ, nhiên liệu |
| Mục 2 | Lặp 5 hàng và copy nhầm nội dung động cơ | Một `form_schema_fact`, không bịa giá trị |
| Hàng 6/7 nối trang | Phần tiếp của mục 6 bị đẩy vào cột kết luận của mục 7 | Gộp continuation vào nội dung mục 6 |
| Header gộp | Cột thứ ba bị bỏ tên; section bị coi như row | Tách vai trò semantic `Hạng mục` / `Nội dung kiểm tra`, giữ section I/II làm context |
| `Diễn giải` | 2 block auto-generated cho bảng này, mapping lệch cột và lặp dữ liệu | Không sinh block dài; một fact độc lập cho mỗi mục |
| Ô kết luận trống | Nhiều ô bị điền/lặp `Kết luận(1)` | Giữ rỗng, chỉ ghi đây là cột cần điền |
| Provenance | Bản `_pilot` không có page marker | Fact có trang chính xác: mục 1–6 trang 52, mục 7–18 trang 53 |
| Audit | Không có raw cell/hash gắn từng fact | Có `raw_cells`, `source_cells`, `source_hash`, `row_key` |

## Lỗi cụ thể của bản cũ

### Mục 1 và mục 2 bị nhân bản

Bản cũ ghi mục 1 ba lần:

```text
| 1 | Thông số kỹ thuật cơ bản | - Khối lượng bản thân | Kết luận(1) |
| 1 | Thông số kỹ thuật cơ bản | - Kích thước bao ... | Kết luận(1) |
| 1 | Thông số kỹ thuật cơ bản | Động cơ ... | Kết luận(1) |
```

Đây là các dòng con của một ô gộp, không phải ba bản ghi độc lập. Mục 2 tiếp tục bị lặp năm lần và còn nhận nhầm nội dung động cơ của mục 1. Với embedding, lỗi này tạo vector trùng và làm tăng trọng số giả cho các từ “động cơ”, “kết luận”.

### Hàng nối trang bị lệch cột

Ở block cũ trang 53, phần tiếp theo của mục 6 xuất hiện trong cột `Kết luận` của mục 7. Vì vậy fact tự sinh cho mục 7 trộn nội dung điều khiển với hệ thống phanh; các fact 8–18 sau đó bị lệch theo cùng mẫu.

### `Diễn giải` khuếch đại lỗi

`table_to_facts()` cũ chuyển cả dữ liệu đã lệch thành một block `> Diễn giải` rất dài. Khi truy hồi, block này vừa tốn token vừa khiến BM25/embedding thấy các cặp key-value sai như `Hệ thống phanh = Hệ thống treo`.

## Đánh giá pilot mới

Pilot mới đã sửa đúng các lỗi cấu trúc trên:

- 18/18 mục đánh số được biểu diễn một lần.
- 3 continuation row được gộp; 4 dòng layout trống bị loại khỏi facts.
- Mục 1 giữ đủ ba nhóm nội dung trong một fact.
- Mục 2 được đánh dấu là vùng biểu mẫu, không tạo số liệu giả.
- Sửa trực quan token OCR `Đồi với` thành `Đối với`; bản gốc vẫn nằm trong `raw_page_rows`/`raw_cells`.
- 42 test ingestion/chunking/semantic hiện pass.

## Kết luận

Bản semantic mới tốt hơn bản chuyển hóa cũ ở tính đúng cấu trúc, khả năng truy ngược và độ phù hợp embedding. Bản cũ chỉ nên giữ làm artifact lịch sử/đối chứng, không dùng làm nguồn index hoặc tập embedding.

Pilot mới vẫn là sidecar, chưa thay thế corpus production. Sau khi duyệt format, cần áp dụng cùng converter cho 37 vùng bảng còn lại và chạy A/B retrieval trước promotion.
