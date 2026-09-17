# Hành trình nghiên cứu và xây dựng Legal RAG giao thông v2

Ngày cập nhật: 2026-09-17. Tài liệu này là nguồn chính để viết chương phương pháp, thực nghiệm, thảo luận và làm slide bảo vệ.

## 1. Câu hỏi nghiên cứu

Làm thế nào xây dựng hệ thống hỏi đáp pháp luật giao thông tiếng Việt có khả năng tìm đúng căn cứ ở cấp Điều–Khoản–Điểm, trả lời đủ ý và trích nguồn kiểm chứng được, trong khi backend demo chỉ có 2 vCPU, 2 GB RAM và 40 GB đĩa?

Ba tiêu chí được tách riêng:

1. **Retrieval:** có lấy được chunk pháp lý đúng trong top-k không?
2. **Evidence packing/generation:** khi có nguồn, câu trả lời có đủ fact và chỉ dùng citation được phép không?
3. **Validity/abstention:** có phân biệt văn bản sửa đổi, thời điểm hiệu lực và trường hợp thiếu dữ kiện không?

Tách ba tầng này giúp tránh lỗi phổ biến của v1: một con số tổng hợp cao nhưng không biết cải thiện đến từ retriever, prompt hay việc vô tình nhìn Gold.

## 2. Xuất phát điểm và bài học từ v1

V1 có nhiều thành phần hữu ích — BM25, query decomposition, router, answer/citation gates — nhưng dữ liệu và phép đo chưa đủ sạch để kết luận:

- OCR chứa header/footer, số trang, ký tự rác và bảng/form bị nhận diện sai.
- Chunk chưa luôn bảo toàn cấu trúc pháp lý và provenance PDF/trang.
- Luồng hỏi lại yêu cầu người dùng cung cấp quá nhiều slot trước khi trả lời.
- Một generator offline từng đọc trực tiếp `required_facts` và `expected_citations`; điểm fact recall khi đó chỉ là evidence-oracle, không phải chất lượng Gemini tự sinh.
- Safe router/filter đôi khi khóa nhầm họ văn bản và làm giảm recall.

Quyết định: không vá tiếp dữ liệu lẫn lộn. Tạo workspace corpus v2 biệt lập, giữ PDF gốc, correction ledger, Gold và artifact thí nghiệm có checksum.

## 3. Xây corpus v2

### 3.1 Luồng xử lý

1. Gom PDF gốc và giữ provenance.
2. Chọn text extraction hoặc OCR theo từng trang.
3. Loại header Công báo, chữ ký số, số trang đứng riêng và ký tự phi logic; không tự bịa nội dung luật.
4. Tách phần quy phạm khỏi phụ lục biểu mẫu. Form trống được giữ để tra cứu nhưng không đưa vào normative index.
5. Chuyển bảng hợp lệ thành semantic facts có nghĩa, giữ hàng/cột/đơn vị/trang.
6. Chunk theo Chương–Mục–Điều–Khoản–Điểm, kèm `doc_id`, trang, hash và vai trò văn bản.
7. Gemini qua 9Router chỉ hỗ trợ audit; PDF và kiểm tra deterministic quyết định cuối cùng.

### 3.2 Trạng thái candidate

- 14/14 PDF nguồn đã được copy và xác minh SHA-256; tổng 719 trang đã audit.
- 13 văn bản quy phạm.
- 5.088 chunks.
- 395 table facts đã duyệt.
- Sidecar bảng có 59 bảng logic/587 facts; 192 facts pending bị loại khỏi candidate.
- TT-13 phần 2 là form-only; tám forms/raw không đi vào normative index.
- Corpus checksum được ghi trong note provenance: `679adf88cc84cc2f1f23ef111f7f6a2dfe65c67749b0425285ffa2ef836bad64`.

Cách trình bày đúng: đây là **corpus candidate đã kiểm soát provenance**, không phải “sạch tuyệt đối”. Risk còn lại phải xuất hiện trong ledger.

