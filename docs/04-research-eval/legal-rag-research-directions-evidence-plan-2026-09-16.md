# Hướng nghiên cứu Legal RAG có thể kiểm chứng

Ngày lập: 2026-09-16.

## 1. Nguyên tắc chống kết luận ảo

Mọi thay đổi phải được xem là một giả thuyết, không phải kết luận đúng chỉ vì xuất hiện trong paper. Kết quả của paper trên tiếng Anh, luật nước ngoài hoặc corpus khác không được suy rộng trực tiếp sang pháp luật giao thông Việt Nam.

- Chỉ tối ưu trên train/dev; sealed holdout chỉ chạy sau khi đóng băng candidate.
- Báo cáo cả Recall@k, Precision@k, MRR/nDCG, fact recall, citation recall/precision, refusal accuracy, latency p50/p95 và RAM đỉnh.
- So sánh trên cùng corpus, Gold, seed, phần cứng và ngân sách context.
- Mỗi thí nghiệm chỉ thay một thành phần hoặc dùng factorial design để tách tác động.
- Lưu SHA-256 của Gold, corpus, source code, model revision và cấu hình.
- Báo cáo confidence interval/bootstrap; không kết luận từ chênh lệch nhỏ trên vài chục câu.
- Không dùng LLM tự chấm làm nguồn duy nhất. Retrieval labels/citations phải được đối chiếu deterministic hoặc review người thật.
- Nếu nghiên cứu dùng Gemini qua 9Router để phân loại lỗi, đầu ra chỉ là gợi ý; không cho model xem sealed holdout và không tự sửa Gold.

## 2. Cơ sở nghiên cứu đã kiểm tra

### Retrieval chính xác ở cấp đoạn nhỏ

LegalBench-RAG xây dựng 6.858 query-answer pairs do chuyên gia luật gắn nhãn và nhấn mạnh retrieval các đoạn tối thiểu, chính xác thay vì document ID hoặc chunk dài. Lập luận của tác giả là context thừa làm tăng chi phí, độ trễ và nguy cơ hallucination. Đây là căn cứ cho việc giữ chunk theo Điều/Khoản/Điểm và đánh giá precision bên cạnh recall.

