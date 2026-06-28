# Traffic-RAG - Giai đoạn 2.5: Đóng gói chất lượng retrieval nền

Tài liệu này là kế hoạch triển khai giai đoạn 2.5, nằm giữa giai đoạn 2 và giai đoạn 3. Mục tiêu là biến pipeline chunking + lookup + BM25 hiện có thành một nền retrieval có thước đo, có báo cáo lỗi, có quality gate và đủ tin cậy trước khi thêm vector DB hoặc LLM.

Giai đoạn này rất quan trọng vì nếu retrieval chưa đo được chất lượng thì các bước sau như hybrid search, rerank, chatbot và citation sẽ khó debug. Phase 2.5 không nhằm mở rộng tính năng người dùng cuối; nó nhằm làm chắc phần lõi.

---

## 1. Trạng thái đầu vào

Giai đoạn 2 hiện đã có:

- Package `chunking/`.
- Location-first lookup theo `doc_id|article|clause|point`.
- BM25 baseline offline.
- Artifact trong `data/laws/chunks/`.
- Unit test cơ bản cho parser, chunker, lookup và BM25.
- Fixture đánh giá đã được tách thành parser-only, retrieval gold và RAG answer gold trong `tests/fixtures/`.

Artifact hiện tại:

| Artifact | Vai trò |
|---|---|
| `data/laws/chunks/corpus_v1_chunks.jsonl` | Corpus chunk đã chuẩn hóa |
| `data/laws/chunks/corpus_v1_lookup.json` | Location lookup index |
| `data/laws/chunks/corpus_v1_bm25.json` | BM25 index |
| `data/laws/chunks/corpus_v1_stats.json` | Thống kê build và warning |

Thông số build gần nhất:

| Chỉ số | Giá trị |
|---|---:|
| File đầu vào | 8 |
| Tổng chunk | 4076 |
| Chunk `article` | 20 |
| Chunk `clause` | 1246 |
| Chunk `point` | 2432 |
| Chunk `section_or_paragraph` | 378 |
| Chunk không thuộc Điều | 8 |
| Warning | 8 |

8 warning hiện tại là `preamble_without_article`, tức phần mở đầu của mỗi file không thuộc Điều. Đây là warning chấp nhận được nếu không có mất nội dung.

---

## 2. Mục tiêu phase 2.5

### Mục tiêu chính

1. Có evaluator tự động cho gold set.
2. Đo được chất lượng location lookup và BM25 bằng metric rõ ràng.
3. Sinh báo cáo lỗi để biết query nào fail, fail vì parser, alias, tokenizer, BM25 hay dữ liệu.
4. Mở rộng gold set đủ đại diện cho 8 văn bản trong corpus v1.
5. Biến evaluator thành quality gate có thể chạy trong test/CI.
6. Chốt baseline trước phase 3 để sau này biết vector search/rerank có thật sự cải thiện hay không.

### Ngoài phạm vi

- Chưa thêm LLM.
- Chưa build chatbot.
- Chưa build vector DB production.
- Chưa thêm Qdrant/FAISS nếu chưa có baseline đo được.
- Chưa sửa tay Markdown đã ingest.
- Không tối ưu retrieval bằng cảm tính nếu chưa có failure report.

---

## 3. Bất cập và nhược điểm hiện tại

### 3.1 Gold set quá nhỏ

Gold set cũ chỉ kiểm tra routing văn bản và location parsing, nên không đủ để đo chất lượng RAG end-to-end. Với kiểu test đó, hệ thống có thể pass nhưng vẫn fail khi cần retrieve đúng chunk cụ thể.

Hướng khắc phục:

- Tách location parser test khỏi retrieval/RAG gold set.
- Retrieval gold set phải dùng câu hỏi tự nhiên và `relevant_chunk_ids` cụ thể.
- RAG answer gold set phải có `expected_answer`, `required_facts`, `forbidden_claims` và case không trả lời được.
- Không chấp nhận doc-level matching cho câu hỏi retrieval answerable.

