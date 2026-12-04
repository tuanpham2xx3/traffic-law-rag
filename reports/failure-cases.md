# Failure cases và trạng thái xử lý

## Đã đóng

- Tốc độ trên 20 đến 35 km/h bị hỏi lại: đã sửa parser band.
- Xe ưu tiên bị hỏi loại phương tiện: đã bổ sung route định nghĩa chung.
- So sánh nồng độ cồn bị hiểu thành tốc độ: đã ưu tiên intent alcohol.
- Khí thải xe máy trên 5 năm thiếu fact/citation: đã dùng contract đã review.
- Bảo hiểm và đổi GPLX nước ngoài bị trả `completed`: đã chuyển thành refusal ngoài phạm vi.
- Vượt xe bị evaluator gắn forbidden claim sai: đã xử lý polarity/negation.
- TT65 effective date dùng citation build cũ: đã đổi sang chunk live `0051`.
- Load test không gửi request: harness gửi trước khi guest bootstrap ổn; đã thêm settling window 1,5 giây.
- Load 10 bằng 10 Chromium context làm quá tải máy test và timeout; đã tách benchmark API 10 guest để đo đúng BE. Kết quả 10/10 accepted và terminal.

## Theo dõi, không chặn demo

- Một câu đăng ký trực tuyến có citation thừa, làm precision tổng còn 95,83%.
- Cần chạy soak/load lớn hơn khi chốt cấu hình production thay vì demo.
