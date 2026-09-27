# RAG v46 candidate — all-required citation funnel

## Phát hiện

Báo cáo funnel trước đó đọc `data/laws/runtime/corpus/current`, trong khi release đang dùng là `corpus-v2-20260926-validity-v10`. Vì vậy 13 ca từng bị gắn `corpus_missing` là sai do corpus local đã cũ.

Đối chiếu lại với release v10:

- 120/120 vị trí Gold của 33 ca citation-all còn thiếu tồn tại chính xác trong corpus.
- Không cần remap Gold-ID ở tập này.
- Any-hit trên full Gold-150: candidate, reranker input, reranked top-10 và selector đều 150/150.

## Funnel đủ toàn bộ nguồn bắt buộc

Metric mới đo mọi vị trí Gold, không chỉ cần một vị trí trúng:

- Candidate@50 all-required: 142/150 (94,67%).
- Reranker input@20 all-required: 129/150 (86,00%).
- Reranked top-10 all-required: 121/150 (80,67%).
- Selector all-required: 119/150 (79,33%).
- Citation all-required trên báo cáo v43: 109/150 (72,67%).

Điểm rơi đầu tiên gồm 8 ca candidate, 13 ca cutoff input-20, 11 ca reranked top-10, 15 ca selector và 7 ca generation/citation.

## Ablation độ sâu

Trên 47 ca rơi trước hoặc tại selector, cấu hình 75/30/12 so với 50/20/10:

- Reranker-input all-required: 26/47 lên 34/47.
- Reranked all-required: 18/47 lên 19/47.
- Selector all-required: 16/47 lên 17/47.

Chi phí rerank tăng 50% nhưng chỉ cứu một ca cuối, nên không chọn hướng tăng độ sâu cho VPS.

## Thay đổi selector được chọn

Nhận diện thêm các cách hỏi liệt kê tự nhiên như “các nội dung”, “những quyền hạn gì”, “các trách nhiệm gì”, và giữ bundle toàn điều khi câu hỏi thực sự yêu cầu nội dung rộng của điều đó.

Kết quả nhóm exhaustive-list:

- Trước: selector-all 20/25.
- Sau: selector-all 23/25.
- Regression: 0.

Một ca ngoài nhãn exhaustive-list nhưng có câu hỏi “các trách nhiệm gì” cũng được sửa, tổng cộng 4/15 selector-miss mục tiêu được cứu.

## Kiểm thử

- Unit selector và công cụ funnel: pass.
- Suite runtime liên quan: 109 pass, 1 lỗi RF15 đèn đỏ tồn tại từ trước, không thuộc thay đổi này.
- Cần benchmark API công khai sau deploy để xác nhận generator xuất đủ citation.