### 3.2 Chưa có evaluator tự động

Hiện đã có CLI lookup/search và unit test, nhưng chưa có command đọc gold set, chạy toàn bộ query, tính metric và sinh báo cáo.

Hướng khắc phục:

- Thêm module `chunking/eval.py`.
- Chạy bằng CLI:

```powershell
py -3 -m traffic_corpus.chunking.eval --gold tests/fixtures/retrieval-gold-set.yaml --out-dir data/laws/eval
```

- Output phải có JSON và Markdown để dễ đọc.

### 3.3 BM25 còn yếu với query không dấu và diễn đạt tự nhiên

BM25 hiện là baseline keyword. Nó dễ fail khi người dùng gõ không dấu, dùng từ đồng nghĩa, thiếu thuật ngữ pháp lý, hoặc hỏi kiểu tự nhiên.

Ví dụ rủi ro:

- `cap chung nhan dang ky xe` có thể trả kết quả không đúng văn bản nếu không dùng filter.
- Query về “phục hồi điểm” có thể cần cả `TT-65-2024-BCA` và `ND-168-2024`.
- Query về xử phạt cần phân biệt “hành vi”, “mức phạt”, “trừ điểm”, “biện pháp khắc phục”.

Hướng khắc phục trong phase 2.5:

- Chuẩn hóa tokenizer hỗ trợ cả có dấu và không dấu.
- Thêm alias/synonym pháp lý nhỏ, deterministic.
- Tăng trọng số cho `title`, `heading_chain`, `doc_id`, `official_symbol`, `article_path`.
- Dùng failure report để quyết định cải thiện, không sửa tùy tiện.

### 3.4 Lookup phụ thuộc alias và regex

Location-first mạnh khi query có Điều/Khoản/Điểm và gợi ý văn bản. Nhưng nếu alias thiếu hoặc query viết khác format thì có thể `parse_failed` hoặc `ambiguous`.

Hướng khắc phục:

- Audit alias trong `chunking/lookup.py` và `chunking/schema.py`.
- Thêm test cho biến thể:
  - `NĐ 168`
  - `ND 168`
  - `168/2024`
  - `Thông tư số 79`
  - `TT79`
  - `Luật TTATGTĐB`
- Giữ nguyên nguyên tắc: thiếu doc hint mà nhiều văn bản có cùng Điều thì trả `ambiguous`, không đoán.

### 3.5 Chưa có error taxonomy

Khi một query fail, hiện chưa có phân loại nguyên nhân. Nếu không phân loại, việc cải thiện sẽ rối.

Hướng khắc phục:

Mỗi failure nên gán một hoặc nhiều nhãn:

| Nhãn | Ý nghĩa |
|---|---|
| `parse_failed` | Không parse được Điều/Khoản/Điểm hoặc doc hint |
| `alias_missing` | Query có nhắc văn bản nhưng alias chưa nhận diện |
| `ambiguous_expected` | Query thiếu doc hint và đúng ra phải ambiguous |
| `wrong_doc` | Trả sai văn bản |
| `wrong_article` | Trả đúng văn bản nhưng sai Điều/Khoản/Điểm |
| `low_rank` | Có đáp án đúng nhưng ngoài top-k |
| `no_match` | Không có kết quả phù hợp |
| `ocr_noise` | OCR làm hỏng token/heading/nội dung |
| `tokenizer_gap` | Tokenizer không xử lý tốt dấu, số hiệu, viết tắt |
| `gold_unclear` | Gold case mô tả kỳ vọng chưa đủ rõ |

### 3.6 Chưa có báo cáo so sánh trước/sau

Nếu cải thiện tokenizer hoặc alias mà không có snapshot metric, không biết thay đổi đó tốt lên hay tệ đi.

Hướng khắc phục:

- Lưu `data/laws/eval/corpus_v1_retrieval_report.json`.
- Lưu `data/laws/eval/corpus_v1_retrieval_failures.md`.
- Lưu summary metric theo ngày/build.
- Test phải deterministic.

