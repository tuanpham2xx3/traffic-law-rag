# Adjudication lượt rà Gemini cuối

Nguồn quyết định cuối: ảnh PDF gốc theo đúng `doc_id` và `tc_page`. Không sử dụng nguyên bản Markdown do Gemini viết lại.

## Kết quả chạy

- 7 file Markdown, 71 trang.
- Model: `ag/gemini-3.1-pro-low` qua 9Router.
- Lỗi API: 0.
- Gemini đánh dấu clean: 60 trang.
- Gemini đánh dấu có vấn đề: 11 trang, sinh 19 đề xuất cần phân xử.

## Chấp nhận sau khi đối chiếu PDF

- ND-166 p.4: `m2` → `m²` tại bốn diện tích; số giữ nguyên.
- ND-166 p.20: phục hồi `KT. THỦ TƯỚNG`, `PHÓ THỦ TƯỚNG`; `pvc 40e` → `pvc 40b`.
- ND-166 p.23: chú thích của tên cơ sở đăng kiểm là số `5`, không phải `2`.
- ND-166 p.32: bỏ HTML `&nbsp;`; dựng lại đúng bốn cột và ba dòng của bảng loại phôi từ ảnh PDF.
- TT-11 p.2: `Giấy chứng nhận` viết hoa đúng như PDF.

## Bác bỏ

- Không thêm từ `nhiệm vụ` vào căn cứ của TT-11: PDF chỉ ghi `chức năng, quyền hạn`.
- Không đổi `Giải thích thuật ngữ` thành `Giải thích từ ngữ`: PDF ghi `Giải thích thuật ngữ`.
- Không xóa dấu `##` của tiêu đề Điều: đây là Markdown phục vụ parser, không phải ký tự OCR trong nội dung pháp lý.
- Không bỏ định dạng đậm ở khối chức danh/chữ ký.
- Không xóa nội dung Biểu 3a, Biểu 3b, Biểu 4 hoặc placeholder `...` của biểu mẫu.
- Không đổi `[Cần điền thông tin]` trở lại dấu chấm; đây là nhãn semantic của ô trống, không phải dữ kiện pháp lý.

## Kết luận

Không còn đề xuất Gemini nào được phép tự áp dụng. Các đề xuất liên quan layout còn lại là false positive hoặc nội dung biểu mẫu cần giữ. Bản canonical nằm trong `documents/normative` và `documents/forms_raw`; thư mục `documents` do Gemini sinh chỉ dùng audit.