## 4. Xây Gold và nguyên tắc đánh giá

- 150 câu dev đã được người dùng review.
- 138 câu answerable tạo thành retrieval dev view.
- 12 câu thiếu dữ kiện được tách riêng để sau này đo refusal/abstention; không tính vào retrieval recall.
- Expected citation được kiểm tra tồn tại trong corpus.
- Holdout cũ đã bị nhìn trong quá trình phát triển nên không dùng tiếp cho promotion. Sealed holdout mới chỉ chạy sau khi đóng băng candidate.

Chỉ số chính:

- Any Recall@10: ít nhất một citation đúng xuất hiện trong top 10.
- All Recall@10: tất cả citation đúng xuất hiện; cần diễn giải cẩn thận vì câu có 12–13 citation không thể đạt all@10.
- Mean relevant-chunk recall@10 và MRR@10.
- Answer stage: required-fact coverage, expected-citation hit, citation faithfulness, refusal rate, latency và token.

## 5. Hành trình retrieval

### 5.1 Baseline và lỗi đo

Safe-router BM25 chỉ đạt Any@10 85,51%. Khi bỏ filter không an toàn, BM25 full đạt 94,93%.

Trong quá trình thử RRF phát hiện bug: source score ghi đè fusion score do thứ tự merge dictionary. Sau khi sửa và thêm regression test, các kết quả hybrid cũ được đánh dấu không hợp lệ. Đây là bài học quan trọng: metric cao/thấp có thể do lỗi implementation, nên mọi kết luận phải đi kèm test và artifact.

### 5.2 Các phương án đã thử

| Phương án | Any@10 | All@10 | Mean chunk recall@10 | MRR@10 | Kết luận |
| --- | ---: | ---: | ---: | ---: | --- |
| BM25 safe router | 85,51% | 67,39% | 77,03% | 0,7446 | Filter làm mất nguồn; không chọn |
| BM25 full corpus | 94,93% | 71,01% | 83,31% | 0,7827 | Baseline mạnh và nhẹ |
| BM25 full + E5 RRF | 96,38% | 69,57% | 85,21% | 0,8368 | Tăng recall nhưng làm mất 2 BM25 hit |
| + structural anchor | 97,83% | 70,29% | 86,29% | khoảng 0,838 | Cứu citation Điều/hạng GPLX, không any-hit regression |
| + parent→children | **99,28%** | **71,74%** | **87,74%** | **0,8398** | Candidate dev tốt nhất: 137/138 |

Không so trực tiếp bảng này với kết quả RF2 50 câu trước đó vì Gold và phân phối câu hỏi khác nhau.

### 5.3 Hướng bị loại và lý do

- Tăng trọng số BM25 toàn cục 1,5×/2×: Any@10 giảm xuống 86,23%; **reject**.
- Safe document/topic filter: khóa sai họ văn bản ở một số câu; **reject làm mặc định**.
- Rerank/graph phase cũ: chậm hơn, khoảng 200–326 ms, không thắng BM25 full; **reject cho demo**.
- Tăng context mù quáng: tốn token và có nguy cơ “lost in the middle”; thay bằng evidence packing có cấu trúc.
- Ép ưu tiên văn bản năm 2026 để lấy 100%: không làm, vì chưa có temporal resolver/hiệu lực được xác minh; tránh overfit một case.

### 5.4 Vì sao đạt 99,28%

Kết quả không đến từ một model duy nhất mà từ chuỗi cải tiến:

1. Corpus/Gold được chuẩn hóa và loại unanswerable khỏi retrieval metric.
2. Dùng BM25 full làm baseline công bằng thay vì safe router.
3. Sửa đúng implementation RRF.
4. Kết hợp BM25 và `intfloat/multilingual-e5-base` bằng RRF.
5. Giữ tối đa một BM25 structural anchor khi query nêu Điều hoặc định nghĩa hạng GPLX.
6. Với query định nghĩa/danh sách, nếu đã tìm thấy chunk Điều cha thì mở rộng sang các Khoản con trực tiếp; không tràn xuống mọi Điểm.
7. So từng case gain/regression, không chỉ nhìn aggregate: parent→children cứu 2 case và không gây any-hit regression.

