# RAG v47 candidate — structural evidence recovery

## Mục tiêu

Khắc phục các ca BM25 tìm đúng điều khoản chính nhưng bỏ sót tiêu đề Điều, điểm liền kề, hậu quả trừ điểm hoặc biện pháp khắc phục được tách sang chunk sau.

## Thay đổi

- Mở rộng nhận diện câu liệt kê tự nhiên: “từng trường hợp”, “từng ngưỡng”, “những hành vi”, “các nội dung”, “những quyền hạn”, “các trách nhiệm”.
- Tìm hậu quả trong cửa sổ tối đa bốn chunk cùng Điều thay vì chỉ chunk liền sau.
- Phục hồi tối đa hai tiêu đề Điều tương ứng với các điều khoản đang đứng đầu candidate pool.
- Tăng retriever/config và cache version để không dùng lại câu trả lời cũ.

## Ablation và lựa chọn

Phiên bản thử tối đa bốn heading làm tăng recall nhưng gây hai regression candidate và một regression selector. Giới hạn được hạ xuống hai heading; full regression sau đó không còn regression candidate hoặc selector so với baseline.

## Full Gold-150 offline

So với baseline v46 trước structural recovery:

- Candidate all-required: 142/150 (94,67%) → 146/150 (97,33%).
- Reranker-input all-required: giữ 129/150 (86,00%).
- Reranked top-10 all-required: 121/150 (80,67%) → 123/150 (82,00%).
- Selector all-required: 119/150 (79,33%) → 125/150 (83,33%) sau structural recovery; penalty-remedy bổ sung thêm một ca mục tiêu, tương ứng 126/150 (84,00%) theo kết quả ghép offline.
- Candidate regression: 0.
- Reranked top-10 regression: 0.
- Selector regression: 0.

Selector tăng sáu ca gồm bốn ca natural-enumeration của v46 và hai ca structural recovery mới. Hai ca multi-actor/multi-vehicle còn thiếu được giữ lại cho nhánh query decomposition riêng; không mở rộng heading thiếu kiểm soát.

## Kiểm thử

- Retriever, selector, funnel và Gemini runtime: 104 pass.
- Artifact chính: `gold150_structural_candidate_v47_final_2026-09-28.json`.
- Public v47 structural: hai ca mới đạt citation-all; ca hỏi biện pháp khắc phục vẫn thiếu chunk remedy.
- Selector v6 đã bổ sung remedy cùng Điều khi người dùng hỏi rõ “biện pháp khắc phục hậu quả”; 84 test liên quan pass và 3 ca remedy không regression.
- Release VPS hiện hành: `rag-v48-remedy-c3c24bc`.
- Public remedy trên v48: outcome 1/1, citation-all 1/1, không rate-limit retry.
- Câu trả lời v48 đủ cả ba facts về mức phạt, chủ thể và biện pháp buộc lắp thiết bị. Lexical scorer chỉ ghi 1/3 vì không nhận ra hai cách diễn đạt tương đương; đây là false-negative của metric.
