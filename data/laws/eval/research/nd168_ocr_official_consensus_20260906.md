# Đánh giá OCR ND-168-2024 sau đối chiếu nguồn chính thức

- Đã OCR đủ 111/111 trang bằng Tesseract và review toàn bộ trang bằng Gemini 3.1 Pro qua 9Router.
- Gemini phát hiện 1.538 vấn đề; pipeline tự nhận 1.295, giữ lại 135 để review và chặn 108 thay đổi đụng invariant.
- Bước consensus xem xét 273 đề xuất còn liên quan, chỉ nhận 189 đề xuất được nguồn chính thức xác nhận và áp dụng thêm 52 override đã đối chiếu.
- QA cuối: 111 marker đúng thứ tự; 55/55 tiêu đề Điều liên tục; 0 ký tự điều khiển; 0 mẫu rác đã biết; 1.098/1.098 chunk có `page_start/page_end` trong phạm vi 1–111.
- 84 đề xuất không đủ bằng chứng hoặc có nguy cơ sửa sai vẫn bị từ chối. Ví dụ các đề xuất đổi `đ)` thành `d)`, `điểm e` thành `điểm c`, `công` thành `cống` không được áp dụng.
- Test OCR: 40 passed. Full suite: 1.460 passed, 2 failed ở worker/session production; cả hai tái hiện khi chạy riêng và không thuộc luồng OCR.

Kết luận: bản này đạt điều kiện làm candidate để rebuild embedding và chạy gold RAG. Chưa thay corpus/default production cho đến khi retrieval và answer regression pass.