Nguồn: [LegalBench-RAG, arXiv 2024](https://arxiv.org/abs/2408.10343).

### Cấu trúc pháp luật là tín hiệu retrieval thực sự

Louis và cộng sự chỉ ra điều luật phụ thuộc vào tổ chức topo và thông tin bổ trợ trong văn bản; graph-augmented dense statute retriever của họ vượt các baseline mạnh trên tập statutory article retrieval có chuyên gia gắn nhãn. Điều này ủng hộ thử nghiệm graph expansion, nhưng không tự chứng minh graph sẽ tốt trên corpus Việt Nam.

Nguồn: [Finding the Law, EACL 2023](https://aclanthology.org/2023.eacl-main.203/).

### Hybrid và routing theo độ phức tạp là hướng hợp lý để thử

HyPA-RAG kết hợp dense, sparse và knowledge graph, đồng thời phân loại độ phức tạp truy vấn để điều chỉnh tham số. Paper báo cáo cải thiện trên một luật địa phương cụ thể; do phạm vi hẹp, dự án chỉ dùng đây làm giả thuyết A/B, không coi là bằng chứng tổng quát.

Nguồn: [HyPA-RAG, CustomNLP4U 2024](https://aclanthology.org/2024.customnlp4u-1.18/).

### Embedding đa ngôn ngữ có ứng viên khả thi

Multilingual-E5 cung cấp các cỡ small/base/large và được huấn luyện tương phản trên dữ liệu đa ngôn ngữ. BGE-M3 hỗ trợ hơn 100 ngôn ngữ và ba kiểu dense, sparse, multi-vector. Đây là lý do hợp lệ để benchmark, không phải lý do để mặc định thay BM25.

Nguồn: [Multilingual E5, arXiv 2024](https://arxiv.org/abs/2402.05672), [BGE-M3, arXiv 2024](https://arxiv.org/abs/2402.03216).

### Rank fusion có baseline đơn giản, tái lập được

Reciprocal Rank Fusion là phương pháp không giám sát để hợp nhất nhiều danh sách xếp hạng; paper gốc báo cáo kết quả ổn định hơn từng hệ retrieval riêng trên các thí nghiệm TREC/LETOR. Dự án có thể dùng RRF làm baseline trước khi huấn luyện learning-to-rank.

Nguồn: [RRF, SIGIR 2009](https://doi.org/10.1145/1571941.1572114).

### Không nên giải quyết bằng cách nhồi context

Lost in the Middle cho thấy hiệu năng có thể giảm mạnh khi thông tin liên quan nằm giữa context dài. Kết quả này phù hợp với ablation nội bộ: context 24 chỉ tăng rất ít so với 16. Vì vậy ưu tiên tăng chất lượng ranking và evidence packing hơn tăng số chunk.

Nguồn: [Lost in the Middle, TACL 2024](https://aclanthology.org/2024.tacl-1.9/).

### Phải đánh giá retrieval và groundedness riêng

BERGEN nhấn mạnh benchmark RAG phải chuẩn hóa dataset, retriever, reranker, generator và metric để biết thành phần nào tạo ra cải thiện. Nghiên cứu groundedness pháp lý của Trautmann và cộng sự cho thấy ngay phương pháp tốt nhất trong thí nghiệm của họ chỉ đạt macro-F1 0,8; vì vậy LLM-as-judge không được coi là chân lý tuyệt đối.

Nguồn: [BERGEN, Findings EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.449/), [Measuring Groundedness of Legal QA, NLLP 2024](https://aclanthology.org/2024.nllp-1.14/).

## 3. Đối chiếu với dự án hiện tại

Dự án đã có BM25, query decomposition, scenario routing, legal candidate selection, evidence profiles, answer/citation gates và ablation cho embedding. Vì vậy không cần viết lại toàn bộ RAG. Khoảng trống đáng nghiên cứu là:

1. Gold profile-free còn nhỏ và phân bố refusal cao ở sealed holdout.
2. Fact recall holdout chỉ 46,15%, trong khi citation recall đạt 92,31%: hệ thống thường tìm được nguồn liên quan nhưng chưa phủ đủ các ý bắt buộc.
3. Quan hệ Điều–Khoản–Điểm và sửa đổi/bãi bỏ/hiệu lực chưa trở thành tầng retrieval có benchmark độc lập.
4. Dense/hybrid chưa được chứng minh hơn BM25 trên tiếng Việt và trong giới hạn VPS 2 vCPU, 2 GB RAM.
5. Gate hiện tại có loại chỉ kiểm tra không regression; cần tách rõ gate tương đối và ngưỡng chất lượng tuyệt đối.

## 4. Thứ tự thí nghiệm đề xuất

### E1 — Gold và error taxonomy mới

Mục tiêu: biết fact recall thấp do retrieval, packing hay generation.

- Tạo tối thiểu 150 câu dev và 60 câu holdout mới, phân tầng theo loại truy vấn.
- Mỗi câu gắn `required_facts`, citation tối thiểu, văn bản có hiệu lực tại thời điểm hỏi, loại quan hệ cần dùng.
- Nhóm câu: một điều; nhiều điều; ngoại lệ; sửa đổi/bãi bỏ; hiệu lực thời gian; ngôn ngữ đời thường; câu thiếu dữ kiện; refusal.
- Chấm riêng oracle retrieval: nếu đưa đúng evidence mà generator vẫn thiếu fact thì lỗi không thuộc retriever.

Điều kiện đạt: agreement giữa hai lượt review ≥0,8; không giao nhau giữa target của dev và holdout; không evidence profile thủ công trong tập tổng quát hóa.

### E2 — Structure-aware expansion nhẹ

Mục tiêu: kiểm tra graph pháp lý có tăng recall mà không phá precision.

- Baseline A: BM25 hiện tại.
- Candidate B: BM25 rồi mở rộng deterministic sang parent/child/sibling Điều–Khoản–Điểm.
- Candidate C: B cộng cạnh `amends`, `repeals`, `guides`, `effective_from`, `supersedes`.
- Chỉ mở rộng 1 hop và rerank lại; không đưa toàn bộ hàng xóm vào context.

Điều kiện promote: fact recall tăng có ý nghĩa qua bootstrap, citation precision giảm không quá 1 điểm phần trăm, p95 <500 ms, RAM phù hợp VPS.

### E3 — Hybrid BM25 + multilingual embedding

Mục tiêu: bù lỗi khác cách diễn đạt giữa câu hỏi đời thường và thuật ngữ pháp luật.

- So sánh BM25; multilingual-e5-small/base; BGE-M3 dense; BM25+E5 RRF; BM25+BGE-M3 RRF.
- Embedding corpus offline; VPS chỉ load index đã tạo.
- Trước tiên thử dense single-vector. Chưa triển khai ColBERT/multi-vector nếu RAM và đĩa chưa đo được.
- Đánh giá theo nhóm câu, không chỉ aggregate.

Điều kiện promote: cải thiện profile-free Recall@10 và fact recall trên ít nhất hai split; không chỉ thắng ở paraphrase nhưng thua citation chính xác; RAM đỉnh dưới ngân sách vận hành.

### E4 — Reranker trên top-N nhỏ

Mục tiêu: tăng precision sau khi hybrid tăng recall.

- Retrieve 30–50 candidate, rerank còn 8–12 evidence.
- So sánh không rerank, cross-encoder đa ngôn ngữ và Gemini rerank qua 9Router ở chế độ offline.
- Gemini không phù hợp làm dependency bắt buộc trên VPS; chỉ dùng teacher/benchmark hoặc tạo weak labels đã review.

Điều kiện promote: citation precision và nDCG@10 tăng, p95 online vẫn đạt; không tăng hallucination/forbidden claim.

### E5 — Evidence packing theo fact và quan hệ

Mục tiêu: giải quyết trường hợp đúng nguồn nhưng thiếu fact.

- Gom evidence theo issue/required fact, loại chunk gần trùng.
- Đặt evidence quan trọng ở đầu, sau đó ngoại lệ và văn bản sửa đổi.
- Giới hạn context theo token thay vì chỉ số chunk.
- So sánh context 8/12/16 với cùng retriever và generator.

Điều kiện promote: answer fact recall tăng khi retrieval recall giữ nguyên; citation precision không giảm.

### E6 — Groundedness và temporal validity gate

Mục tiêu: không trả lời đúng nội dung nhưng sai thời điểm hoặc dựa trên văn bản hết hiệu lực.

- Mỗi claim phải ánh xạ về evidence span.
- Deterministic check số hiệu, Điều/Khoản/Điểm, ngày hiệu lực và cạnh sửa đổi.
- NLI/LLM groundedness chỉ làm lớp bổ sung, không thay deterministic check.
- Trường hợp xung đột hoặc thiếu thời điểm phải trả lời có điều kiện hoặc yêu cầu làm rõ.

## 5. Quyết định ưu tiên cho VPS 2-2-40

Ưu tiên gần nhất là `E1 → E2 → E3 → E5`. E2 có khả năng mang lại lợi ích pháp lý rõ nhất với chi phí runtime thấp. E3 phải benchmark `multilingual-e5-small/base` trước; BGE-M3 và multi-vector chỉ promote nếu số đo RAM/latency cho phép. E4 dùng model nặng chỉ nên chạy dịch vụ ngoài hoặc offline, không mặc định đặt trên VPS.

Chưa nên làm ngay: fine-tune embedding, full GraphRAG dùng LLM, agentic multi-hop tự do hoặc tăng context vô hạn. Các hướng này tốn dữ liệu/tài nguyên và làm khó xác định nguyên nhân cải thiện.

## 6. Tiêu chuẩn báo cáo đồ án

Mỗi experiment lưu: giả thuyết, nguồn paper, dữ liệu, SHA, cấu hình, phần cứng, metric theo nhóm, aggregate, confidence interval, latency/RAM, lỗi điển hình, kết luận accept/reject. Kết luận âm tính vẫn là kết quả nghiên cứu hợp lệ. Không dùng cụm “tốt hơn” nếu chưa có cùng benchmark và kiểm định chênh lệch.

## 7. Kết quả triển khai E1/E2 pilot và đính chính metric

Kiểm tra mã `traffic_eval/answer/generation.py` xác nhận offline generator đọc trực tiếp `required_facts` và `expected_citations` từ Gold, rồi chép fact ra khi tìm thấy chunk hỗ trợ. Vì vậy các tỷ lệ “fact recall” trước đây trong gate này **không phải độ chính xác câu trả lời tự sinh của Gemini**. Chúng là chỉ báo evidence-oracle có điều kiện trên Gold. Gate đã được gắn cảnh báo `measurement_scope` và `decision_scope`; không dùng `pass` của gate này để tuyên bố product-ready.

`scripts/diagnose_corpus_v2_evidence.py` đã tách ba giai đoạn trên 82 case dev/validation: 139/151 fact có nguồn ngay top-10 (92,05%), context expansion cứu 3 fact, còn 9 fact thiếu nguồn sau packing. Hai fact của refusal case không có support Gold và được báo riêng. Đây vẫn là **coverage của ID nguồn Gold**, không chứng minh chunk thực sự entail fact và không đo câu trả lời người dùng.

E2 pilot `scripts/ablate_corpus_v2_structural_neighbors.py` chỉ dùng văn bản–điều và câu hỏi có nhắc rõ số Điều. Budget tối đa 2 chunk kề; trên 82 case, biến thể chỉ mở rộng 3 case, thêm 5 chunk, không cứu thêm fact nào: baseline và candidate cùng 139/151. **Reject biến thể này**, không tích hợp runtime. Kết quả âm tính được lưu ở `data/laws/workspace_v2/eval/dev_validation_generalization_v1/e2_same_article_pilot.json`.

Kiểm tra corpus v2 cũng cho thấy hiện không có `related_chunk_ids` hoặc validity edge được xác minh; do đó E2 cross-document amendment/hiệu lực chưa thể đánh giá trung thực. Không suy diễn cạnh sửa đổi từ text OCR để gọi là verified graph.

E1 chưa hoàn tất ở mức benchmark mới: bộ Gold hiện có chỉ 82 case profile-free, refusal mất cân đối (2 case). Cần tạo 150 dev + 60 holdout mới với review nguồn/fact độc lập. Tái dùng `traffic_eval/gates/h1_holdout.py` và contamination registry để kiểm tra trùng ID, intent, câu hỏi; semantic similarity phải tính ngoài và có review độc lập. Holdout cũ đã được chạy, nên nghỉ dùng cho quyết định promotion tiếp theo.
