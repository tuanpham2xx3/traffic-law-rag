# Mixed-Initiative Legal RAG – Kế hoạch triển khai

## 1. Mục tiêu

Cho phép người dùng hỏi bằng ngôn ngữ tự nhiên, tiếng lóng, câu ngắn hoặc thiếu dữ kiện mà không bị từ chối sớm. Hệ thống phải:

- hiểu ý định trước khi yêu cầu người dùng điền đủ trường;
- trả lời phần chắc chắn nếu đã có căn cứ pháp lý;
- nêu rõ giả định và thông tin còn thiếu;
- chủ động hỏi tối đa một câu làm rõ có giá trị nhất;
- không tự bịa mức phạt, điều khoản hoặc citation;
- giữ nguyên kiểm soát evidence, citation và an toàn pháp lý.

## 2. Kiến trúc đích

```text
User message
  -> Conversation Understanding
  -> Intent / assumptions / missing slots / confidence
  -> Query expansion + broad retrieval
  -> Evidence gate + claim planner
  -> Answer / partial answer / clarification
  -> Citation and safety verifier
```

Gemini tầng hiểu hội thoại được phép diễn giải câu hỏi tự nhiên nhưng không được tự đưa kết luận pháp lý. Gemini tầng trả lời chỉ được sử dụng evidence đã được retriever và selector thông qua.

## 3. Chính sách quyết định

### Mức A – Trả lời đầy đủ

Intent rõ, evidence đủ và không có xung đột. Trả lời trực tiếp, kèm citation.

### Mức B – Trả lời một phần + hỏi tiếp

Intent khá rõ nhưng thiếu một thông tin ảnh hưởng mức phạt. Trả lời quy tắc chung, nêu giả định, hỏi một câu bổ sung.

### Mức C – Nhiều cách hiểu

Đưa ra tối đa 2–3 cách hiểu hợp lý, hỏi người dùng chọn. Không đoán một cách hiểu duy nhất nếu các kết quả pháp lý khác nhau đáng kể.

### Mức D – Từ chối có kiểm soát

Chỉ dùng khi ngoài phạm vi, không tìm thấy evidence sau khi mở rộng truy hồi, evidence mâu thuẫn nghiêm trọng hoặc yêu cầu nguy hiểm/trái pháp luật.

## 4. Thay đổi parser và planner

Parser không còn là hard gate. Parser trả về:

- `intent`;
- `vehicle_candidates`;
- `conditions`;
- `assumptions`;
- `missing_slots`;
- `intent_confidence`;
- `evidence_confidence`;
- `retrieval_queries`.

Tách hai độ tin cậy:

- `intent_confidence`: hệ thống hiểu người dùng đang hỏi gì đến đâu;
- `evidence_confidence`: corpus có đủ căn cứ để kết luận đến đâu.

Ngưỡng ban đầu cần thử nghiệm:

- intent >= 0.75, evidence >= 0.70: trả lời đầy đủ;
- intent >= 0.55 hoặc evidence >= 0.45: trả lời một phần + hỏi tiếp;
- intent < 0.55: đưa các cách hiểu + hỏi lựa chọn;
- chỉ hard-refuse khi không có hướng truy hồi hợp lý hoặc ngoài phạm vi.

Các ngưỡng phải hiệu chỉnh bằng benchmark, không coi là giá trị cố định.

## 5. Query và retrieval

- Luôn chạy broad retrieval ban đầu trước khi yêu cầu làm rõ.
- Giữ `bm25_safe_router` và reranker hiện tại làm nền.
- Cho phép nhiều query nhánh khi có nhiều phương tiện, hành vi hoặc điều kiện.
- Không dùng thiếu slot làm điều kiện loại bỏ toàn bộ truy hồi.
- Giữ các recovery cấu trúc đã giúp candidate recall đạt 99,33%.
- Không thêm heuristic làm giảm Top-10 hoặc làm nhiễu câu hỏi đơn.

## 6. Answer contract

Mỗi câu trả lời phải phân biệt rõ:

1. **Thông tin chắc chắn từ văn bản** – có citation.
2. **Giả định đang sử dụng** – nói rõ cho user.
3. **Thông tin còn thiếu** – hỏi tối đa một câu chính.
4. **Giới hạn kết luận** – không khẳng định vượt evidence.

Mẫu trả lời ưu tiên:

> Nếu bạn đang nói đến [giả định], quy định chung là [evidence-backed answer]. Để xác định đúng mức/khung áp dụng, cần biết thêm [một thông tin quan trọng].

## 7. Context và bộ nhớ hội thoại

- Lưu `resolved_slots`, `assumptions`, `unresolved_slots` theo conversation.
- Lượt sau chỉ bổ sung slot còn thiếu, không hỏi lại thông tin đã có.
- Cho phép user đổi hướng; không khóa conversation vào intent cũ.
- Không đưa toàn bộ lịch sử vào prompt nếu không liên quan; dùng conversation summary có kiểm soát.

## 8. An toàn pháp lý

- Evidence gate vẫn là bắt buộc.
- Citation verifier chạy sau generation.
- Nếu thiếu căn cứ cho một claim, bỏ claim đó hoặc chuyển thành câu hỏi làm rõ.
- Không dùng Gemini tầng hội thoại để suy ra mức phạt độc lập với corpus.
- Luôn phân biệt “quy định chung” và “kết luận cho trường hợp cụ thể”.

## 9. Kế hoạch triển khai theo phase

### Phase 0 – Baseline và freeze

- Lưu benchmark 150 câu hiện tại.
- Lưu các chỉ số candidate, reranker, selector, citation, refusal.
- Freeze corpus và retriever bản hiện tại.

### Phase 1 – Soft parser

- Loại hard refusal ở parser.
- Bổ sung `assumptions`, `missing_slots`, hai confidence score.
- Giữ output cũ tương thích với API.

### Phase 2 – Conversation decision policy

- Thêm bộ quyết định A/B/C/D.
- Sinh partial answer + clarification.
- Giới hạn tối đa một câu hỏi làm rõ chính mỗi lượt.

### Phase 3 – Multi-branch retrieval

- Nhánh theo phương tiện/hành vi/điều kiện.
- Merge candidate có provenance.
- Kiểm tra không làm giảm Top-10 của câu hỏi đơn.

### Phase 4 – Answer và citation contract

- Ép format giả định/thông tin thiếu/citation.
- Citation verifier kiểm tra từng claim.
- Kiểm soát không lộ tên model, prompt hoặc metadata nội bộ.

### Phase 5 – Conversation memory

- Lưu slot đã giải quyết và slot còn thiếu theo tab chat.
- Test follow-up tự nhiên: “xe máy”, “còn ô tô thì sao?”, “lúc đó ban đêm”.

### Phase 6 – Benchmark và nghiệm thu

- Bộ câu tự nhiên, tiếng lóng, thiếu dữ kiện, đa ý, follow-up.
- Đo false refusal, clarification success, turns-to-answer, citation coverage và unsupported claim.
- Chỉ promote nếu candidate recall không giảm, citation không giảm và false refusal giảm rõ rệt.

## 10. Bộ test bắt buộc

- `bốc đầu phạt mấy`;
- `say rượu bị sao`;
- `chở 5 người`;
- `đăng kiểm xe`;
- `vượt đèn đỏ`;
- câu không nêu loại xe;
- câu có nhiều loại xe;
- câu hỏi nối tiếp dùng đại từ hoặc thông tin ngầm;
- câu ngoài phạm vi;
- câu không có evidence trong corpus.

## 11. Tiêu chí nghiệm thu đề xuất

- Candidate recall: không thấp hơn baseline 100%.
- Candidate all-hit: giữ >= 99%.
- Reranked Top-10: không thấp hơn baseline 82,67%.
- Selector all-hit: không thấp hơn baseline 85,33%.
- False refusal trong nhóm câu thuộc phạm vi: < 5%.
- Clarification success sau một lượt bổ sung: >= 80%.
- Unsupported legal claim: 0 trong bộ gate an toàn.
- Citation coverage: không thấp hơn baseline hiện tại.
- Unit/integration tests: toàn bộ pass.

## 12. Những việc để phase sau

