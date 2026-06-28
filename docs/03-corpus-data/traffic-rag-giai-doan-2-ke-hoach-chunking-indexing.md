# Traffic-RAG — Giai đoạn 2: Chunking, location-first index và retrieval nền

Tài liệu này là kế hoạch triển khai cụ thể cho giai đoạn 2 sau khi pipeline ingest PDF → Markdown đã chạy được trên corpus v1 đã lược bớt. Đầu vào của giai đoạn này là các file Markdown sạch trong `data/laws/preprocessed/_pilot/`.

Lưu ý: `_pilot` là tên thư mục lịch sử của pipeline ingestion. Trong kế hoạch này, nội dung bên trong `_pilot` được xem là **corpus v1 hiện hành** gồm 8 file PDF theo manifest hiện tại; không bổ sung lại các tài liệu đã bị lược.

---

## 0. Trạng thái đầu vào hiện tại

Pipeline ingestion hiện đã có:

- 8 file Markdown trong `data/laws/preprocessed/_pilot/`.
- Run gần nhất: 8/8 file `ok`, tổng 509 trang, khoảng 1.084.632 ký tự.
- OCR fallback đã dùng cho `ND-165-2024`, `ND-168-2024`, `TT-65-2024-BCA`, `TT-79-2024-BCA`.
- Unit test ingestion hiện pass.

Corpus v1 chính thức cho giai đoạn này:

| # | `doc_id` | File Markdown đầu vào |
|---|----------|------------------------|
| 1 | `LAW-TTATGTDB-2024` | `LAW-TTATGTDB-2024/LAW-TTATGTDB-2024__phan1.md` |
| 2 | `LAW-TTATGTDB-2024` | `LAW-TTATGTDB-2024/LAW-TTATGTDB-2024__phan2.md` |
| 3 | `LAW-DUONGBO-2024` | `LAW-DUONGBO-2024/LAW-DUONGBO-2024.md` |
| 4 | `ND-165-2024` | `ND-165-2024/ND-165-2024.md` |
| 5 | `ND-168-2024` | `ND-168-2024/ND-168-2024.md` |
| 6 | `TT-47-2024-BGTVT` | `TT-47-2024-BGTVT/TT-47-2024-BGTVT.md` |
| 7 | `TT-65-2024-BCA` | `TT-65-2024-BCA/TT-65-2024-BCA.md` |
| 8 | `TT-79-2024-BCA` | `TT-79-2024-BCA/TT-79-2024-BCA.md` |

---

## 1. Mục tiêu và phạm vi

### Mục tiêu chính

Tạo pipeline offline:

```text
preprocessed Markdown
  -> structured chunks JSONL
  -> location lookup index
  -> BM25/sparse baseline
  -> retrieval smoke tests
```

Khi hoàn tất, hệ thống phải làm được:

1. Tra đúng đoạn theo trích dẫn kiểu `Điều 13`, `khoản 4 Điều 13`, `điểm a khoản 4 Điều 13`, hoặc `Mục/Bảng/Phụ lục`.
2. Tìm top-k chunk bằng keyword/BM25 cho câu hỏi phổ biến, chưa cần LLM.
3. Xuất metadata đủ để giai đoạn sau gắn citation, citation sanitation, router và specialized engines.

### Ngoài phạm vi giai đoạn 2

- Không build chatbot/agent hoàn chỉnh.
- Không gọi LLM để sinh câu trả lời.
- Không làm vector DB/Qdrant production.
- Không làm rule-based calculator chi tiết cho mức phạt.
- Không sửa tay Markdown đã ingest; mọi fix OCR/heading phải đi qua regex/code và test.

---

## 2. Yêu cầu triển khai

### Runtime và dependency

- Python 3.11+.
- Tiếp tục dùng `PyYAML` đã có trong `pyproject.toml`.
- Không thêm dependency mới cho BM25; implement BM25 nhỏ bằng standard library.
- Không cần Tesseract/OCR trong giai đoạn này vì input là Markdown đã ingest.

### Nguyên tắc kỹ thuật

- Offline, deterministic, idempotent: chạy lại cùng input phải sinh cùng `chunk_id` và cùng output chính.
- Không mutate input Markdown.
- Không silently drop nội dung: nếu không parse được heading/article thì vẫn sinh chunk fallback và ghi warning trong stats.
- Bảng Markdown, caption `**Bảng N**`, và blockquote `> Diễn giải...` phải là block nguyên tử, không bị tách rời.
- Output generated nên đặt dưới `data/laws/chunks/` để dễ xoá/rebuild.

