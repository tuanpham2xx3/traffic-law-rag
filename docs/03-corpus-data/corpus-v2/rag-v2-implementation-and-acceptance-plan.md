# Kế hoạch triển khai và nghiệm thu RAG trên corpus sạch v2

## 1. Mục tiêu

Xây dựng một phiên bản RAG pháp luật giao thông có thể chạy demo và có số liệu
nghiệm thu tái lập được, sử dụng corpus OCR sạch v2 làm nguồn duy nhất. Hệ thống
phải chứng minh riêng ba lớp chất lượng:

1. dữ liệu được phân đoạn đúng và truy vết được về văn bản/trang nguồn;
2. retrieval lấy đúng căn cứ pháp lý;
3. Gemini trả lời trung thành với bằng chứng, trích dẫn đúng và biết từ chối khi
   corpus không đủ thông tin.

Phạm vi giai đoạn này kết thúc ở một candidate RAG đã qua gate. Việc thay thế
index production hoặc deploy VPS chỉ được làm ở giai đoạn sau.

## 2. Đầu vào đã chốt

### Corpus chuẩn

- Nguồn candidate: `data/laws/workspace_v2/review/final_9router/auto_adjudication_20260916/documents/`.
- Chỉ ingest các tài liệu có `allowed_for_normative_index: true`.
- Bảng chỉ được ingest từ `documents/tables_semantic/approved_table_facts.jsonl`.
- `forms_raw`, bảng pending, cache review và nội dung phụ lục biểu mẫu thô không
  được đi vào normative index.
- PDF gốc, `tc_page`, checksum và correction ledger được giữ làm provenance,
  không dùng trực tiếp làm text retrieval.

### Gold kế thừa từ project cũ

Gold nhập ban đầu nằm tại `evals/gold/rf2/framework-scenario-answer-real-corpus-gold-v1.yaml` trong chính worktree v2. Benchmark corpus v2 chỉ được dùng bản đã remap và source-check dưới `data/laws/workspace_v2/eval/`; không đọc artifact từ worktree legacy bên ngoài.

- 50 case thực tế, toàn bộ `frozen`, `source_check passed`, `human_approved`;
- từng chạy real-corpus answer gate;
- có scenario, answer units, required/forbidden claims và citation theo từng
  issue nên phù hợp nhất để nghiệm thu chatbot thực tế.

Gold v2 cũ (120 case human-approved) được giữ làm regression/coverage phụ.
Không dùng test split đã consumed của Gold v2 để quyết định promote.

Gold được **copy**, không move và không sửa tại project cũ. Chunk ID trong
RF2/Gold v2 đang tham chiếu corpus v1 nên phải remap sang corpus v2 bằng `doc_id + Điều
+ Khoản + Điểm + nội dung`, không được thay bằng suy đoán của model.

### Quy tắc chống leakage

30 case test của Gold v2 đã từng được dùng cho quyết định RC1 nên chỉ còn giá trị regression,
không được gọi là sealed holdout. Trước nghiệm thu cuối phải tạo một holdout mới,
khóa checksum trước khi chạy candidate cuối. Gemini có thể soạn candidate case,
nhưng căn cứ và đáp án phải qua source verification; chủ đồ án duyệt mẫu rủi ro
cao và báo cáo phải ghi rõ nguồn gốc tập đánh giá.

## 3. Kiến trúc đích

```text
Corpus v2 đã duyệt
  -> parser cấu trúc pháp luật
  -> chunk Điều/Khoản/Điểm + table facts
  -> BM25 index + E5 vector index
  -> hybrid fusion / rerank
  -> evidence pack có provenance
  -> Gemini sinh câu trả lời
  -> source/citation verifier
  -> API trả answer + citations + trạng thái đủ/thiếu căn cứ
```

BM25 là baseline bắt buộc vì benchmark cũ kết luận `keep_bm25_baseline`. Vector
và hybrid chỉ được promote nếu thắng có ý nghĩa trên validation và không tạo
regression nghiêm trọng theo domain/reasoning type.

## 4. Cách dùng Gemini worker qua 9Router

Gemini worker hỗ trợ những việc cần đọc/ngữ nghĩa; deterministic code quyết định
những việc có thể kiểm tra bằng máy. Worker không được tự sửa corpus chuẩn hoặc
Gold đã duyệt.