Case duy nhất còn miss hỏi 12 cấu thành hệ thống giao thông thông minh. Bản cũ ND-165 có nội dung gần trùng và được xếp trên bản sửa đổi ND-241. Cách sửa đúng là temporal/amendment resolver, không phải hard-code case ID.

## 6. Evidence packing và answer generation

Retrieval top-10 và context cho generator là hai tầng khác nhau. Với câu yêu cầu danh sách 13 điểm, top-10 về mặt toán học không thể chứa đủ. Evidence pack được phép lấy các Điểm anh em cùng `doc_id + Điều + Khoản` khi đã có ít nhất hai Điểm của cụm đó; logic không nhìn citation Gold.

Pilot Gemini qua 9Router:

| Pilot | Fact coverage | Expected citation hit | Citation faithfulness | Latency trung bình | Token |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pro, 10 câu cân bằng trước expansion | 95,90% | 90% | 100% | 12,0 s | 83.078 |
| Flash, 10 câu cân bằng, evidence pack 18 | 96,67% | 100% | 100% | 7,0 s | 85.269 |
| Rerun 3 failure bằng Pro + evidence pack | 100% | 100% | 100% | 14,0 s | 27.403 |

Các con số trên là pilot nhỏ và fact coverage dùng matcher lexical; chưa đủ tuyên bố production accuracy. Một miss của Flash là Gold scope mismatch: câu hỏi chỉ hỏi tỷ lệ đô thị thông thường nhưng Gold bắt buộc thêm quy tắc đô thị đặc thù 50%. Không sửa prompt để nói thừa chỉ nhằm nâng điểm; cần review Gold.

## 7. Lựa chọn phù hợp với VPS 2C/2GB/40GB

### Demo ổn định

- Build corpus và embedding offline.
- VPS: một API worker, BM25/index read-only, SQLite guest/session, giới hạn concurrency gọi Gemini.
- Không load SentenceTransformer/E5 trên VPS 2 GB. Nếu cần dense retrieval, chạy dịch vụ ngoài hoặc precompute/index nhẹ sau khi đo RAM thật.
- Gemini Pro làm reviewer/teacher offline; Flash phù hợp hơn cho answer path về latency, nhưng vẫn phải có timeout, cache và structured refusal.
- PDF đặt ở Nginx static hoặc object storage; API trả `source_pdf_url`, `source_page`, `chunk_id`.

### Hướng sản phẩm sau demo

- Trả lời khung chung trước khi hỏi lại; chỉ hỏi tối đa một biến quyết định nếu thiếu dữ kiện làm thay đổi kết luận.
- Session chỉ lưu fact người dùng đã nói, không lưu suy đoán của model như sự thật.
- Xây amendment/effective-date graph đã xác minh, rồi benchmark độc lập trước khi promote.

## 8. Nguồn nghiên cứu và cách áp dụng

