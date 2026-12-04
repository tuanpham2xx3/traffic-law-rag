# Table manual-review ledger

Generated: `2026-09-07`

Mỗi record trỏ về trang PDF và dòng Markdown tương ứng. Bảng mức `high` phải đối chiếu PDF trước khi index RAG; không tự động sửa nội dung pháp lý.

- Tổng bảng/table-like blocks: **19**
- Cần review (medium/high): **11**

## Tổng quan theo file

| Doc | Tổng bảng | High | Medium | Low | Trang cần xem |
|---|---:|---:|---:|---:|---|
| `TT-13-2025-BCA-P2` | 1 | 1 | 0 | 0 | 5 |
| `TT-47-2024-BGTVT` | 10 | 4 | 6 | 0 | 42, 43, 55, 65, 68, 70, 75, 76 |
| `TT-79-2024-BCA` | 8 | 0 | 0 | 8 | — |

## Bảng cần kiểm thủ công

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

## Cách kiểm

1. Mở đúng trang PDF theo cột `Trang`.
2. So từng cột/hàng với block Markdown ở dòng đã ghi.
3. Nếu bảng sai, giữ bản gốc và tạo bản sửa có log; không xoá bảng chỉ vì parser báo rủi ro.
