# TRAIN V1 Fast-Lane Design

## Intent

Hoàn thiện một bộ TRAIN v1 có thể kiểm chứng từ phạm vi gần TRAIN hiện tại,
không để việc rà toàn bộ 586 packet / 5.412 body chặn tiến độ. Mọi quyết định
phải có nguồn, hash và trạng thái rõ ràng; không đổi artifact lịch sử.

## Goals

- Rà đúng 120 substantive body hiện chưa có trong bounded Silver.
- Điều phối theo batch 10 body, checkpoint 20/60/120.
- Có một controller duy nhất với trạng thái `pending`, `reviewed`, `verified`,
  `admitted`, `blocked`.
- Mỗi answer unit có exact quote, source/body hash, family và provenance Codex.
- Tính tiến độ bằng số body đã verified trên 120.
- Sau 20 body, đo throughput thực tế; dưới 15 body/giờ thì dừng batch tiếp theo
  tại gate để chẩn đoán nút thắt, không tiếp tục chạy âm thầm.

## Non-goals

- Không tuyên bố coverage toàn corpus.
- Không xử lý 586 packet trong fast lane.
- Không gọi 9Router hoặc provider ngoài; provider calls bằng 0.
- Không tự đưa body vào TRAIN chỉ vì có split hoặc trùng hash.
- Không sửa nguồn, Gold/heldout registry hay artifact đã pin.

## Approach selected

Áp dụng hai tầng. Tầng fast lane xử lý 120 body gần TRAIN và tạo dataset v1;
tầng coverage mở rộng giữ nguyên queue 586 packet để làm sau. Controller và
verifier được dựng trước, sau đó review theo batch. Aggregate chỉ đóng lại ở
checkpoint 20/60/120 để giảm thao tác lặp.

## Done contract

Fast lane chỉ PASS khi 120/120 body có disposition được xác minh; không còn
`pending` hoặc `reviewed`; mọi unit admitted qua source/hash/split/protected
gate; các mục không đủ chứng cứ ở `blocked`; train/validation/test được freeze;
baseline cùng giao thức được ghi nhận. Nếu throughput gate thất bại sau 20 body,
trạng thái là `STOP_NOT_MET_THROUGHPUT` kèm số liệu và nút thắt, không phải done.