### 3.7 Gold set có rủi ro lỗi encoding hoặc dữ liệu kỳ vọng chưa chuẩn

Một số output console hiện có dấu hiệu hiển thị mojibake trên PowerShell. Cần phân biệt lỗi hiển thị console với lỗi thật trong file.

Hướng khắc phục:

- Audit file gold bằng UTF-8.
- Chuẩn hóa file YAML dùng `encoding="utf-8"`.
- Không để expected text phụ thuộc vào encoding console.
- Ưu tiên expected theo `doc_id`, `article_path`, `chunk_id`.

### 3.8 `table_blocks` hiện là 0

Stats hiện ghi `table_blocks: 0`. Có thể corpus hiện không có table Markdown đúng format, hoặc chunker chưa thống kê đủ table/caption/facts.

Hướng khắc phục:

- Audit một vài chunk có nội dung bảng/phụ lục.
- Nếu bảng tồn tại nhưng stats không ghi nhận, bổ sung thống kê.
- Thêm gold case cho bảng nếu văn bản có bảng quan trọng.

---

## 4. Thiết kế implementation đề xuất

### 4.1 Module mới

Thêm:

```text
chunking/eval.py
```

Vai trò:

- Đọc gold set YAML.
- Load `corpus_v1_lookup.json`.
- Load `corpus_v1_bm25.json`.
- Load `corpus_v1_chunks.jsonl`.
- Chạy từng query theo `mode`.
- Tính metric.
- Sinh report JSON/Markdown.
- Exit code khác 0 nếu không đạt quality gate.

### 4.2 CLI evaluator

Lệnh cơ bản:

```powershell
py -3 -m traffic_corpus.chunking.eval --gold tests/fixtures/retrieval-gold-set.yaml --out-dir data/laws/eval
```

Lệnh có quality gate:

```powershell
py -3 -m traffic_corpus.chunking.eval `
  --gold tests/fixtures/retrieval-gold-set.yaml `
  --out-dir data/laws/eval `
  --fail-under-location-accuracy 1.00 `
  --fail-under-recall-at-10 0.80
```

Output dự kiến:

| File | Vai trò |
|---|---|
| `data/laws/eval/corpus_v1_retrieval_report.json` | Metric đầy đủ và result từng case |
| `data/laws/eval/corpus_v1_retrieval_summary.md` | Báo cáo đọc nhanh |
| `data/laws/eval/corpus_v1_retrieval_failures.md` | Danh sách case fail và hướng debug |

### 4.3 Schema gold set

Đề xuất chuẩn hóa case:

```yaml
cases:
  - id: loc_nd168_dieu6
    query: "Điều 6 Nghị định 168"
    mode: location
    expected_doc_ids: ["ND-168-2024"]
    expected_article_paths:
      - article: "Điều 6"
    expected_status: ok
    tags: ["sanction", "location"]
    notes: "Tra Điều cụ thể theo Nghị định 168."
```

Với BM25:

```yaml
cases:
  - id: bm25_dang_ky_xe_lan_dau
    query: "cấp chứng nhận đăng ký xe lần đầu"
    mode: bm25
    expected_doc_ids: ["TT-79-2024-BCA"]
    expected_article_paths: []
    filters: {}
    tags: ["registration", "bm25"]
    min_rank: 10
```

Với ambiguous:

```yaml
cases:
  - id: loc_ambiguous_dieu6
    query: "Điều 6"
    mode: location
    expected_status: ambiguous
    tags: ["ambiguous", "location"]
```

Các field nên hỗ trợ:

| Field | Bắt buộc | Ý nghĩa |
|---|---|---|
| `id` | Có | ID ổn định cho report |
| `query` | Có | Câu truy vấn |
| `mode` | Có | `location` hoặc `bm25` |
| `expected_status` | Không | `ok`, `ambiguous`, `not_found`, `parse_failed` |
| `expected_doc_ids` | Có với `ok` | Văn bản kỳ vọng |
| `expected_article_paths` | Không | Điều/Khoản/Điểm kỳ vọng |
| `expected_chunk_ids` | Không | Khi cần khóa chính xác chunk |
| `filters` | Không | Filter search như `doc_id`, `topic`, `doc_role` |
| `tags` | Không | Nhóm lỗi/chủ đề |
| `notes` | Không | Ghi chú nghiệp vụ |

---

## 5. Metric cần đo

### Location lookup

Metric bắt buộc:

| Metric | Mục tiêu |
|---|---:|
| Location parse accuracy | 100% trên case location hợp lệ |
| Location exact doc accuracy | 100% |
| Location article accuracy | 100% |
| Ambiguous handling accuracy | 100% |

Location-first là đường quyết định cho citation pháp lý nên phải nghiêm hơn BM25. Nếu query đã nêu rõ văn bản và Điều/Khoản/Điểm thì không nên chấp nhận sai.

### BM25 baseline

Metric bắt buộc:

| Metric | Mục tiêu phase 2.5 |
|---|---:|
| Recall@10 | >= 0.80 |
| Recall@5 | Theo dõi, chưa fail gate nếu gold còn nhỏ |
| MRR@10 | Theo dõi |
| Empty result rate | 0 trên case hợp lệ |
| Determinism | 100% |

Giai đoạn này không yêu cầu BM25 trả đúng top 1 cho mọi case. Mục tiêu là đảm bảo chunk/văn bản đúng xuất hiện trong top-k để phase 3 có nền so sánh.

### Metric theo nhóm

Report nên chia theo tag:

- `location`
- `bm25`
- `sanction`
- `penalty_points`
- `registration`
- `inspection`
- `road_infrastructure`
- `procedure`
- `definition`
- `ambiguous`

Nếu overall pass nhưng một nhóm fail nặng, vẫn phải ghi rõ trong report.

---

## 6. Milestone triển khai

### Milestone 1: Audit và chuẩn hóa gold set

Việc cần làm:

- Kiểm tra encoding UTF-8 của 3 file YAML mới.
- `location-parser-tests.yaml` chỉ chứa alias/location parsing.
- `retrieval-gold-set.yaml` dùng `question`, `expected_doc_ids`, `relevant_chunk_ids`, `supporting_text`, `category`, `difficulty`, `answerable`.
- `rag-answer-gold-set.yaml` dùng `expected_answer`, `required_facts`, `forbidden_claims`, `relevant_chunk_ids`, `category`, `difficulty`, `answerable`.
- Với retrieval/RAG answerable case, mọi `relevant_chunk_ids` phải tồn tại trong `corpus_v1_chunks.jsonl`.

Acceptance:

- Các dataset parse được bằng `PyYAML`.
- Không có case thiếu field bắt buộc theo schema từng dataset.
- Không có duplicate `id`.

### Milestone 2: Implement evaluator CLI

Việc cần làm:

- Tạo `chunking/eval.py`.
- Tách hàm `evaluate_location_case`.
- Tách hàm `evaluate_bm25_case`.
- Tính metric tổng và metric theo tag.
- Sinh JSON report.
- Sinh Markdown summary/failures.

Acceptance:

- Chạy được:

```powershell
py -3 -m traffic_corpus.chunking.eval --gold tests/fixtures/retrieval-gold-set.yaml --out-dir data/laws/eval
```

- Output đủ 3 file report.

### Milestone 3: Thêm test cho evaluator

Việc cần làm:

- Thêm `tests/test_retrieval_eval.py`.
- Test schema validation.
- Test duplicate id fail.
- Test location exact match.
- Test BM25 rank evaluation.
- Test exit code fail khi không đạt threshold.

Acceptance:

```powershell
py -3 -m pytest -q
```

pass toàn bộ.

### Milestone 4: Chạy baseline và phân tích failure

Việc cần làm:

