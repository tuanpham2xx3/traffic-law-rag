# Thiết kế bộ dữ liệu reranker pháp luật giao thông cân bằng theo nội dung

**Ngày:** 2026-10-28  
**Trạng thái:** Đã nghiên cứu và chốt hướng; chưa triển khai, train hoặc deploy.

## Vấn đề đã xác minh

- `candidate-v5` có 5.616 chunk, gồm 5.015 chunk thuộc 507 điều chuẩn hóa.
- `relations-v2` chỉ cho 280 chunk thuộc 112 family vào rejudge. Đây là hàng đợi bảo thủ kế thừa split cũ, không phải toàn bộ tri thức của corpus.
- Frozen299 trải trên 102 source group, 106 family và 220 positive chunk. Nó là pool Silver đã rà, không phải tập train đại diện.
- 281/299 nhãn topic khớp heuristic gán theo `doc_id`; phân bố 7 topic hiện tại chưa phải phân loại ngữ nghĩa từng fact.
- Round-robin chỉ sắp thứ tự atom còn lại sau lọc, không kiểm soát phân bố toàn dataset, nên độ lệch cũ được giữ lại.

## Mục tiêu

Tạo edition mới có thể giải thích và tái tạo: kiểm kê toàn corpus trước; dùng proposition/answer unit pháp lý làm đơn vị phủ; khóa split trước khi sinh; chỉ giữ mốc 550 nếu inventory chứng minh đủ nội dung; đánh giá độc lập theo từng nghiệp vụ và toàn hệ thống.

## Hướng đã cân nhắc

1. **Chia đều 550 cho 507 điều:** dễ hiểu nhưng ép paraphrase ở điều nghèo nội dung và bỏ thiếu điều nhiều hành vi/ngoại lệ. Loại.
2. **Chia quota đều 7 topic:** giảm lệch bề mặt nhưng topic hiện tại chưa đáng tin và không phủ intent/độ khó. Chỉ dùng làm ràng buộc tầng trên.
3. **Inventory proposition rồi phân bổ có ràng buộc — chọn:** mỗi proposition lưu chủ thể, hành vi/thủ tục, điều kiện, ngoại lệ và kết quả. Phủ điều trước, cấp thêm theo số proposition thật và nhu cầu đã đo.

## Hợp đồng proposition

Mỗi proposition phải có `proposition_id`, điều/khoản/điểm, source group/split; topic chính/phụ suy ra từ nội dung; chủ thể, phương tiện, hành vi/thủ tục, điều kiện, ngưỡng, ngoại lệ, kết quả/mức phạt/thời hạn; quote, chunk, trang PDF, source hash; passage thật pair 384; provenance và reviewer. `validity_status` bắt buộc là `current`, `historical`, `source_relative` hoặc `unresolved`; `unresolved` không được vào train. Query historical phải có mốc thời gian, query source-relative phải nêu văn bản.

Đổi cách diễn đạt không tạo coverage mới. Hai câu chỉ là hai coverage unit khi kiểm tra proposition hoặc aspect pháp lý khác nhau.

## Split và chống leakage

- Dựng relation edition mới từ canonical family, exact/near duplicate body, quan hệ gốc–sửa đổi–bãi bỏ–hướng dẫn, dẫn chiếu pháp lý và Gold registry. `relations-v2` chỉ là input tham khảo, không phải ground truth cuối.
- Khóa component Gold, validation và test trước.
- Văn bản gốc/sửa đổi, cùng canonical family và near-duplicate nằm cùng split.
- 140 family unassigned, 10 corrected-origin và 5 conflict phải được giải quyết hoặc quarantine.
- Sinh câu sau split. Không dùng heldout làm positive, negative, paraphrase hay prompt example cho train.
- Evaluation giữ toàn candidate corpus; không loại đoạn chưa gắn nhãn để làm bài toán dễ giả tạo.

## Phân bổ mục tiêu 550

Phân biệt hai số: `coverage_units` là proposition/aspect khác nhau; `training_queries` là cách hỏi. Mục tiêu train là **ít nhất 350 coverage units** và **tối đa 550 training queries**, tách khỏi validation/test, chỉ mở khi capacity đạt gate.

1. Taxonomy được review và freeze trước allocation. Với taxonomy 7 topic dự kiến, mỗi topic có floor 35 coverage units và 50 training queries; nếu taxonomy-v1 khác 7 topic thì allocator revision phải tính lại floor công khai.
2. Slot còn lại phân theo số proposition hợp lệ, độ phức tạp và nhu cầu người dùng đã đo. Demand weight chỉ nhận thống kê aggregate đã ẩn danh; không dùng IP, session hoặc raw chat. Chưa có log đáng tin thì dùng trọng số bằng nhau.
3. Trong từng topic, mỗi điều có ích nhận một câu trước khi điều đó nhận câu thứ hai.
4. Một proposition tối đa một câu chính; chỉ có câu thứ hai khi aspect hoặc dạng input khác thật sự, tối đa 2 câu/proposition.
5. Mặc định tối đa 6 câu/điều; muốn vượt cap phải chứng minh các proposition độc lập.
6. Mỗi topic nằm trong 9–22% training queries, trừ khi feasibility report chứng minh corpus không cho phép.
7. Query style là trục phủ chéo: tự nhiên, tình huống, tiếng lóng/thiếu chủ ngữ, đa ý và follow-up đã được resolver chuyển thành runtime query.