---

## 3. Thiết kế implementation

### Package và CLI

Tạo package `chunking/`:

```text
chunking/
├── __init__.py
├── __main__.py          # CLI build chunks/index/stats
├── parser.py            # Markdown/front matter/block parser
├── splitter.py          # Điều/Khoản/Điểm chunking
├── schema.py            # dataclass + JSON serialization
├── lookup.py            # location-first query parser/index lookup
├── bm25.py              # zero-dependency BM25
└── search.py            # CLI search BM25
```

CLI build chính:

```powershell
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
```

Output cố định:

- `data/laws/chunks/corpus_v1_chunks.jsonl`
- `data/laws/chunks/corpus_v1_lookup.json`
- `data/laws/chunks/corpus_v1_bm25.json`
- `data/laws/chunks/corpus_v1_stats.json`

CLI hỗ trợ kiểm tra:

```powershell
py -3 -m traffic_corpus.chunking.lookup --query "Điều 6 Nghị định 168"
py -3 -m traffic_corpus.chunking.search --query "đăng ký xe lần đầu" --top-k 10
```

### Data flow

1. Discover toàn bộ `*.md` trong input, bỏ qua thư mục không phải Markdown.
2. Parse YAML front matter để lấy `doc_id`, `official_symbol`, `title`, `issuer`, `status`, `source_pdf`, `warnings`.
3. Parse body thành block:
   - heading: `# Chương`, `# Phần`, `## Điều`, `### Mục`
   - paragraph
   - markdown table block
   - blockquote facts
   - code/fenced block nếu có
4. Split theo cấu trúc pháp luật.
5. Sinh chunk JSONL + lookup index + BM25 index + stats.

---

## 4. Schema chunk JSONL

Mỗi dòng JSON là một chunk:

```json
{
  "chunk_id": "ND-168-2024::dieu_6::khoan_2::diem_a::0001",
  "doc_id": "ND-168-2024",
  "official_symbol": "168/2024/NĐ-CP",
  "title": "Decree 168 administrative sanctions TTATGTDB points GPLX",
  "source_md": "data/laws/preprocessed/_pilot/ND-168-2024/ND-168-2024.md",
  "article_path": {
    "chapter": "Chương II",
    "section": null,
    "article": "Điều 6",
    "clause": "2",
    "point": "a",
    "table": null,
    "appendix": null
  },
  "level": "point",
  "heading_chain": ["Chương II ...", "Điều 6. ..."],
  "topics": ["penalty_points"],
  "implements_laws": ["LAW-TTATGTDB-2024"],
  "text": "...",
  "enriched_text": "Văn bản: 168/2024/NĐ-CP | Điều 6 ...\n...",
  "content_hash": "sha256:..."
}
```

Quy ước bắt buộc:

- `chunk_id` ASCII ổn định, sinh từ `doc_id + article_path + ordinal`.
- `article_path` là object chuẩn hóa; không chỉ lưu string.
- `text` giữ nội dung gốc sạch.
- `enriched_text` prepend metadata tối thiểu: `Văn bản: <official_symbol> | <article_path/title>`.
- `content_hash` dùng SHA-256 trên `doc_id + article_path + text`.
- `topics` và `implements_laws` lấy từ catalog nếu có; nếu chưa có catalog thì suy từ `doc_id` bằng mapping hard-coded nhỏ cho v1.

`level` cho phép:

- `article`
- `clause`
- `point`
- `section_or_paragraph`
- `table`

---

## 5. Logic chunking

### Parsing cấu trúc

Regex tối thiểu:

- Chương/Phần: `^#\s+(Chương|Phần)\s+`
- Điều: `^##\s+Điều\s+(\d+)\.`
- Mục: `^###\s+Mục\s+(\d+)`
- Khoản: `^\d+[\.\)]\s+`
- Điểm: `^[a-zđ]\)\s+`
- Caption bảng: `^\*\*(Bảng|Phụ lục|Biểu|Hình)\s+`
- Table row: dòng bắt đầu bằng `|`
- Facts block: dòng bắt đầu bằng `> `

### Split strategy

Ưu tiên split:

1. Điều.
2. Khoản nếu Điều quá dài hoặc có nhiều khoản rõ ràng.
3. Điểm nếu Khoản quá dài hoặc có nhiều điểm rõ ràng.
4. Đoạn fallback nếu không còn cấu trúc nhỏ hơn.

Ngưỡng đề xuất:

