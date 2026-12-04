# Bước tiếp theo: render từ proof, không bỏ chặn query

## Mục tiêu

Đưa 4 canary còn bị chặn ra khỏi trạng thái chỉ báo lỗi, nhưng không cấp phép
cho toàn bộ prose của model chỉ vì một con số hay một record đã khớp.

## Lát triển khai nhỏ nhất

1. Giữ các legal unit đã qua hard gate cũ; không sửa corpus/reranker để che lỗi.
2. Với unit chưa được chứng minh, chọn fallback có nhãn **trích đoạn nguồn**
   từ cited/admitted chunks, kiểm tra identity, body, heading, exception links.
   Không đổi trạng thái này thành answered, không hiển thị prose bị rejected.
3. Render thông tin ngày từ target/date facts; giữ trường hợp hiệu lực riêng.
   Nhận câu hỏi follow-up phải liên kết ngày gốc với context thực, không đoán.
4. Với bài thi: nguồn hiện có chỉ chứng minh quy tắc lý thuyết của hạng cụ thể.
   Cần thêm scope phục hồi điểm/cấp mới và điều kiện heading trước kết luận.
   Nếu hiển thị phép tính, ghi rõ giả định từ câu/context người dùng;
   chưa xác nhận fatal question thì không tự đặt false.
5. Sau đó mở rộng grammar/proof cho các proposition khác, không cố hợp thức hóa
   prose tự do bằng vài keyword hoặc một phiếu Gemini.

## Nghiệm thu bắt buộc

- Đối chứng đảo ngày/đảo phủ định, đổi hạng, đổi đơn vị, bỏ ngoại lệ đều không
  trở thành accepted legal unit.
- Trích đoạn không có câu ngoài nguồn, source quote/offset/hash đúng; PDF và
  citation trỏ đúng document/page; source metadata thiếu/mâu thuẫn thì unknown.
- Mỗi ý phụ phát sinh phải có proof; thiếu mapping không tính là full coverage.
- Frozen 90 không có mới lọt sai; canary 12 giữ nguyên câu hỏi và cached drafts.
  Báo riêng answered/partial/source_excerpt/evidence_gap, không gộp thành pass.
- Chỉ mở 48 câu còn lại nếu mức từ chối sai đạt gate đã định hoặc gate được
  thay đổi có lý do và ghi nhận trước chạy. Không tự đổi mẫu số sau kết quả.
- Memory/session behavior và applicability timeline vẫn cần kiểm thử riêng.

## Triển khai

Code mới vẫn ở local candidate. Live v83 không được thay bằng local runtime cũ.
Khi đủ gate mới port đúng các file và adapter cần thiết, flags mặc định tắt,
cache identity mới, release manifest/rollback và E2E trên staging.
