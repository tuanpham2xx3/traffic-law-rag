# Rà soát và làm sạch phụ lục biểu mẫu — 2026-09-09

## Kết quả

Đã chạy lại pipeline `scripts/clean_selected_ocr_9router.py` trên 14 tài liệu trong workspace cô lập:

`data/laws/preprocessed/clean-gemini-9router-20260908/`

Phạm vi phụ lục biểu mẫu/bảng: TT-51 (p.4), TT-13 phần 1 (p.30–94), TT-13 phần 2 (p.1–12), TT-47 (p.28–89), TT-79 (p.37–73), NĐ-241 (p.32–77), TT-65 (p.8–9) và TT-105 (p.7–8).

Các xử lý chính:

- Ưu tiên text layer gốc của PDF khi có thể; đối chiếu ảnh PDF cho các trang scan.
- Xóa ký tự riêng tư, dấu/đường viền OCR, số trang bị dính và ghi chú nội bộ `Ghi chú OCR` khỏi corpus.
- Chuẩn hóa checkbox thành `[ ]` và trường trống thành một `[Cần điền thông tin]` cho mỗi trường logic.
- Chuẩn hóa marker chú thích và mục đánh số; không tự đánh lại các mục bị thiếu trong chính PDF gốc.
- Dựng lại dạng semantic cho các bảng bị OCR làm phẳng, giữ đủ tên cột, hàng mẫu trống và giá trị nhìn thấy.
- Dựng lại các biểu mẫu khó đọc: TT-13 phần 1 p.80, p.82, p.90; TT-47 p.30; TT-65 p.9; TT-79 p.43.
- TT-47 đã bổ sung semantic reconstruction cho p.37, p.50, p.55, p.63–65, p.75–76 và p.80: mỗi hàng ghi rõ `tên cột=giá trị`, khôi phục STT bị rơi, tách nested row (Xi téc 10.1/10.2), tách khu vực chữ ký khỏi bảng, và giữ `---` là “không áp dụng”.
- TT-47 p.43–45 được dựng lại như một bảng logic duy nhất “Chu kỳ kiểm định”: p.43 chứa các dòng TT 1–2.2, p.44 chứa TT 2.3–8.3 và hướng dẫn (1)–(3), p.45 chứa chú thích (4). Các cột TT, Loại phương tiện, Chu kỳ đầu (1), Chu kỳ định kỳ (2) và cột gộp “Chu kỳ kiểm định (tháng)” của nhóm xe mô tô được gắn rõ; ô trống được giữ nguyên theo PDF gốc.
- Bundle review toàn bộ bảng nằm tại `docs/03-corpus-data/table-review-bundle-2026-09-09.md`; phần A2 của mỗi bảng là danh sách hàng/cột phục vụ đối chiếu thủ công.
- Giữ PDF gốc bất biến và sao chép vào thư mục `source_pdfs/` để đối chiếu.

## Kiểm thử đã chạy

```text
py -3 -m py_compile scripts/clean_selected_ocr_9router.py
py -3 scripts/clean_selected_ocr_9router.py
py -3 scripts/qa_clean_9router.py
py -3 -m pytest tests/test_ocr_apply_gemini_cleanup.py tests/test_table_semantics.py tests/test_table_review_bundle.py -q
```

QA tài liệu: 14/14 file có dải trang liên tục; `|` = 0; `§` = 0; dấu thay thế Unicode = 0; control characters = 0; các residual OCR đã biết = 0. Bộ test cleanup/semantic/bundle: 21 passed. NĐ-165 p.76 được giữ là trang nguồn rỗng có ghi chú xác minh. Hash các PDF nguồn không đổi.

## Danh sách cần xem thủ công trước khi index

- **TT-79 p.37–43:** biểu mẫu chứng nhận đăng ký xe có nhiều vùng đồ họa; p.43 đã dựng lại Mẫu ĐKX07. Các dòng ghi chú cuối p.41–42 nói “xe rơ moóc” dù tiêu đề là xe tạm thời/xe máy chuyên dùng; đây là khả năng sai ngay trong nguồn, không tự sửa.
- **TT-79 p.57–58:** hai bảng mã biển số đã được giữ thứ tự; đối chiếu nhanh một lần với PDF sau khi tách ghi chú nội bộ khỏi corpus.
- **TT-13 phần 1 p.39, p.80, p.82, p.90:** marker và bảng đã được dựng lại semantic; kiểm tra số cột/hàng mẫu bằng ảnh gốc.
- **TT-13 phần 1 p.89–90:** Mẫu 05/73 không có trang 04/73 trong PDF gốc; không tự chèn hoặc đánh số lại. Mẫu 06 có các mục I, II, III, V trong nguồn; giữ nguyên và flag để kiểm tra.
- **TT-13 phần 2 p.1–3:** bảng/chữ ký/checkbox cơ bản đã sạch; câu footer “xe rơ moóc…” không khớp tiêu đề xe máy chuyên dùng, cần xác nhận nguồn.
- **TT-47 p.30, p.32, p.37, p.43–44, p.50, p.52–55, p.63–65, p.75–76, p.80, p.84–87:** bảng kỹ thuật và giấy chứng nhận/tem kiểm định có bố cục hình ảnh; các bảng nêu trên đã có mô tả semantic rõ cột/hàng nhưng vẫn cần đối chiếu một lần với ảnh gốc trước promotion. p.43–45 và p.52–53 phải review như các span duy nhất.
- **TT-65 p.8–9:** p.9 đã dựng lại hai bảng kết quả kiểm tra và marker `(2)–(4)`; kiểm tra lại chữ ký/con dấu trên ảnh.
- **NĐ-241 p.32–77:** các mục lục và bảng bị dẹt đã dựng lại; giữ lỗi nguồn “Điều chỉnh điều chỉnh” ở p.39 trong danh sách review, không âm thầm sửa nội dung pháp lý.
- **TT-51 p.4:** PDF gốc in trùng STT 16 cho Khánh Hòa và Lai Châu; giữ nguyên để không làm sai nguồn.
- **TT-105 p.7–8:** phụ lục ít rủi ro; dot-leader ngày tháng đã đổi thành placeholder.

Các file `.clean.md` là corpus đã làm sạch để review; `ledgers/*.jsonl` chứa lịch sử thay đổi theo trang. Chỉ đưa phụ lục vào index sau khi các mục trên được xác nhận bằng PDF gốc.
