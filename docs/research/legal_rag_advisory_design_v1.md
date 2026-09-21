# Thiết kế tư vấn pháp luật tự nhiên cho Legal RAG

> Tài liệu tham khảo cho báo cáo đồ án. Phạm vi áp dụng hiện tại: tư vấn pháp luật giao thông đường bộ Việt Nam trong GP-corpus-clean-v2.

## 1. Mục tiêu thiết kế

Cho phép người dùng hỏi bằng ngôn ngữ đời thường như “say rượu phạt sao?”, “uống bia lái xe bị gì?” hoặc “chở đông người có bị phạt không?”. Hệ thống không ép người dùng phải biết trước loại xe, nồng độ và đơn vị đo. Thay vào đó, hệ thống:

1. nhận diện hành vi và ý định;
2. chuẩn hóa cách nói đời thường sang thuật ngữ pháp lý;
3. tự dựng các bối cảnh hợp lý có giới hạn;
4. trả lời tổng quan trước;
5. chỉ yêu cầu bổ sung dữ kiện khi cần chốt một mức phạt cụ thể.

Không được tự chọn một mức phạt duy nhất khi dữ kiện đầu vào chưa đủ.

## 2. Luồng áp dụng trong dự án

```text
User message
  -> parser nhận diện hành vi/phương tiện/thông số
  -> query expansion (đời thường -> thuật ngữ pháp lý)
  -> hybrid retrieval BM25 + embedding + evidence profile
  -> tạo các nhánh ô tô/xe máy nếu thiếu phương tiện
  -> Gemini tổng hợp từng nhánh từ evidence
  -> citation verifier kiểm tra điều/khoản/chunk
  -> trả lời tự nhiên + nêu dữ kiện còn thiếu
```

Ví dụ “say rượu phạt như nào?” được mở rộng thành các thuật ngữ truy vấn gồm “nồng độ cồn”, “mức phạt” và “Nghị định 168/2024”. Đây là query expansion có kiểm soát, không phải bịa thêm tình tiết pháp lý.

## 3. Quy tắc giả định an toàn

- “Say rượu/uống bia” được hiểu là câu hỏi về hành vi điều khiển phương tiện có nồng độ cồn, nhưng phải ghi rõ đây là cách diễn giải mặc định.
- Nếu thiếu phương tiện: trình bày ít nhất nhánh ô tô và xe máy khi corpus đã có evidence đã rà soát.
- Nếu thiếu nồng độ hoặc đơn vị: trình bày các dải/nhóm trường hợp có trong nguồn, không chốt một mức tiền duy nhất.
- Nếu phương tiện chưa có evidence đã duyệt (ví dụ một số xe chuyên dụng): hỏi lại hoặc báo chưa đủ phạm vi, không suy diễn từ ô tô/xe máy.
- Nếu câu hỏi có thời điểm, hiệu lực, bãi bỏ hoặc thay thế: chuyển sang nhánh validity/temporal và chỉ trả lời khi metadata hiệu lực được kiểm chứng.
- Mọi mức phạt và kết luận pháp lý phải có citation tới chunk/điều/khoản tương ứng.

## 4. Những gì nghiên cứu pháp luật RAG khuyến nghị

Các benchmark pháp luật cho thấy lỗi retrieval thường là nguyên nhân chính khiến câu trả lời sai; vì vậy phải đánh giá riêng retrieval recall và answer faithfulness, không chỉ chấm câu trả lời cuối. [A Reasoning-Focused Legal Retrieval Benchmark](https://arxiv.org/abs/2505.03970)

Legal RAG đa lượt cần giữ ngữ cảnh hội thoại nhưng vẫn truy xuất lại điều khoản ở từng lượt, thay vì đưa toàn bộ lịch sử vào model. [LexRAG: Multi-Turn Legal Consultation](https://doi.org/10.1145/3726302.3730340)

Các hệ thống statutory QA gần đây dùng provision-level retrieval/reranking vì bỏ sót một điều khoản có thể làm kết luận pháp lý vô hiệu. [Neural reranking for UK statutory retrieval](https://link.springer.com/article/10.1007/s10506-025-09501-6)

Với pháp luật Việt Nam, cần đặc biệt giữ thứ bậc văn bản, quan hệ sửa đổi/bãi bỏ/hướng dẫn và thuật ngữ địa phương. Hướng agentic RAG cho legal QA Việt Nam cũng nhấn mạnh router, authority level và cross-reference giữa nhiều văn bản. [Agentic RAG-Based Legal Advisory Chatbot for Vietnamese Legal System](https://www.scitepress.org/Papers/2025/137354/137354.pdf)

Một hướng an toàn bổ sung là vòng lặp generate–evaluate–refine để kiểm tra câu trả lời và citation trước khi hiển thị. [Self-Reflection Mechanism for Vietnamese Legal QA](https://journal.futuristech.co.id/index.php/sjcs/article/view/380)

## 5. Chỉ số cần báo cáo trong đồ án

### Retrieval

- Recall@k của gold chunk/điều khoản.
- MRR hoặc nDCG của evidence đúng.
- Citation precision: citation có thuộc evidence được truy xuất không.
- Citation completeness: các claim quan trọng đã có citation chưa.

### Generation

- Legal accuracy theo gold answer.
- Faithfulness/entailment giữa câu trả lời và evidence.
- Tỷ lệ trả lời sai mức phạt.
- Tỷ lệ hallucination.
- Tỷ lệ xử lý đúng câu thiếu dữ kiện.

### UX và vận hành

- Latency trung bình, p95.
- Tỷ lệ lỗi provider/retry.
- Tỷ lệ câu hỏi bị từ chối sai.
- Tỷ lệ câu hỏi tự nhiên được chuyển thành truy vấn pháp lý có evidence.

## 6. Đã triển khai trong corpus-v2

- Parser nhận diện thêm `rượu`, `bia`, `say rượu` và các câu tự nhiên tương đương.
- Alcohol query được thêm thuật ngữ chuẩn `nồng độ cồn`, `mức phạt`, `Nghị định 168/2024` trước BM25.
- 38 test parser/planner liên quan đã pass.
- Commit triển khai query expansion: `e708ae4`.
- Benchmark 9Router trước đó: 80/80 request thành công; cần chạy lại sau query expansion để đo đúng cải thiện retrieval.

## 7. Hạn chế cần ghi rõ trong báo cáo

Giả định bối cảnh chỉ nhằm giúp người dùng nhận được câu trả lời tổng quan. Nó không thay thế việc xác minh loại phương tiện, kết quả đo, đơn vị đo, thời điểm áp dụng và văn bản đang có hiệu lực. Hệ thống phải chuyển sang hỏi bổ sung hoặc từ chối an toàn khi evidence không đủ.

