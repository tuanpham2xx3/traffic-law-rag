# Kết quả thử bộ 40 câu validation đơn ý

Đã hoàn thành40 câu từ40 nhóm quan hệ nguồn độc lập, thuộc8 văn bản. Mỗi câu có required fact, quote nguyên văn, chunkID, hash nguồn và số trang PDF. Codex soạn, rà nguồn và có một lượt Codex khác rà chéo; provider calls=0. Không mở nội dung Gold/test.

- Bộ câu hỏi: `validation.jsonl`; xem trực quan: `review.html`.
- Báo cáo baseline: `../question-pool-train-v1-independent-validation40-baseline-v2/summary.json`.
- Kiểm chứng nguồn/token/pool: `../question-pool-train-v1-independent-validation40-preflight-v2/summary.json`.
- V1 giữ nguyên để truy vết; câu04 được thu hẹp phạm vi trongV2 sau rà chéo.

| Chỉ số trên40 câu | BM25 | BM25 + reranker INT8 hiện có |
|---|---:|---:|
| Có positive trong top10 |40/40|40/40|
| MRR@10 |0,87417|0,97500|
| nDCG@10 |0,90467|0,98155|

Reranker đặt positive hạng1 ở38 câu, hạng2 ở2 câu. Không fallback. Với pool50, batch4, CPU2 threads: tổng thời gian P50≈2,08s/P95≈3,45s; RSS tiến trình đỉnh lấy mẫu≈657MB. Đây là số đo local, không phải benchmark FE/BE live.

40/40 quote nhìn thấy ở passage runtime, pair dài nhất149/384 token. Đã pin2.000 đoạn ứng viên. Chỉ gán positive cho40 đoạn được kiểm; đoạn còn lại chưa có nhãn, không mặc định negative.

Bộ này có chủ đích đơn giản;32/40 câu đến từ hai luật. Kết quả không đại diện câu đa ý, hội thoại hoặc toàn miền. Đây là đánh giá theo nguồn đã khóa, không chứng nhận hiệu lực pháp luật hiện hành.

## Quyết định

Gate tạo câu và preflight: **PASS**. Chưa train model mới.

Nhánh chọn model cải thiện: **STOP_NOT_MET_VALIDATION_HEADROOM**. Ngưỡng cũ yêu cầu tăng nDCG thêm0,02; baseline0,98155 khiến mục tiêu thành1,00155, vượt tối đa1. Giữ ngưỡng và ghi rõ không khả thi; không hạ ngưỡng sau khi thấy điểm. Dùng40 câu này làm bộ kiểm tra câu đơn ý độc lập. Một thí nghiệm cải thiện sau này cần protocol khó hơn và mục tiêu khả thi chốt trước khi đánh giá model mới.

36 test liên quan pass. Các hạng mục train/release còn lại của kế hoạch tổng chưa được tuyên bố hoàn thành.