- Điều tối đa khoảng 900 từ trước khi split theo khoản.
- Khoản tối đa khoảng 500 từ trước khi split theo điểm.
- Fallback paragraph tối đa khoảng 350 từ.

Các ngưỡng này là cấu hình module-level, không hard-code rải rác.

### Bảng và block nguyên tử

Chunker phải gom các block liên tiếp sau thành một đơn vị:

```markdown
**Bảng 1**
| ... |
| --- |
| ... |

> Diễn giải Bảng 1: ...
```

Không split giữa caption, bảng và facts dù vượt ngưỡng. Nếu block bảng quá dài, vẫn giữ nguyên và ghi warning `large_table_block`.

---

## 6. Location-first lookup

### Lookup index

`corpus_v1_lookup.json` gồm:

- `aliases`: map alias văn bản về `doc_id`.
- `locations`: map key location về danh sách `chunk_id`.
- `chunks_by_id`: metadata ngắn để CLI hiển thị.

Key chuẩn:

- `doc_id|article`
- `doc_id|article|clause`
- `doc_id|article|clause|point`

Ví dụ:

```text
ND-168-2024|6
ND-168-2024|6|2
ND-168-2024|6|2|a
```

### Alias số hiệu văn bản

Alias tối thiểu:

- `168/2024/NĐ-CP` -> `ND-168-2024`
- `Nghị định 168` -> `ND-168-2024`
- `165/2024/NĐ-CP` -> `ND-165-2024`
- `Thông tư 47` / `TT 47` -> `TT-47-2024-BGTVT`
- `Thông tư 65` / `TT 65` -> `TT-65-2024-BCA`
- `Thông tư 79` / `TT 79` -> `TT-79-2024-BCA`
- `Luật TTATGTĐB` -> `LAW-TTATGTDB-2024`
- `Luật Đường bộ` -> `LAW-DUONGBO-2024`

### Query behavior

- Query đủ doc hint: lookup theo key chuẩn và trả chunk đúng hoặc chunk con đúng thứ tự.
- Query chỉ có `Điều 6` mà nhiều văn bản có Điều 6: trả `ambiguous`, kèm candidate `doc_id`, không đoán.
- Query parse fail: trả `parse_failed`, không fallback BM25 trong CLI lookup.

---

## 7. BM25 baseline

### Tokenizer

Tokenizer zero-dependency:

- Lowercase Unicode.
- Giữ chữ, số, dấu tiếng Việt.
- Giữ cụm pháp lý như `gplx`, `nđ`, `tt`, `bca`, `bgtvt`, `nd-168-2024`.
- Bỏ punctuation thông thường.

### BM25 index

`corpus_v1_bm25.json` lưu:

- `doc_count`
- `avgdl`
- `documents`: list `{chunk_id, doc_id, topics, doc_role, length}`
- `idf`
- `tf`

Search:

- Query trên `enriched_text`.
- Hỗ trợ `--top-k`.
- Hỗ trợ filter `--doc-id`, `--topic`, `--doc-role` nếu metadata có.
- Kết quả deterministic.

### Ranh giới giai đoạn

Vector embedding/Qdrant để giai đoạn 3. Giai đoạn 2 chỉ cần BM25 đủ để có baseline đo được và debug chunk quality.

---

## 8. Test plan

### Unit tests parser/chunker

Tạo `tests/test_chunking_unit.py`:

- Parse đúng `Chương`, `Điều`, `Khoản`, `Điểm`.
- Parse được điểm `đ)`.
- Không tách bảng khỏi caption và facts.
- Sinh `chunk_id` ổn định qua nhiều lần chạy.
- Chunk rỗng hoặc thiếu article không crash, có warning trong stats.

### Unit tests location lookup

Tạo `tests/test_chunking_lookup.py`:

- `Điều 6 Nghị định 168` trả chunk thuộc `ND-168-2024`.
- `khoản 2 Điều 6 Nghị định 168` trả đúng khoản hoặc các chunk con của khoản.
- `điểm a khoản 2 Điều 6 Nghị định 168` trả đúng điểm nếu tồn tại.
- `Điều 6` khi nhiều văn bản có Điều 6 trả `ambiguous`.

### Unit tests BM25

Tạo `tests/test_chunking_bm25.py`:

- Query keyword trả top-k không rỗng.
- Filter `doc_id=TT-79-2024-BCA` chỉ trả chunk của `TT-79-2024-BCA`.
- Kết quả deterministic khi chạy lại cùng input.

### Gold set

Tạo các fixture đánh giá riêng thay vì gộp location parser và RAG quality vào một file:

