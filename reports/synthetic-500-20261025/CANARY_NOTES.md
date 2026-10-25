# Các lỗi phát hiện khi điều phối rà canary

1. s500_0001: câu hỏi đổi đối tượng được kéo từ "xe được cứu hộ" thành "xe cứu hộ". Judge cùng model đã bỏ sót. Regression phải chuẩn hóa xuống dòng PDF trước khi so vai trò; kiểm tra substring nguyên xi không bắt được "xe được cứu\nhộ".
2. Một số heading_chain của corpus chứa đoạn văn cuối điều trước. Source packet hiện chỉ nhận heading có dạng Điều/Chương/Mục và giới hạn độ dài; quote chứa quy tắc phải nằm trong body của chunk. Không được dùng đoạn văn bị gắn nhầm vào heading làm evidence cho citation của điều khác.
3. TT-13-2025-BCA-P1 không phải toàn bộ là đường bộ. Root Điều 1/5 liên quan đường sắt; Điều 2/3 đường thủy; Điều 4 có phạm vi nhiều phương thức. Pipeline 500 chỉ nhận root 6/7/9/10/11/12, theo thứ tự anchor thật trong corpus; không tin chunk_id giả do parser nhận nhầm tham chiếu "điều 5, 6..." thành đầu điều. Root 6/7 gán nhóm GPLX, 9/10/11 nhóm quy tắc đường bộ, 12 đăng ký xe.

Chứng cứ: các chunk mở đầu Điều 1,2,3,4,5,6,7,9,10,11,12 trong source-corpus.jsonl (SHA khóa trong manifest). Phạm vi TT36/2023 đã đối chiếu thêm nguồn chính thức:
https://bocongan.gov.vn/chinh-sach-phap-luat/bai-viet/quy-dinh-quy-trinh-tuan-tra-kiem-soat-va-xu-ly-vi-pham-hanh-chinh-cua-canh-sat-duong-thuy-d1-t1115

Do canary chưa đưa vào train và chưa chạy full, preflight được sửa revision 2; manifest trước sửa giữ tại split-manifest.before-domain-qualification.json. Không sửa corpus hay Gold, không coi các mẫu đúng theo nguồn đường thủy là mẫu đúng phạm vi đường bộ.

Tỷ lệ pass của judge không phải độ chính xác pháp lý. Phải giữ lớp rà độc lập, lịch sử lỗi và gate riêng trước khi mở rộng.
