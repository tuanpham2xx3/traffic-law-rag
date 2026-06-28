# Traffic-RAG - Kế hoạch tiếp theo sau Gold v2 approved

Ngày cập nhật: 2026-06-26.

## 1. Trạng thái hiện tại

Gold Question v2 đã hoàn tất:

- Dataset version: `2.0`.
- Status: `gold_v2_approved`.
- Human approval: `120/120`.
- Retrieval benchmark approved: đã chạy lại.
- Decision retrieval: `keep_bm25_baseline`.
- Phase 4/E5: không promote vì không vượt `bm25_baseline`.

## 2. Note production

Không đổi production/default retrieval trong task Gold v2.

Production backlog để làm sau:

- Kiểm tra runtime/app hiện đang dùng retriever nào.
- Nếu vẫn dùng `bm25_safe_router`, tạo task riêng để đổi sang `bm25_baseline`.
- Task production đó phải có regression test, rollback note và đo lại latency/quality.

Lý do chưa làm ngay: Gold v2 release là task đánh giá và chốt benchmark. Đổi production là thay đổi runtime riêng, rủi ro khác và cần kiểm tra đường chạy thật của ứng dụng.

## 3. Bước tiếp theo trong plan tổng thể

Ưu tiên tiếp theo là Phase 6: answer generation, citation và refusal evaluation.

Mục tiêu:

- Có runtime sinh câu trả lời thật từ retrieved chunks.
- Đánh giá câu trả lời theo Gold v2:
  - đủ required facts;
  - không có forbidden claims;
  - citation đúng chunk/source;
  - refusal đúng khi câu hỏi ngoài phạm vi hoặc thiếu dữ liệu;
  - không lộ thuật ngữ nội bộ như `chunk`, `indexed`, `corpus_v1`.

## 4. Vì sao không làm production ngay

Benchmark đã cho biết hướng retrieval tốt nhất là `bm25_baseline`, nhưng hệ thống vẫn còn thiếu một lớp đánh giá câu trả lời cuối.

Nếu đổi production retrieval trước khi có answer/citation evaluator, ta chỉ biết retrieval tốt hơn, chưa biết:

- câu trả lời cuối có đủ điều kiện pháp lý không;
- citation có gắn đúng căn cứ không;
- câu refusal có từ chối đúng không;
- prompt có tự thêm thông tin ngoài nguồn không.

Vì vậy sau Gold v2, bước có giá trị nhất là dựng answer-generation eval harness.

## 5. Checklist Phase 6 đề xuất

### 5.1. Xác định answer runtime

- [ ] Tìm trong repo có RAG answer-generation runtime thật chưa.
- [ ] Nếu chưa có, tạo research harness tối thiểu:
  - input: gold question;
  - retrieval: dùng `bm25_baseline`;
  - context: top-k chunks;
  - output JSON: `answer`, `citations`, `refused`.

### 5.2. Chuẩn hóa prompt trả lời

- [ ] Prompt bắt buộc trả lời dựa trên context.
- [ ] Không nhắc thuật ngữ nội bộ.
- [ ] Nếu thiếu căn cứ thì refuse ngắn gọn.
- [ ] Citation phải dùng chunk/source ids hợp lệ.

### 5.3. Evaluator

- [ ] Dùng `research/answer_eval.py` làm evaluator nền.
- [ ] Kiểm tra required facts coverage.
- [ ] Kiểm tra forbidden claims.
- [ ] Kiểm tra citation overlap với expected citations.
- [ ] Kiểm tra refusal đúng với 15 unanswerable cases.

### 5.4. Benchmark report

- [ ] Chạy trên 120 Gold v2 cases.
- [ ] Xuất JSON/MD/CSV report.
- [ ] Tách lỗi theo nhóm:
  - missing fact;
  - wrong citation;
  - hallucination/forbidden claim;
  - refusal miss;
  - over-refusal.

## 6. Definition of Done cho bước tiếp theo

Phase 6 được coi là xong khi:

- Có command chạy answer benchmark tái lập được.
- Có report answer/citation/refusal trên Gold v2 approved.
- Có kết luận rõ prompt/runtime nào đang tốt nhất.
- Full tests vẫn pass.
- Chưa đổi production nếu chưa có task production riêng.

## 7. Sau Phase 6

Nếu answer/citation đạt yêu cầu:

1. Tạo task production riêng để đổi retrieval default sang `bm25_baseline`.
2. Nối answer runtime vào app/API nếu chưa có.
3. Thêm regression test production.

Nếu answer/citation chưa đạt:

1. Sửa prompt/context packing.
2. Thêm citation sanitation.
3. Chỉ quay lại retrieval/graph nếu lỗi chủ yếu là thiếu supporting chunks.

