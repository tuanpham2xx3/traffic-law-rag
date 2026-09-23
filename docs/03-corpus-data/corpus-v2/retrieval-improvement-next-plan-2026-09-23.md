# Kế hoạch cải thiện retrieval sau corpus v2

## 1. Hiện trạng

Candidate `bm25_text_normalized` hiện đạt:

- Common Gold 76: All Recall@10 `0.78947`, chunk recall `0.85307`, doc recall
  `0.67105`, MRR@10 `0.68300`.
- Nhóm phí/đăng kiểm 24: All Recall@10 `1.00000`.

Trong Common Gold còn 16 câu không lấy đủ evidence. Chúng tập trung vào:

1. câu nêu rõ văn bản/hiệu lực nhưng chưa khóa đúng `doc_id` hoặc vùng hiệu lực;
2. câu cần đồng thời 2–3 khoản/điều hoặc nhiều văn bản;
3. câu chuyển tiếp, bãi bỏ, hiệu lực cần quan hệ giữa quy định chính và điều khoản
   chuyển tiếp;
4. câu liệt kê đầy đủ nhưng một truy vấn phẳng chỉ ưu tiên một vài mục.

Do đó không tiếp tục thêm synonym/rule riêng cho từng câu Gold.

## 2. Cơ sở nghiên cứu

- Ammann et al., *Question Decomposition for Retrieval-Augmented Generation*,
  ACL 2025: phân rã câu hỏi, retrieve từng câu con, hợp nhất rồi rerank; báo cáo
  tăng MRR@10 36,7% và answer F1 11,6% trên benchmark multi-hop.
  <https://aclanthology.org/2025.acl-srw.32/>
- Reuter et al., *Towards Reliable Retrieval in RAG Systems for Large Legal
  Datasets*, NLLP 2025: Summary-Augmented Chunking giảm lỗi chọn nhầm văn bản
  trong corpus pháp luật có nhiều văn bản giống nhau.
  <https://aclanthology.org/2025.nllp-1.3/>
- Gokhan & Briscoe, *Grounded Answers from Multi-Passage Regulations*, NLLP
  2025: regulatory QA cần đánh giá và rerank evidence nhiều đoạn; mô hình LTR tốt
  nhất đạt Recall@10 0,6403 trên ObliQA-MP.
  <https://aclanthology.org/2025.nllp-1.10/>
- Chae et al., *Evaluating Structure-Aware Retrieval and Safety in
  Statute-Centric Legal QA*, ACL 2026: bằng chứng pháp luật phân tán theo cấu trúc
  phân cấp; phải đánh giá đồng thời retrieval và khả năng từ chối khi context
  thiếu.
  <https://aclanthology.org/2026.acl-long.2112/>

## 3. Kiến trúc candidate

```text
User query
   |
   v
Intent/facet planner (không trả lời user)
   |-- explicit document/location --> khóa doc/điều/khoản trước khi search
   |-- atomic query ---------------> BM25 text-normalized hiện tại
   `-- multi-facet query ----------> 2–4 subquery độc lập
                                       |
                                       v
                              retrieve top-N mỗi facet
                                       |
                                       v
                         merge + deduplicate + coverage rerank
                                       |
                                       v
                         bounded structural completion
                                       |
                                       v
                                  final top 10
```

Gemini ở tầng planner chỉ xuất JSON gồm intent, văn bản được nhắc rõ, các facet
và mức tin cậy; nó không được tạo câu trả lời pháp luật. Nếu output lỗi, timeout
hoặc confidence thấp, hệ thống quay về `bm25_text_normalized`.

## 4. Các pha thử nghiệm

### Pha A — deterministic document/location lock

- Chuẩn hóa ký hiệu như `79/2024/TT-BCA`, `Luật Đường bộ 2024`, Điều/Khoản/Điểm.
- Chỉ khóa `doc_id` khi query nêu rõ văn bản hoặc resolver đạt confidence cao.
- Với câu hỏi hiệu lực/chuyển tiếp, ưu tiên section `hiệu lực`, `điều khoản chuyển
  tiếp`, `bãi bỏ`, nhưng không loại evidence nội dung chính.
- Không đoán văn bản khi user không nêu.

Mục tiêu: sửa nhóm câu atomic về danh mục xe ưu tiên, thành phần đường bộ, ngày
hiệu lực và cơ quan có thẩm quyền.

### Pha B — facet decomposition có kiểm soát

- Chỉ kích hoạt khi câu có nhiều vế, từ nối đồng thời, yêu cầu so sánh/chuyển
  tiếp, hoặc planner xác định cần từ hai evidence trở lên.
- Tối đa 4 facet; mỗi facet phải là biến đổi trung thành từ query, không thêm sự
  kiện pháp lý.
- Retrieve top 8–12 cho từng facet bằng `text_only + normalized_rerank`.
- Log query hash, facet, latency và route; không log nguyên văn nếu production
  policy cấm.

Mục tiêu: các câu về nguồn gốc + sở hữu + nghĩa vụ tài chính, GPLX + điều kiện
thuê xe, kiểm định khí thải và điều khoản chuyển tiếp.

### Pha C — coverage-aware merge/rerank

Điểm candidate không chỉ dựa vào độ giống query:

```text
score = lexical_rank + facet_coverage + explicit_doc_bonus
        + legal_location_bonus + validity_bonus - duplicate_penalty