Các subset 150/300/450 là tập con lồng nhau, phân tầng theo tỷ lệ allocation cuối và có đủ mọi topic; floor của edition cuối không áp dụng nguyên xi cho subset nhỏ. Frozen299 chỉ được tái sử dụng sau khi map từng câu sang proposition revision mới và rejudge topic/scope/validity; không kế thừa verdict chỉ vì hash cũ khớp.

Nếu không đạt 350 coverage units hợp lệ thì dừng ở capacity thật. Nếu có 430 units thì có thể sinh tối đa 550 query bằng biến thể aspect/style có kiểm soát; query thứ hai không được tính là coverage mới.

## Sinh, duyệt và negative

- LLM author chỉ sinh từ proposition đã chọn. Judge độc lập kiểm query/facts/scope/quote/pair384.
- Review toàn bộ mẫu rủi ro, dispute và mẫu ngẫu nhiên phân tầng; LLM PASS vẫn là Silver.
- Cho phép nhiều positive. Partial giữ riêng; uncertain để unlabeled.
- Negative mine từ BM25, dense và reranker, ưu tiên sai chủ thể/phương tiện/ngưỡng/ngoại lệ. Chỉ nhận khi hỗ trợ 0 required facts.

## Evaluation và learning curve

- Validation/test độc lập được tạo trước train bằng pipeline/reviewer tách biệt; validation tối thiểu 70 câu (10/topic dự kiến), test tối thiểu 100 câu (12/topic và phần còn lại cho multi-intent/robustness). Chỉ validation được dùng sửa prompt, allocator hoặc hyperparameter; test khóa và chạy một lần sau khi chọn model.
- Stage A đo candidate Recall@10/@20 của BM25/hybrid trên corpus cố định. Stage B đo conditional MRR@10/nDCG@10 của reranker trên fixed candidate pool; positive không vào pool là retrieval miss, không phải reranker miss. Stage C đo end-to-end, multi-intent all-hit, document mismatch, citation coverage, latency/RAM.
- Robustness: lỗi chính tả, tiếng lóng, thiếu chủ ngữ, follow-up và đa ý.
- Train nested subsets thật sự `S150 ⊂ S300 ⊂ S450 ⊂ S550`. Chỉ tăng khi macro cải thiện và không làm nhóm trọng yếu tụt quá 2 điểm tuyệt đối; báo paired bootstrap 95% CI.
- So sánh BM25, hybrid không reranker, reranker cũ và reranker mới trên cùng candidate pool.

## Gate

- `PASS_INVENTORY`: 100% 5.616 rows có disposition; 5.015 canonical chunks được xét legal-unit candidate; 507 điều có trạng thái.
- `PASS_SPLIT`: không component/family liên quan giao nhau giữa các split.
- `PASS_ALLOCATION_550`: ít nhất 350 coverage units và đủ 550 training queries thỏa floor/cap.
- `PASS_ALLOCATION_BOUNDED_N`: ít nhất 350 units nhưng dưới 550 query; vẫn được làm learning curve tới N và không gọi đó là edition550.
- `STOP_NOT_MET_FEASIBILITY`: dưới 350 units; dừng authoring và báo chính xác nguồn/topic thiếu.
- `PASS_DATASET`: mọi mẫu qua source/scope/token/dedup/negative/provenance.
- `PASS_TRAIN`: model mới đạt non-inferiority margin 1 điểm macro nDCG@10 bằng paired bootstrap 95% CI so với model tốt nhất, không regression nhóm trọng yếu, ONNX/INT8 parity và tài nguyên đạt.

Không gate nào được thay bằng số request, số test phần mềm hoặc câu “LLM đã duyệt”.

## Căn cứ

- LegalBench-RAG dùng snippet tối thiểu và locator chính xác: https://arxiv.org/abs/2408.10343
- BEIR nhấn mạnh evaluation đa dạng và BM25 baseline: https://arxiv.org/abs/2104.08663
- GPL dùng query generation, hard-negative mining và cross-encoder pseudo-labeling: https://aclanthology.org/2022.naacl-main.168/
- Retrieval trên corpus mất cân bằng cần chọn passage đa miền và test thủ công riêng: https://aclanthology.org/2022.emnlp-industry.32/
- Query perturbation làm retriever suy giảm, cần robustness benchmark: https://aclanthology.org/2025.gem-1.38/
- Synthetic retrieval nên dùng nhiều granularity và hard negatives: https://arxiv.org/abs/2502.17957

## Ràng buộc

- Frozen299 được giữ làm artifact lịch sử/pool đã rà, không gọi là representative train set.
- Không sửa manifest đã downstream pin.
- Không train/deploy trước inventory, split, heldout và same-protocol baseline.
- Không tuyên bố tư vấn pháp luật hiện hành đầy đủ nếu validity timeline chưa hoàn tất.