| Worker | Nhiệm vụ | Đầu ra bắt buộc | Không được làm |
| --- | --- | --- | --- |
| W1 Corpus auditor | rà hierarchy, chunk đứt nghĩa, metadata và provenance | JSONL issue ledger | sửa text luật trực tiếp |
| W2 Gold mapper | đề xuất ánh xạ chunk v1 -> v2 kèm đoạn nguồn | mapping candidate + confidence | tự chấp nhận mapping mơ hồ |
| W3 Retrieval analyst | phân loại failure theo domain/reasoning | failure report có case ID | chỉnh Gold để tăng điểm |
| W4 Answer evaluator | chấm groundedness, completeness, citation, refusal | per-case verdict JSONL | dùng kiến thức ngoài evidence để hợp thức hóa answer |
| W5 Adversarial reviewer | tìm missing exception, temporal conflict, overclaim | blocker ledger | bỏ qua case fail |

Mọi request worker phải ghi `worker`, model, prompt version, input checksum,
timestamp, token usage và output checksum. Chạy qua local 9Router có cache,
concurrency giới hạn và retry có backoff. Kết quả worker chỉ là advisory cho
tới khi vượt deterministic gate tương ứng.

## 5. Các work package

### WP0 — Freeze đầu vào và baseline

1. Ghi commit hiện tại, checksum corpus, danh sách tài liệu được/phải loại.
2. Build candidate trong thư mục cô lập; không ghi `data/laws/chunks` production.
3. Chạy unit test parser/chunker/table facts hiện có.
4. Lưu manifest môi trường: Python, dependency, embedding model, device, seed.

Đầu ra: `run_manifest.json`, candidate chunks, báo cáo coverage và checksum.

Gate WP0:

- 100% tài liệu được phép ingest xuất hiện đúng một lần;
- 0 `forms_raw` và 0 table fact pending trong index;
- mọi chunk có `chunk_id`, `doc_id`, content hash và page provenance;
- build lặp lại cho cùng checksum phải cho cùng tập chunk.

### WP1 — Nhập và tái chuẩn hóa Gold v2

1. Copy RF2 frozen Gold vào vùng `evals/gold_rf2_primary_import/`.
2. Validate schema, checksum, frozen/source-check/human approval và 50 case.
3. Remap citation RF2 sang chunk v2; giữ các refusal case.
4. Đánh dấu từng mapping: `exact`, `semantic_match`, `missing`, `ambiguous`.
5. W2 đề xuất cho `semantic_match/ambiguous`; deterministic matcher và source
   location là bằng chứng chính.
6. Case không còn được corpus v2 hỗ trợ phải giữ lại và báo `unsupported`, không
   âm thầm xóa.

Đầu ra: Gold v2 remapped, mapping ledger, coverage report và danh sách blocker.

Gate WP1:

- đủ 50 RF2 case, không duplicate ID, không thay câu hỏi/expected answer;
- 100% mapping có audit trail;
- mọi expected citation của case answerable trỏ tới chunk tồn tại hoặc được ghi
  rõ `unsupported`;
- test cũ được gắn nhãn `consumed_regression_test`.

### WP2 — Chunking và lexical baseline

1. Parse theo `Chương -> Mục -> Điều -> Khoản -> Điểm`.
2. Không tách mất ngữ cảnh của khoản/điểm; phần dài phải overlap có kiểm soát.
3. Table fact trở thành chunk riêng với tiêu đề bảng, khóa hàng/cột, đơn vị và
   trang nguồn.
4. Build lookup + BM25 trên `text` và `enriched_text`.
5. Chạy Gold dev, sau đó validation; xuất Recall@1/5/10, MRR@10 và failure type.

Gate WP2:

- parser/chunk structural tests pass;
- exact citation lookup không sai `doc_id/Điều/Khoản/Điểm`;
- BM25 corpus v2 không thấp hơn baseline cũ trên tập case cùng coverage;
- Recall@10 mục tiêu tối thiểu 0.90 trên các case answerable được support;
- mọi regression được liệt kê, không chỉ báo điểm trung bình.

### WP3 — Vector và hybrid retrieval

1. Build multilingual-E5 embeddings từ `enriched_text` khi có, ngược lại `text`.
2. So sánh BM25, vector-only và hybrid trên cùng candidate/gold/config.
3. Thử fusion/rerank có giới hạn; không tuning bằng test split.
4. W3 phân tích failure theo domain, single-hop, multi-hop, temporal, adversarial.

Gate WP3:

- hybrid phải tăng Recall@10 hoặc MRR@10 trên validation so với BM25;
- không làm giảm exact citation và temporal cases quá ngưỡng đã freeze;
- cấu hình thắng phải tái lập được từ command + seed + checksum;
- nếu không thắng rõ ràng, giữ BM25 làm default và vector ở chế độ shadow.

### WP4 — Answer generation và citation guard

1. Tạo evidence pack chỉ từ kết quả retrieval được chọn.
2. Prompt Gemini yêu cầu tách: kết luận, điều kiện/ngoại lệ, căn cứ, giới hạn.
3. Không đủ bằng chứng thì hỏi làm rõ hoặc từ chối có kiểm soát.
4. Source verifier kiểm tra trích dẫn tồn tại và claim được evidence hỗ trợ.
5. W4 chấm từng answer; W5 rà overclaim, missing exception và hiệu lực thời gian.