```

- Mỗi facet đủ confidence được dành tối đa một slot trước khi lấp phần còn lại.
- Deduplicate theo `chunk_id` và nội dung chuẩn hóa.
- Giới hạn cuối cùng top 10 để không tăng context vô hạn.
- Không dùng hard-coded chunk ID từ Gold.

### Pha D — structural completion bị giới hạn

Chỉ thêm parent/neighbor khi:

- chunk trúng là một điểm/khoản bị tách;
- câu hỏi yêu cầu “đầy đủ”, “đồng thời”, “ngoại lệ”, “được xử lý thế nào”;
- neighbor cùng Điều/Phụ lục hoặc có quan hệ amendment/transition đã xác minh.

Không mở rộng láng giềng toàn cục. Phase 5 trước đây đã chứng minh graph expansion
không giới hạn làm All Recall giảm còn khoảng `0.684`.

### Pha E — Summary-Augmented Chunking ablation

- Sinh một summary chung, ngắn, trung tính cho mỗi văn bản; kiểm tra thủ công hoặc
  đối chiếu metadata trước khi dùng.
- Không nối summary trực tiếp vào trường `text` đang thắng benchmark.
- Index summary riêng và chỉ dùng như document-routing signal trọng số thấp.
- So sánh generic summary với metadata pháp lý hiện có; nghiên cứu của Reuter et
  al. cho thấy generic summary có thể tốt hơn summary nhồi các trường pháp lý.

## 5. Thiết kế benchmark

Không dùng 76 câu Gold để vừa chỉnh rule vừa kết luận. Tách:

- dev: dùng để phân tích và chọn tham số;
- sealed holdout: chỉ mở khi candidate đã chốt;
- fee/inspection 24: regression suite bắt buộc giữ 24/24;
- natural-language set: typo, không dấu, thiếu dữ kiện, nhiều lượt;
- abstention/OOD set: corpus không có hoặc câu ngoài giao thông đường bộ;
- citation E2E: answer claim phải mở đúng PDF/trang.

Gate đề xuất để promote canary:

| Metric | Gate |
|---|---:|
| Common All Recall@10 | `>= 0.85` |
| Common chunk recall@10 | `>= 0.88` |
| Common MRR@10 | `>= 0.70` |
| Fee/inspection All Recall@10 | `= 1.00` |
| Empty-result rate | `= 0` trên in-scope Gold |
| Citation PDF/page validity | `= 1.00` |
| Retrieval p95 không gồm Gemini | `< 500 ms` trên VPS |
| Planner timeout | fallback an toàn, không làm request fail |

Chỉ promote nếu sealed holdout và end-to-end answer không regression. Giữ
`bm25_safe_router` làm kill switch.

## 6. Thứ tự triển khai

1. Audit lại 16 case fail để xác nhận Gold và mapping chunk/doc không sai.
2. Làm Pha A và benchmark độc lập.
3. Làm Pha B+C sau feature flag, cache planner output trong benchmark.
4. Chỉ thêm Pha D nếu B+C vẫn thiếu evidence cùng cấu trúc.
5. Thử Pha E như ablation riêng; loại nếu làm giảm nhóm phí/đăng kiểm.
6. Chạy answer benchmark, citation verification, latency và memory trên VPS
   2c/2GB.

Ưu tiên hiện tại là A → B+C. Đây là thay đổi nhỏ hơn xây graph/vector database
mới, phù hợp VPS 2c/2GB và trực tiếp nhắm vào dạng lỗi quan sát được.
