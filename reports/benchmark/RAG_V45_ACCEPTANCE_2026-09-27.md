# Nghiệm thu RAG v45 — 2026-09-27

## Phiên bản được nghiệm thu

- Commit: `a9c3e6f` (`Complete citations for admitted claim bundles`)
- Release VPS: `rag-v45-citations-a9c3e6f`
- API: `https://apipl.tuanpq.com`
- Corpus: corpus v2

## Kết quả

Baseline đầy đủ 150 câu trên v43:

- Trả lời đúng: 149/150 (99,33%)
- Có ít nhất một dẫn chứng đúng: 149/150 (99,33%)
- Đủ toàn bộ dẫn chứng Gold: 109/150 (72,67%)
- Không bị rate limit: 150/150

Ca duy nhất chưa đạt ở v43 đã được kiểm tra riêng trên v44 và đạt cả outcome lẫn citation. Vì vậy, bằng chứng kết hợp hiện có cho outcome và citation-any là 150/150. Đây không phải một lần chạy đơn lẻ đủ 150 câu trên v45.

v45 kiểm tra lại toàn bộ 40 câu từng thiếu citation đầy đủ:

- Trả lời đúng: 40/40 (100%)
- Có ít nhất một dẫn chứng đúng: 40/40 (100%)
- Đủ toàn bộ dẫn chứng Gold: 7/40 (17,5%)
- Rate-limit retry: 0
- Latency trung bình: 7.486 ms
- P50: 5.643 ms
- P95: 13.141 ms

Do 40 câu này đều trượt citation-all ở baseline, 7 câu mới đạt tương ứng với mức dự phóng kết hợp `116/150 = 77,33%`, tăng 4,66 điểm phần trăm. Con số này là kết quả ghép baseline v43 và kiểm tra mục tiêu v45, không được trình bày như một full-run v45.

## Kết luận kỹ thuật

v45 được giữ lại vì cải thiện độ đầy đủ của citation mà không làm giảm outcome hoặc citation-any trong tập kiểm tra mục tiêu. Thay đổi chỉ mở rộng citation khi bộ chọn đã xác nhận được một bundle pháp lý hợp lệ; không thêm luật theo từ khóa Gold và không ép nguồn khi bộ chọn chưa đủ bằng chứng.

33/40 câu còn thiếu citation-all không đồng nghĩa câu trả lời sai: chúng đều đúng outcome và có nguồn đúng. Phần còn lại tập trung ở ba tầng đã đo trước đó: nguồn không vào candidate set, nguồn bị reranker đẩy khỏi top, hoặc định danh chunk Gold lệch với corpus hiện hành. Cần cải thiện retrieval/Gold alignment thay vì tiếp tục nối thêm rule theo từng câu.

## Bằng chứng

- `public_gold150_rag_v43_2026-09-27.json`: full-run baseline 150 câu.
- `public_lastfail_rag_v44_2026-09-27.json`: xác nhận ca outcome cuối cùng.
- `public_citation40_rag_v45_2026-09-27.json`: kiểm tra lại 40 ca citation-all.
- `gold150_retrieval_funnel_v44_2026-09-27.json`: phân rã lỗi theo candidate, reranker, selector và citation.

## Bước tiếp theo được khuyến nghị

1. Chuẩn hóa lại Gold chunk ID với corpus release hiện hành để loại các lỗi đánh giá giả.
2. Tập trung candidate recall và reranker top-10 trên các ca có nguồn thật sự tồn tại.
3. Chỉ chạy lại full 150 câu khi hai tầng trên có cải thiện offline rõ ràng; không tiếp tục hard-code từng câu.