```text
tests/fixtures/location-parser-tests.yaml
tests/fixtures/retrieval-gold-set.yaml
tests/fixtures/rag-answer-gold-set.yaml
```

`location-parser-tests.yaml` chỉ kiểm tra alias và Điều/Khoản/Điểm. `retrieval-gold-set.yaml` dùng câu hỏi tự nhiên và exact `relevant_chunk_ids`. `rag-answer-gold-set.yaml` dùng `expected_answer`, `required_facts`, `forbidden_claims` và có cả case không trả lời được.

Retrieval case answerable phải có:

- `id`
- `question`
- `expected_doc_ids`
- `relevant_chunk_ids`
- `supporting_text`
- `category`
- `difficulty`
- `answerable`

RAG answer case phải có thêm `expected_answer`, `required_facts`, `forbidden_claims`; case không trả lời được dùng `answerable: false` và không được bịa căn cứ pháp lý.

Acceptance ban đầu:

- Location-first: 100% case location pass.
- BM25: Recall@10 đạt tối thiểu 0.80 trên gold set nhỏ.

---

## 9. Debug checklist

- **Chunk count quá thấp:** kiểm tra heading `## Điều`, front matter, và regex heading.
- **Nhiều chunk không có article:** kiểm tra OCR/cleaning có làm mất `Điều N.` không.
- **Lookup sai văn bản:** kiểm tra alias `official_symbol -> doc_id` và duplicate số thông tư.
- **Lookup query thiếu văn bản nhưng vẫn trả một kết quả:** sửa để trả `ambiguous`, không đoán.
- **BM25 trả nhiễu:** kiểm tra `enriched_text`, tokenizer, stop punctuation và field filter.
- **OCR làm hỏng khoản/điểm:** thêm regex cleaning + unit test ở ingestion; không sửa tay Markdown output.
- **Bảng bị rời caption:** kiểm tra block grouping caption/table/facts trong parser.
- **Chunk ID đổi giữa hai lần chạy:** kiểm tra sort order input files và ordinal generation.

---

## 10. Milestones

### Milestone 2A — Corpus contract và docs

Kết quả:

- Có catalog corpus v1 rõ ràng, bám đúng 8 file đã lược.
- Manifest và docs thống nhất 8 file PDF là v1 hiện hành.
- HTML docs được rebuild để đọc kế hoạch trong `docs/generated/html/index.html`.

### Milestone 2B — Chunker + stats

Kết quả:

- Chạy được:

```powershell
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
```

- Có `corpus_v1_chunks.jsonl`, `corpus_v1_lookup.json`, `corpus_v1_bm25.json`, `corpus_v1_stats.json`.
- Unit test parser/chunker pass.

### Milestone 2C — Location-first retrieval

Kết quả:

- Chạy được:

```powershell
py -3 -m traffic_corpus.chunking.lookup --query "Điều 6 Nghị định 168"
```

- Parser không đoán khi thiếu doc hint.
- Location cases trong gold set pass 100%.

### Milestone 2D — BM25 baseline + gold set

Kết quả:

- Chạy được:

```powershell
py -3 -m traffic_corpus.chunking.search --query "cấp chứng nhận đăng ký xe" --top-k 10
```

- Có gold set và test Recall@10.
- Có báo cáo ngắn trong docs hoặc stats về chất lượng retrieval hiện tại.

---

## 11. Commands kiểm chứng cuối giai đoạn

```powershell
py -3 -m pytest -q
py -3 -m traffic_corpus.chunking --input data/laws/preprocessed/_pilot --out-dir data/laws/chunks
py -3 -m traffic_corpus.chunking.lookup --query "Điều 6 Nghị định 168"
py -3 -m traffic_corpus.chunking.search --query "cấp chứng nhận đăng ký xe" --top-k 10
py -3 -m tools.docs.build_docs_html
```

---

## 12. Acceptance criteria

Giai đoạn 2 được xem là hoàn thành khi:

- Markdown giai đoạn 2 mô tả đủ yêu cầu, artifact, CLI, schema, test, debug và milestone.
- HTML docs được rebuild và trang giai đoạn 2 đọc được từ `docs/generated/html/index.html`.
- Không còn nội dung nói corpus v1 cần nâng từ 8 lên 10.
- Có file chunks JSONL, lookup index, BM25 index và stats cho corpus v1.
- Location-first tra được Điều/Khoản/Điểm bằng CLI/test.
- BM25 baseline chạy được và có Recall@10 trên gold set nhỏ.
- Chưa cần chatbot, LLM, vector DB production hay rule-calculator chi tiết.
