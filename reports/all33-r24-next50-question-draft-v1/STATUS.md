# 50 câu mới từ allocation r24

Đã soạn 50 câu hỏi và đáp án, kèm nguyên văn dẫn chứng, ngữ cảnh điều/khoản, hash nguồn, PDF và trang vật lý. Tác giả Codex /root; không gọi provider.

- 50 slot / 11 văn bản.
- Kiểm tra source hash, raw offset, normalized quote, PDF hash và giới hạn số trang: 0 lỗi.
- Câu hỏi tối đa 47 token; query/evidence tối đa 322/384 token, không truncation.
- Rà ba hàng TRAIN332 gần nhất cho mỗi câu: 150 cặp đã đọc, phát hiện 5 overlap fact: 008, 010, 017, 023, 037. Phần còn lại chưa được chứng nhận độc lập hay kiểm tra trùng nghĩa tuyệt đối.
- Chưa cấp nhãn negative; chưa admission TRAIN. Không gộp vào TRAIN332.

Gate: `HOLD_NOT_TRAIN_READY`. Quyền soạn câu từ preflight không chứng minh novelty, protected alias closure hoặc nhãn TRAIN.

Xem `review.html`, `questions.jsonl` và `../all33-r24-next50-question-audit-v1/novelty-receipts.jsonl`.
