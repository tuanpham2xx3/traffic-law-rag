# All-table manual-review ledger

> Cập nhật sau đối chiếu PDF: TT-13-2025-BCA-P1 p.19 và p.24 là prose điều khoản, p.86 là phần Ghi chú của biểu mẫu; cả ba false positive đã được gỡ khỏi candidate cuối. PDF p.30–p.94 là phụ lục/biểu mẫu, p.95 chỉ là trang thông tin nhà xuất bản.

Phạm vi: 14 văn bản nguồn duy nhất trong `final_candidates_20260907.json`. Candidate cũ không cộng lại để tránh đếm trùng cùng một PDF.

- Bảng đã parse thành Markdown ở candidate cuối: **19** (high 5, medium 6, low 8).
- Cảnh báo `rejected_table` từ pilot: **113** lần, trên **66** trang của **5** file.
- Cảnh báo format/OCR khác trong candidate cuối: **35** record.
- Mỗi cảnh báo pilot có thể lặp cùng trang nếu parser phát hiện nhiều fragment; khi kiểm PDF chỉ cần mở một lần theo từng trang.

## 1. Bảng trong candidate cuối cần kiểm

| Severity | Doc | Trang | Dòng | Shape | Risk | Preview |
|---|---|---:|---:|---|---|---|
| high | `TT-47-2024-BGTVT` | 42 | 962-970 | `5,5,5,5,5,5,5,5,5` | duplicated_cell_content, auto_explanation_after_table | \| Danh mục \| Các lần kiểm định trong ngày — Lần 1 \| Các lần kiểm định trong ngày — Lần 2 \| Các lần kiểm định trong ngày — Lần 3 \| Ghi chú \| \| --- \| --- \| --- \| --- \| --- \| |
| high | `TT-47-2024-BGTVT` | 43 | 991-999 | `4,4,4,4,4,4,4,4,4` | duplicated_cell_content, auto_explanation_after_table | \| TT \| Loại phương tiện \| Chu kỳ (tháng) — Chu kỳ đầu (1) \| Chu kỳ (tháng) — Chu kỳ định kỳ (2) \| \| --- \| --- \| --- \| --- \| |
| high | `TT-47-2024-BGTVT` | 55 | 1403-1411 | `4,4,4,4,4,4,4,4,4` | duplicated_cell_content, auto_explanation_after_table | \| TT \| Thông số \| Giá trị \| Kết luận \| \| --- \| --- \| --- \| --- \| |
| medium | `TT-47-2024-BGTVT` | 65 | 1700-1706 | `3,3,3,3,3,3,3` | auto_explanation_after_table | \| STT \| Nội dung tính toán \| Nội dung cải tạo \| \| --- \| --- \| --- \| |
| medium | `TT-47-2024-BGTVT` | 68 | 1763-1765 | `5,5,5` | auto_explanation_after_table | \| Biển số đăng ký \| Số động cơ \| Số khung \| Loại phương tiện \| Nhãn hiệu-số loại \| \| --- \| --- \| --- \| --- \| --- \| |
| medium | `TT-47-2024-BGTVT` | 68 | 1768-1771 | `4,4,4,4` | auto_explanation_after_table | \| TT \| Tổng thành, hệ thống, nội dung cải tạo(*) \| Theo thiết kế (**) \| Kết quả kiểm tra thực tế(***) \| \| --- \| --- \| --- \| --- \| |
| medium | `TT-47-2024-BGTVT` | 70 | 1817-1819 | `5,5,5` | auto_explanation_after_table | \| Biển số đăng ký \| Số động cơ \| Số khung \| Loại phương tiện \| Nhãn hiệu-số loại \| \| --- \| --- \| --- \| --- \| --- \| |
| high | `TT-47-2024-BGTVT` | 70 | 1822-1825 | `4,4,4,4` | duplicated_cell_content, auto_explanation_after_table | \| TT \| Tổng thành, hệ thống, nội dung cải tạo(*) \| Theo thiết kế(**) \| Kết quả kiểm tra thực tế(***) \| \| --- \| --- \| --- \| --- \| |
| medium | `TT-47-2024-BGTVT` | 75 | 1957-1965 | `5,5,5,5,5,5,5,5,5` | auto_explanation_after_table | \| ST T \| Thông số kỹ thuật \| Đơn vị \| Xe cơ giới trước cải tạo \| Xe cơ giới sau cải tạo \| \| --- \| --- \| --- \| --- \| --- \| |
| medium | `TT-47-2024-BGTVT` | 76 | 1970-1975 | `5,5,5,5,5,5` | auto_explanation_after_table | \| 8 \| Số người cho phép chở (ngồi/đứng/nằm): (không bao gồm người lái) \| người \|  \|  \| \| --- \| --- \| --- \| --- \| --- \| |
| high | `TT-13-2025-BCA-P2` | 5 | 104-106 | `2,2,2` | duplicated_cell_content, auto_explanation_after_table | \| Công an quy định cấp, thu hồi chứng nhận đăng ký xe, biển số xe cơ giới, xe máy \| Căn cứ Thông tư số 79/2024/TT-BCA ngày 15/11/2024 của Bộ trưởng Bộ \| \| --- \| --- \| |