- Build lại chunk/index.
- Chạy evaluator.
- Đọc `corpus_v1_retrieval_failures.md`.
- Phân loại failure theo taxonomy.

Acceptance:

- Có baseline metric đầu tiên.
- Có danh sách lỗi có thể hành động.
- Không sửa heuristic trước khi có failure report.

### Milestone 5: Cải thiện nhỏ, có kiểm chứng

Chỉ cải thiện các phần thuộc phase 2.5:

- Alias lookup.
- Tokenizer BM25 có dấu/không dấu.
- Synonym pháp lý nhỏ.
- Enriched text weighting.
- Stats/debug output.

Không làm trong milestone này:

- Vector DB.
- Embedding.
- LLM rerank.
- Chatbot.

Acceptance:

- Metric sau cải thiện không làm location giảm.
- Recall@10 BM25 đạt ngưỡng hoặc failure được giải thích rõ.

### Milestone 6: Chốt quality gate

Việc cần làm:

- Thêm command cuối vào tài liệu:

```powershell
py -3 -m pytest -q
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
py -3 -m traffic_corpus.chunking.eval --gold tests/fixtures/retrieval-gold-set.yaml --out-dir data/laws/eval --fail-under-recall-at-10 0.80
py -3 -m tools.docs.build_docs_html
```

Acceptance:

- Quality gate chạy được trên máy local.
- Report HTML/Markdown đọc được.
- Phase 3 chỉ bắt đầu sau khi baseline được ghi nhận.

---

## 7. Test plan

### Unit tests

- Gold schema hợp lệ.
- Duplicate `id` bị reject.
- Mode không hợp lệ bị reject.
- Location case `ok` đúng doc/article.
- Location case `ambiguous` đúng status.
- BM25 case đúng khi expected doc nằm trong top-k.
- BM25 filter theo `doc_id`.
- Metric deterministic khi chạy lại.

### Integration tests

- Build chunks từ `_pilot`.
- Chạy evaluator trên gold set thật.
- Kiểm tra output report tồn tại.
- Kiểm tra JSON report có đủ metric.

### Regression tests

- Mỗi lần đổi tokenizer/alias/chunker phải chạy:

```powershell
py -3 -m pytest -q
py -3 -m traffic_corpus.chunking.eval --gold tests/fixtures/retrieval-gold-set.yaml --out-dir data/laws/eval
```

Nếu metric giảm, phải ghi rõ nguyên nhân trong report hoặc revert thay đổi.

---

## 8. Acceptance criteria phase 2.5

Phase 2.5 được xem là hoàn tất khi:

1. Có `chunking.eval` CLI.
2. Có 3 dataset riêng: location parser, retrieval gold, RAG answer gold.
3. Location parser cases không bị tính là RAG quality.
4. Retrieval answerable cases dùng exact `relevant_chunk_ids`, không pass bằng document-level matching.
5. BM25 Recall@10 >= 0.80 trên retrieval gold set.
6. Có report JSON và Markdown trong `data/laws/eval/`.
7. Test suite pass.
8. Tài liệu HTML được rebuild và có link từ `docs/generated/html/index.html`.
9. Các nhược điểm còn tồn tại được ghi vào failure report, không bị che giấu.

---

## 9. Ranh giới trước phase 3

Phase 3 chỉ nên bắt đầu khi phase 2.5 trả lời được các câu hỏi:

- BM25 baseline đang mạnh/yếu ở nhóm nào?
- Location lookup đã đủ chắc chưa?
- Query không dấu ảnh hưởng bao nhiêu?
- Những lỗi nào là do OCR/chunking, lỗi nào là do ranking?
- Khi thêm vector search, metric nào phải cải thiện?

Nếu chưa có câu trả lời, thêm vector DB sẽ chỉ làm hệ thống phức tạp hơn nhưng chưa chắc tốt hơn.

---

## 10. Kết quả triển khai hiện tại

Phase 2.5 đã được triển khai trong phạm vi zero-dependency:

