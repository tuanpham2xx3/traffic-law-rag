# Bản nháp Silver sau duyệt lại nguồn

Gate: **PASS_REJUDGE_DRAFT**; mục tiêu550: **STOP_NOT_MET_TARGET550**.

Tổng workload 465; giữ 299 câu với 1467 đoạn không hỗ trợ đáp án đã được kiểm chứng, khác nội dung; cách ly 166 câu.

R1/R2/R3 được dựng lại từ packet hiện hành và raw response thật. Nhãn là Gemini Silver. Codex thực tế chỉ lấy mẫu 3 packet (s500_0002, s500_0003, s500_0004); không tuyên bố đã duyệt thủ công toàn bộ.

Chưa được train/deploy: còn validation/test độc lập, baseline cùng giao thức và kiểm query/passage thực tế của deployed runtime. Giữ source hold cũ. Số câu cách ly không phải tỷ lệ trả lời sai; chưa đo Recall/MRR/nDCG tại đây.

Budget/usage: {'reserved_or_sent_requests': 671, 'reported_usage': {'prompt_tokens': 7293608, 'completion_tokens': 562651, 'total_tokens': 7856259}, 'pending_or_interrupted_requests': 4, 'pending_token_reservation_proxy': 113754, 'consecutive_completed_failures': 0, 'request_limit': 1000, 'reported_token_limit': 12000000}. Đây là usage provider báo về; receipt pending vẫn giữ phần billing chưa rõ, không coi bằng0.

Hành động tiếp theo bị khóa: xử lý phần độ phủ/risk nhãn còn thiếu bằng revision có manifest riêng, rồi đánh giá độc lập trước khi train.
