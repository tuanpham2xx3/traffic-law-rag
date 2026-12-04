# Thử nghiệm OCR và token TT-47-2024-BGTVT

- File: 89 trang; 62 trang dùng text native, 27 trang dùng Tesseract.
- Review: Gemini 3.1 Pro Low qua 9Router, 4 worker, đủ 89/89 trang sau một lần resume.
- Lần đầu: 1.142,27 giây, đạt 88/89 vì response trang 44 tham chiếu chuỗi không tồn tại trong OCR; pipeline chủ động fail coverage.
- Resume: 227,17 giây; 88 trang dùng cache, gọi lại trang lỗi và hoàn tất.
- Token được lưu: 791.673 input, 80.852 completion, trong đó metadata ghi 430.992 reasoning; tổng provider báo 872.525, trung bình 9.803,7 token/trang.
- Giá quy đổi theo bảng giá 9Router: 10,3114 USD cho usage lưu thành công. Route Antigravity thực tế gần 0 USD tiền API, nhưng tiêu quota.
- Con số trên chưa gồm response lỗi đầu tiên ở trang 44 vì usage của response bị loại cùng lỗi validation; chi phí thực tế cao hơn nhẹ.
- Gemini phát hiện 622 issue: tự nhận 295, đưa review 183, invariant chặn 144.
- QA candidate: đủ 89 marker, 35 Điều liên tục và 379/379 chunk có trang; nhưng còn 26 lỗi deterministic, 75 ký tự private-use/control và 23 hit rác đã biết, tập trung ở phụ lục/bảng.

Kết luận: token thấp hơn ND-168 nhưng candidate chưa đạt để embedding. Cần một bước chuyên xử lý phụ lục/bảng, không nên chỉ dựa vào Gemini review toàn trang.