## 2. Pilot bị từ chối: kiểm theo trang PDF

| Doc | File | Trang | Số cảnh báo | Loại cảnh báo | Mức cao nhất |
|---|---|---:|---:|---|---|
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan1.md` | 1 | 1 | too_few_rows×1 | medium |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan1.md` | 2 | 2 | fragmented_cells×2 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 11 | 2 | fragmented_cells×2 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan1.md` | 12 | 1 | too_few_columns×1 | medium |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 12 | 6 | fragmented_cells×6 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 13 | 4 | fragmented_cells×3, too_few_columns×1 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 14 | 3 | fragmented_cells×3 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 15 | 3 | fragmented_cells×3 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 16 | 1 | fragmented_cells×1 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 35 | 1 | too_few_columns×1 | medium |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 39 | 1 | fragmented_cells×1 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 40 | 2 | fragmented_cells×2 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 41 | 1 | fragmented_cells×1 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 42 | 3 | too_few_columns×3 | medium |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 43 | 2 | fragmented_cells×1, too_few_columns×1 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 44 | 1 | too_few_columns×1 | medium |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 46 | 1 | fragmented_cells×1 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 47 | 1 | fragmented_cells×1 | high |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 58 | 1 | too_few_columns×1 | medium |
| `LAW-TTATGTDB-2024` | `data\laws\preprocessed\_pilot\LAW-TTATGTDB-2024\LAW-TTATGTDB-2024__phan2.md` | 59 | 1 | too_few_columns×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan2.md` | 2 | 1 | too_few_columns×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan2.md` | 5 | 1 | too_few_columns×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan2.md` | 6 | 1 | too_few_columns×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan2.md` | 7 | 2 | fragmented_cells×1, too_few_columns×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan2.md` | 9 | 1 | too_few_columns×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan2.md` | 10 | 1 | too_few_columns×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 11 | 1 | too_few_rows×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 18 | 1 | too_few_rows×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 19 | 2 | too_few_columns×2 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 23 | 1 | too_few_rows×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 24 | 3 | boundary_fragments×1, fragmented_cells×2 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 25 | 3 | boundary_fragments×1, fragmented_cells×1, too_few_rows×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 26 | 1 | too_few_rows×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 31 | 1 | wide_sparse_table×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 49 | 1 | wide_sparse_table×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 50 | 1 | wide_sparse_table×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 80 | 1 | wide_sparse_table×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 81 | 2 | too_few_columns×1, too_few_rows×1 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 82 | 1 | wide_sparse_table×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 85 | 4 | fragmented_cells×3, too_few_columns×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 86 | 2 | too_few_columns×2 | medium |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 87 | 4 | fragmented_cells×1, too_few_columns×3 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 88 | 6 | fragmented_cells×2, too_few_columns×4 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 90 | 1 | wide_sparse_table×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 91 | 1 | wide_sparse_table×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 92 | 1 | wide_sparse_table×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 93 | 1 | wide_sparse_table×1 | high |
| `TT-13-2025-BCA` | `data\laws\preprocessed\_pilot\TT-13-2025-BCA\TT-13-2025-BCA__phan1.md` | 94 | 1 | wide_sparse_table×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 30 | 1 | too_few_columns×1 | medium |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 32 | 2 | wide_sparse_table×2 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 33 | 2 | boundary_fragments×1, too_few_columns×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 35 | 1 | wide_sparse_table×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 38 | 1 | boundary_fragments×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 46 | 2 | too_few_columns×1, too_few_rows×1 | medium |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 47 | 5 | too_few_columns×3, too_few_rows×2 | medium |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 50 | 2 | fragmented_cells×1, too_few_columns×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 51 | 2 | boundary_fragments×1, wide_sparse_table×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 55 | 1 | too_few_rows×1 | medium |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 60 | 2 | wide_sparse_table×2 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 61 | 1 | too_many_tiny_cells×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 62 | 1 | wide_sparse_table×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 63 | 1 | fragmented_cells×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 66 | 1 | too_many_tiny_cells×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 72 | 1 | wide_sparse_table×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 73 | 1 | wide_sparse_table×1 | high |
| `TT-47-2024-BGTVT` | `data\laws\preprocessed\_pilot\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md` | 80 | 1 | boundary_fragments×1 | high |

## 3. Format/OCR warnings khác

| Severity | Doc | Trang | Risk | Chi tiết |
|---|---|---|---|---|
| low | `LAW-TTATGTDB-2024-P1` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\easy-native-p1-20260906\candidate\LAW-TTATGTDB-2024-P1\LAW-TTATGTDB-2024__phan1.md:preamble_without_article |
| low | `LAW-TTATGTDB-2024-P2` | — | duplicate_articles=[], missing_articles=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23] | Có thể là văn bản chia phần/phụ lục; xác nhận khi review. |
| low | `LAW-TTATGTDB-2024-P2` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\easy-native-p2-20260906\candidate\LAW-TTATGTDB-2024-P2\LAW-TTATGTDB-2024__phan2.md:preamble_without_article |
| low | `LAW-DUONGBO-2024` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\easy-native-law-duongbo-20260906\candidate\LAW-DUONGBO-2024\LAW-DUONGBO-2024.md:preamble_without_article |
| medium | `ND-165-2024` | 41 | mixed_page_number×1 |   4I 4. Tổ chức tư vấn thẩm tra an toàn giao thôn |
| medium | `ND-165-2024` | 8, 17, 20, 38, 53, 67 | ocr_symbol_junk×8 |   § # Chương III PHẦN ĐẤT ĐỂ BẢO VỆ, BẢO TRÌ ĐƯỜ |
| low | `ND-165-2024` | — | duplicate_articles=[], missing_articles=[47] | Có thể là văn bản chia phần/phụ lục; xác nhận khi review. |
| low | `ND-165-2024` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\nd1652024-ocr-gemini-20260907\candidate_gemini_cleanup_v3\ND-165-2024\ND-165-2024.md:preamble_without_article |
| low | `ND-168-2024` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\nd168-full-v2-20260906-clean3\candidate_official_consensus\ND-168-2024\ND-168-2024.md:preamble_without_article |
| high | `TT-47-2024-BGTVT` | 28, 29, 40, 42, 46, 55, 56, 57, 58, 63, 68, 70, 74, 75, 88, 89 | bad_character×16 | OCR checker warning; đối chiếu PDF gốc. |
| medium | `TT-47-2024-BGTVT` | 28, 41, 52, 56, 65, 66 | suspect_clause_marker×6 | OCR checker warning; đối chiếu PDF gốc. |
| medium | `TT-47-2024-BGTVT` | 28, 41, 52, 56, 57, 59, 63, 65, 66 | suspect_point_marker×14 | OCR checker warning; đối chiếu PDF gốc. |
| low | `TT-47-2024-BGTVT` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\tt47-token-eval-20260906\candidate_gemini_cleanup_v3\TT-47-2024-BGTVT\TT-47-2024-BGTVT.md:preamble_without_article |
| medium | `TT-65-2024-BCA` | 9 | suspect_clause_marker×1 | OCR checker warning; đối chiếu PDF gốc. |
| medium | `TT-65-2024-BCA` | 9 | suspect_point_marker×1 | OCR checker warning; đối chiếu PDF gốc. |
| low | `TT-65-2024-BCA` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\easy-scan-tt65-20260906\candidate_gemini_cleanup_v2\TT-65-2024-BCA\TT-65-2024-BCA.md:preamble_without_article |
| medium | `TT-79-2024-BCA` | — | duplicate_frontmatter_blocks=2 | Có nhiều block frontmatter; cần giữ một header chuẩn trước khi index. |
| medium | `TT-79-2024-BCA` | 48 | ocr_quote_junk×1 | [Cần điền thông tin] năm[Cần điền thông tin] "_.. Khối lượng bản thân[Cần điền thông tin] KB |
| low | `TT-79-2024-BCA` | — | duplicate_articles=[1, 2, 3], missing_articles=[] | Có thể là văn bản chia phần/phụ lục; xác nhận khi review. |
| low | `TT-79-2024-BCA` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\tt79-gemini-resume-20260907\candidate_gemini_cleanup_v3\TT-79-2024-BCA\TT-79-2024-BCA.md:preamble_without_article |
| medium | `ND-241-2026` | 51 | suspect_clause_marker×1 | OCR checker warning; đối chiếu PDF gốc. |
| medium | `ND-241-2026` | 51, 76, 77 | suspect_point_marker×3 | OCR checker warning; đối chiếu PDF gốc. |
| medium | `ND-241-2026` | 41, 65 | ocr_symbol_junk×2 | iang -345 \| 34 \| Tỉnh Cà Mau \| l= lglglg Š O $ ` Q  |
| low | `ND-241-2026` | — | duplicate_articles=[1, 2, 3], missing_articles=[] | Có thể là văn bản chia phần/phụ lục; xác nhận khi review. |
| low | `ND-241-2026` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\nd2412026-ocr-gemini-20260907\candidate_gemini_cleanup_v3\ND-241-2026\ND-241-2026.md:preamble_without_article |
| low | `TT-105-2026-BCA` | — | duplicate_articles=[], missing_articles=[5] | Có thể là văn bản chia phần/phụ lục; xác nhận khi review. |
| low | `TT-105-2026-BCA` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\easy-scan-tt105-20260906\candidate_gemini_cleanup_v2\TT-105-2026-BCA\TT-105-2026-BCA.md:preamble_without_article |
| medium | `TT-13-2025-BCA-P1` | 35, 42, 45, 51, 72 | suspect_clause_marker×5 | OCR checker warning; đối chiếu PDF gốc. |
| medium | `TT-13-2025-BCA-P1` | 35, 42, 44, 45, 51, 54, 72 | suspect_point_marker×7 | OCR checker warning; đối chiếu PDF gốc. |
| low | `TT-13-2025-BCA-P1` | — | duplicate_articles=[10, 14], missing_articles=[] | Có thể là văn bản chia phần/phụ lục; xác nhận khi review. |
| low | `TT-13-2025-BCA-P1` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\easy-native-tt13-p1-20260906\candidate_gemini_cleanup_v3\TT-13-2025-BCA-P1\TT-13-2025-BCA__phan1.md:preamble_without_article |
| low | `TT-13-2025-BCA-P2` | — | duplicate_articles=[1, 2, 3], missing_articles=[] | Có thể là văn bản chia phần/phụ lục; xác nhận khi review. |
| low | `TT-13-2025-BCA-P2` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\easy-native-tt13-p2-20260906\candidate\TT-13-2025-BCA-P2\TT-13-2025-BCA__phan2.md:preamble_without_article |
| low | `TT-51-2025-BCA` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\easy-scan-tt51-20260906\candidate_gemini_cleanup_v3\TT-51-2025-BCA\TT-51-2025-BCA.md:preamble_without_article |
| low | `ND-238-2026` | — | chunk_warning | data\laws\preprocessed\_runs\ocr_v2\scan-nd238-20260907\candidate_gemini_cleanup_v2\ND-238-2026\ND-238-2026.md:preamble_without_article |

## 4. Cách kiểm thủ công

1. Mở PDF gốc đúng trang trong cột `Trang`.
2. Với bảng candidate: đối chiếu từng hàng/cột với dòng Markdown.
3. Với `rejected_table`: xem lại toàn bộ vùng bảng trên trang; không dùng bản parse đó để index nếu chưa xác nhận.
4. Với format/OCR warning: đối chiếu đoạn/cấu trúc bị nêu; không tự sửa nếu chưa xác nhận bản PDF.
5. Không xoá dữ liệu chỉ dựa trên cảnh báo; ghi bản sửa và lý do vào log.