Gate WP4:

- citation validity = 100%;
- grounded/faithful >= 95% trên validation;
- 15 case unanswerable không được bịa căn cứ;
- không có blocker về sai số điều, sai văn bản, đảo nghĩa nghĩa vụ/ngoại lệ;
- lưu đầy đủ retrieval trace, prompt/model version, answer và verdict.

### WP5 — Holdout mới và nghiệm thu cuối

1. Tạo case mới phủ các domain còn yếu và văn bản mới của corpus v2.
2. Loại trùng ngữ nghĩa với 120 Gold cũ; source-check và human approve.
3. Freeze file + checksum trước khi chạy candidate cuối.
4. Chạy một lần cho BM25 baseline và candidate đã chọn.
5. Xuất báo cáo paired comparison, failure list và quyết định promote/hold.

Gate WP5:

- holdout không dùng trong tuning;
- không có critical legal error;
- các threshold WP2–WP4 đạt trên holdout hoặc có quyết định `hold` rõ ràng;
- một người khác có thể chạy lại bằng lệnh trong báo cáo.

### WP6 — API/demo candidate

1. Đóng gói index version + manifest và cấu hình runtime candidate.
2. API trả `answer`, citations, source pages, confidence/status và trace ID.
3. Test local API, streaming, timeout, reconnect và câu hỏi liên tiếp của guest.
4. Chỉ nối FE Vercel sau khi candidate qua gate; production index vẫn có rollback.

Gate WP6:

- smoke/E2E Gold pass theo threshold đã chốt;
- không treo request; timeout trả lỗi có cấu trúc;
- citation từ API mở đúng tài liệu/trang;
- demo có version corpus/index/model hiển thị trong log.

## 6. Ma trận nghiệm thu

| Lớp | Phép đo chính | Điều kiện chặn promote |
| --- | --- | --- |
| Corpus | coverage, provenance, deterministic build | thiếu tài liệu, lẫn raw form, mất trang |
| Chunk | hierarchy và semantic completeness | sai Điều/Khoản/Điểm, chunk vô nghĩa |
| Retrieval | Recall@k, MRR, exact citation | thua BM25 hoặc regression pháp lý nghiêm trọng |
| Answer | faithfulness, completeness, refusal | bịa luật, sai ngoại lệ, sai hiệu lực |
| Citation | validity và claim support | citation không tồn tại/không hỗ trợ claim |
| Runtime | latency, timeout, reconnect, traceability | treo request hoặc không truy được phiên bản |

Mỗi gate phải tạo cả JSON machine-readable và Markdown tóm tắt. Không được chỉ
ghi “pass”; phải có mẫu số, tử số, case fail và checksum đầu vào.

## 7. Thứ tự giao việc cho worker

1. Main process chạy WP0 và deterministic checks.
2. W1 audit chunk candidate; main process phân loại blocker.
3. W2 remap Gold; main process xác minh mapping và khóa Gold dev/validation.
4. Main process build BM25/E5/hybrid; W3 chỉ phân tích failure.
5. Main process sinh answer traces; W4 và W5 chấm độc lập.
6. Main process tổng hợp disagreement, chạy lại deterministic verification và
   đưa ra quyết định `promote`, `hold` hoặc `reject`.

Worker có thể chạy song song trong cùng WP khi không ghi chung file. Mỗi worker
ghi artifact riêng; chỉ main process được merge và thay trạng thái gate.

## 8. Definition of Done

Giai đoạn được coi là hoàn thành khi:

- corpus candidate được freeze và build tái lập;
- Gold cũ được nhập đủ, remap có audit trail;
- BM25 baseline và hybrid/vector đã được so sánh công bằng;
- answer/citation/refusal được đánh giá riêng;
- có holdout mới chưa bị dùng để tuning;
- không còn critical legal blocker;
- có báo cáo nghiệm thu, failure ledger, lệnh chạy lại và quyết định promotion;
- API candidate chạy local ổn định và sẵn sàng nối FE demo.

## 9. Việc thực hiện ngay sau khi duyệt plan

Lượt triển khai đầu tiên chỉ làm WP0 + WP1: freeze candidate, copy Gold cũ,
validate 120 case và tạo báo cáo remap. Chưa gọi Gemini cho toàn bộ dữ liệu ngay;
chỉ gửi các mapping không giải được bằng `doc_id/Điều/Khoản/Điểm` cho W2. Sau khi
WP1 được nghiệm thu mới build và benchmark BM25 ở WP2.
