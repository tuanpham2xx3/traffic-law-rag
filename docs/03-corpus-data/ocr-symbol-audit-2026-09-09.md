# OCR ký tự lạ / checkbox — 2026-09-09

## Kết luận nhanh

- Các file Markdown sạch trong `clean-gemini-9router-20260908` không còn ký tự Private Use hoặc ký tự thay thế.
- Các glyph checkbox do font/OCR tạo ra đã được đổi thành `[ ]` trong bundle review và candidate embedding index.
- `raw_cells` của sidecar pending cũ có thể vẫn giữ glyph gốc để truy nguyên PDF; phần này không được nạp vào candidate index.
- Chuỗi `Tên cột=Giá trị` là định dạng machine-readable của semantic fact. Bundle review đã hiển thị lại thành `Tên cột: Giá trị`; ô rỗng hiển thị `[trống]`, không còn `=;`.

## Kiểm tra sau khi clean

| Artifact | Private-use / replacement | `=;` rỗng |
|---|---:|---:|
| `docs/03-corpus-data/table-review-bundle-2026-09-09.md` | 0 | 0 |
| `docs/03-corpus-data/table-review-bundle-all-2026-09-09.md` | 0 | 0 |
| `data/laws/chunks-candidates/table-facts-20260909/` | 0 | 0 |

Các ô `[ ] Có/Không`, `[ ] Một phần/[ ] Toàn phần` là lựa chọn biểu mẫu có nghĩa, không phải dữ liệu pháp lý mới.