- Có CLI `chunking.eval`.
- Gold data đã tách thành 3 dataset:
  - `tests/fixtures/location-parser-tests.yaml`: 12 parser-only cases.
  - `tests/fixtures/retrieval-gold-set.yaml`: 16 realistic retrieval cases có exact `relevant_chunk_ids`.
  - `tests/fixtures/rag-answer-gold-set.yaml`: 11 answer gold cases, gồm cả answerable và unanswerable.
- Có report JSON/Markdown trong `data/laws/eval/`.
- BM25 đã hỗ trợ token có dấu và không dấu bằng normalization nội bộ.
- Lookup đã mở rộng alias pháp lý như `NĐ 168`, `ND 168`, `168/2024`, `TT79`, `Thông tư số 79`.
- `enriched_text` đã tăng metadata pháp lý gồm `doc_id`, `official_symbol`, `title`, `heading_chain`, `article_path`, `topics`, `doc_role`.

Kết quả quality gate gần nhất:

| Metric | Giá trị |
|---|---:|
| Retrieval cases | 16 |
| Passed | 13 |
| Overall accuracy | 0.812 |
| BM25 Recall@10 | 0.812 |
| BM25 MRR@10 | 0.625 |
| Empty result rate | 0.000 |
| Failed thresholds | 0 |

Report chính:

```text
data/laws/eval/corpus_v1_retrieval_report.json
data/laws/eval/corpus_v1_retrieval_summary.md
data/laws/eval/corpus_v1_retrieval_failures.md
```

Lưu ý kỹ thuật: retrieval gold set mới không còn chấp nhận document-level matching. Case answerable phải retrieve đúng exact `relevant_chunk_ids`. Vì vậy metric 0.812 phản ánh chất lượng retrieval thật hơn so với con số 1.000 trước đây. Ba failure hiện tại tập trung ở nhóm `traffic_rules` và `road_infrastructure`, chủ yếu là đúng văn bản nhưng sai exact chunk.

## 11. Nhược điểm còn lại sau phase 2.5

Các điểm cần giữ rõ trước khi sang phase 3:

- Retrieval gold set 16 case và RAG answer gold set 11 case vẫn còn nhỏ so với phạm vi pháp luật giao thông thực tế.
- BM25 vẫn là keyword baseline; câu hỏi dài, diễn đạt vòng hoặc dùng từ đồng nghĩa xa vẫn có thể fail.
- MRR@10 hiện là 0.625; exact chunk retrieval vẫn yếu ở một số câu traffic rules/road infrastructure.
- `table_blocks` trong stats vẫn là 0, cần audit riêng nếu sau này khai thác bảng/phụ lục.
- Một số OCR noise trong chunk `ND-168-2024` vẫn tồn tại; phase 2.5 chỉ đo và khoanh lỗi, chưa sửa tay Markdown ingest.
- Location lookup vẫn cố ý trả `ambiguous` khi thiếu doc hint; chatbot phase sau phải biết hỏi lại hoặc yêu cầu người dùng chọn văn bản.

Hướng cải thiện tiếp:

- Bổ sung 20-40 gold case từ câu hỏi thật.
- Tách nhóm gold riêng cho mức phạt, trừ điểm, đăng ký xe và kiểm định.
- Thêm exact chunk expectation cho các case quan trọng.
- Dùng report phase 2.5 làm baseline để so sánh phase 3 hybrid/vector retrieval.

---

## 12. Lệnh kiểm chứng dự kiến

Sau khi implement phase 2.5:

```powershell
py -3 -m pytest -q
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
py -3 -m traffic_corpus.chunking.eval --gold tests/fixtures/retrieval-gold-set.yaml --out-dir data/laws/eval --fail-under-recall-at-10 0.80
py -3 -m tools.docs.build_docs_html
```

Report chính:

```text
data/laws/eval/corpus_v1_retrieval_report.json
data/laws/eval/corpus_v1_retrieval_summary.md
data/laws/eval/corpus_v1_retrieval_failures.md
```
