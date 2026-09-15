# Giao diện review OCR

Mở trực tiếp [ocr-review.html](./ocr-review.html) bằng Chrome/Edge. Không cần chạy server.

## Cách dùng

1. Lọc `Risk Cao` trước; đây là các lỗi có thể làm sai số, điều/khoản, ký hiệu pháp lý hoặc chữ bị lỗi mã hóa.
2. Bấm `Mở PDF gốc trang ...` để đối chiếu, sau đó chọn một trong ba quyết định:
   - `Chấp nhận đề xuất`: dùng gợi ý Gemini/9Router.
   - `Giữ nguyên OCR`: đề xuất sai hoặc nội dung trong PDF đúng như OCR.
   - `Cần đối chiếu thêm`: chưa đủ chắc chắn.
3. Có thể ghi chú ngắn. Quyết định được lưu cục bộ trong trình duyệt.
4. Bấm `Xuất quyết định JSON` để tải sidecar review. File JSON này mới là đầu vào cho bước áp dụng chỉnh sửa; HTML không tự sửa Markdown.

Trang hiện chứa 536 issue trên 228 trang (53 issue risk cao). Phần `normative` là luật/văn bản chính; `forms_raw` là phụ lục/biểu mẫu.

## Sinh lại sau khi queue thay đổi

Từ root workspace chạy:

```powershell
py -3 scripts/build_ocr_review_html.py
```

HTML vẫn là artifact review-only và không thay thế `documents/normative` hoặc corpus production.