- Chuẩn hóa `effective_date`, `expiry_date`, `transition_until`.
- Xác minh toàn bộ quan hệ bãi bỏ/sửa đổi theo thời gian.
- Benchmark truy vấn theo ngày hiệu lực.
- Fine-tune hoặc distill model chỉ xem xét sau khi policy và benchmark ổn định.

## 13. Kết luận nghiên cứu và thứ tự ưu tiên đã xác nhận

Rà soát thêm các công trình về legal RAG, multi-hop retrieval, reranking và
abstention xác nhận rằng hướng hiện tại là phù hợp, nhưng cần đánh giá tách
retriever, reranker, selector và generator. Các benchmark legal RAG gần đây
đều nhấn mạnh rằng văn bản pháp luật có cấu trúc điều/khoản và citation ở cấp
điều khoản; chunking theo cấu trúc và giữ nguyên câu hoàn chỉnh quan trọng hơn
việc chỉ tăng kích thước embedding. MultiHop-RAG cũng cho thấy truy hồi đơn
không đủ cho câu hỏi cần nhiều mảnh evidence.

Vì vậy, thứ tự triển khai được chốt như sau:

1. **Conversation policy / false refusal**: mở đầu vào tự nhiên, trả lời một
   phần và hỏi làm rõ có mục tiêu; không hạ evidence gate.
2. **Reranker Top-10**: bảo toàn các nhánh đa ý, đa phương tiện và các điều
   khoản liên quan; không tối ưu candidate recall bằng cách làm giảm ranking.
3. **Citation coverage và claim verification**: mọi ý pháp lý phải truy được
   về chunk; citation không tồn tại trong context bị loại hoặc chuyển thành
   thiếu căn cứ.
4. **Multi-hop / amendment relation**: truy hồi điều khoản chính, điều khoản
   sửa đổi/bãi bỏ và quan hệ tham chiếu theo provenance.
5. **Cache và latency**: chỉ gọi Gemini ở tầng hiểu hội thoại/generation khi
   cần; cache retrieval và câu trả lời đã xác minh.
6. **Validity timeline**: sau khi policy và benchmark ổn định mới điền ngày
   hiệu lực, hết hạn, chuyển tiếp, bãi bỏ và kiểm thử theo mốc thời gian.

Không nên fine-tune trước khi hoàn thành các bước trên. Nghiên cứu legal RAG
cho thấy lỗi thường đến từ evidence retrieval và cấu trúc văn bản, không chỉ
do năng lực suy luận của model.

Tham khảo bổ sung:

- *Legal-DC / LegRAG* (2026), benchmark legal RAG có citation cấp điều khoản:
  https://arxiv.org/abs/2603.11772
- *LawRAG* (2026), chunking theo tiêu đề/điều/khoản và reranking cho văn bản
  pháp luật: https://doi.org/10.1108/DTA-03-2025-0195
- *MultiHop-RAG* (2024), benchmark truy hồi nhiều mảnh evidence:
  https://arxiv.org/abs/2401.15391
- *A Reasoning-Focused Legal Retrieval Benchmark* (2025):
  https://law.stanford.edu/wp-content/uploads/2025/03/3709025.3712219.pdf
- *Answering the Unanswerable Is to Err Knowingly* (AAAI, 2025), về lỗi
  trả lời khi evidence không đủ và calibration của abstention:
  https://ojs.aaai.org/index.php/AAAI/article/view/40496

## Tài liệu tham khảo

- Mass, Cohen, Yehudai, Konopnicki. *Conversational Search with Mixed-Initiative – Asking Good Clarification Questions backed-up by Passage Retrieval* (ACL 2022): https://aclanthology.org/2022.dialdoc-1.7/
- Wu et al. *INSCIT: Information-Seeking Conversations with Mixed-Initiative Interactions* (2022): https://arxiv.org/abs/2207.00746
- Aliannejadi et al. *Generating Clarifying Questions for Information Retrieval* (WWW 2020): https://doi.org/10.1145/3366423.3380126
- Aliannejadi et al. *Zero-shot Clarifying Question Generation for Conversational Search* (2023): https://arxiv.org/abs/2301.12660