| Nghiên cứu | Ý dùng trong đề tài | Cách áp dụng có kiểm chứng |
| --- | --- | --- |
| [LegalBench-RAG (2024)](https://arxiv.org/abs/2408.10343) | Retrieval đoạn pháp lý nhỏ, chính xác | Chunk Điều/Khoản/Điểm; đo precision/recall citation |
| [Finding the Law, EACL 2023](https://aclanthology.org/2023.eacl-main.203/) | Cấu trúc/topology văn bản là tín hiệu | Structural anchor và parent/child expansion |
| [HyPA-RAG, 2024](https://aclanthology.org/2024.customnlp4u-1.18/) | Hybrid sparse+dense+graph, routing theo độ khó | Dùng làm giả thuyết A/B, không mặc định đúng cho luật Việt Nam |
| [Multilingual E5](https://arxiv.org/abs/2402.05672) | Dense retrieval đa ngôn ngữ | Benchmark E5-base với prefix `query:`/`passage:` |
| [BGE-M3](https://arxiv.org/abs/2402.03216) | Dense/sparse/multi-vector đa ngôn ngữ | Backlog; chưa chọn vì RAM và chưa benchmark thắng |
| [RRF, SIGIR 2009](https://doi.org/10.1145/1571941.1572114) | Fusion không giám sát | Hợp nhất BM25+E5; có regression test implementation |
| [Lost in the Middle, TACL 2024](https://aclanthology.org/2024.tacl-1.9/) | Context dài không bảo đảm tốt hơn | Evidence pack theo cấu trúc, giới hạn token/chunk |
| [BERGEN, EMNLP 2024](https://aclanthology.org/2024.findings-emnlp.449/) | Chuẩn hóa benchmark theo từng tầng RAG | Tách retrieval, packing, generation và gates |
| [Legal QA Groundedness, NLLP 2024](https://aclanthology.org/2024.nllp-1.14/) | LLM judge không phải chân lý tuyệt đối | Citation/deterministic checks + human review |

Paper chỉ cung cấp giả thuyết và thiết kế; quyết định của dự án dựa trên benchmark corpus tiếng Việt của chính đề tài.

## 9. Cách tái lập kết quả chính

Từ root repository:

```powershell
py scripts/build_gold_scale_retrieval_view.py --gold data/laws/workspace_v2/eval/gold_scale_150/human_review_20260917_complete/human_reviewed_pilot.yaml --chunks data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl --out data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/gold_retrieval.yaml

py -m traffic_eval.retrieval.embedding_vector_ablation --gold data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/gold_retrieval.yaml --chunks data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl --methods e5_base --e5-cache-dir data/laws/workspace_v2/vectors/e5_base --e5-model-cache-dir .cache/huggingface --e5-local-files-only --e5-no-progress --top-k 10 --out-dir data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/e5_ablation_structural_children

py scripts/prepare_gold_scale_answer_inputs.py --gold data/laws/workspace_v2/eval/gold_scale_150/human_review_20260917_complete/human_reviewed_pilot.yaml --retrieval-report data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/e5_ablation_structural_children/phase3_embedding_vector_report.json --out-dir data/laws/workspace_v2/eval/gold_scale_150/answer_dev_138/inputs
```

Trước khi đưa số vào luận văn: ghi commit hash, checksum input, Python/package version, model ID, GPU/CPU, seed, command, ngày chạy và artifact output.

## 10. Việc còn thiếu trước khi tuyên bố product-ready

1. Review/sửa các Gold scope mismatch, đặc biệt `synthetic_0153748f9335`.
2. Chạy answer benchmark cân bằng 30–50 câu; sau khi đóng cấu hình mới chạy full dev.
3. Tạo sealed holdout mới, kiểm tra contamination và chỉ chạy một lần cho promotion.
4. Xây temporal/amendment resolver từ metadata hiệu lực đã xác minh.
5. Đo RSS/CPU/P50/P95 và burst test trên VPS 2C/2GB thật.
6. Hoàn thiện citation mở PDF đúng file/trang và smoke test P1/P2.
7. Đo refusal/abstention riêng trên 12 câu thiếu dữ kiện.

## 11. Thông điệp bảo vệ ngắn gọn

Đóng góp không phải là “dùng Gemini để trả lời luật”. Đóng góp là quy trình có thể kiểm chứng: corpus sạch có provenance, retrieval hybrid có baseline và ablation, evidence packing dựa trên cấu trúc pháp lý, generation bị giới hạn bởi nguồn, và mọi con số đều truy ngược được tới Gold, corpus, code và artifact.
