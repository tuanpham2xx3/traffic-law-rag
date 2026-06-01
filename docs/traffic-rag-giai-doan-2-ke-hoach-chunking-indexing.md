# Traffic-RAG — Giai đoạn 2: Chunking, location-first index và retrieval nền

Tài liệu này chốt kế hoạch giai đoạn tiếp theo sau khi pipeline ingest PDF → Markdown đã chạy được trên corpus v1 đã lược bớt. Mục tiêu của giai đoạn 2 là biến các file Markdown sạch trong `data/laws/preprocessed/_pilot/` thành tập chunk có metadata đủ tốt để tra cứu theo Điều/Khoản/Điểm, sau đó dựng baseline retrieval có thể đo được.

---

## 0. Trạng thái đầu vào hiện tại

Pipeline ingestion hiện đã có:

- 8 file Markdown trong `data/laws/preprocessed/_pilot/` đang là corpus v1 đã lược bớt.
- Run gần nhất: 8/8 file `ok`, tổng 509 trang, khoảng 1.084.632 ký tự.
- OCR fallback đã dùng cho `ND-165-2024`, `ND-168-2024`, `TT-65-2024-BCA`, `TT-79-2024-BCA`.
- Unit test ingestion hiện pass.

Điểm cần xử lý trước khi chunk/index:

- Ghi nhận **8 file PDF trong manifest hiện tại là đúng** vì corpus đã được lược bớt.
- Tên thư mục output vẫn là `_pilot` do lịch sử pipeline; về mặt kế hoạch, đây là tập v1 hiện hành để chunk/index.
- Vì vậy giai đoạn 2 bắt đầu bằng một bản **corpus contract** bám đúng 8 file này, tránh đưa lại các văn bản đã lược vào v1.

---

## 1. Mục tiêu giai đoạn 2

### Mục tiêu chính

Tạo được pipeline offline:

```text
preprocessed Markdown
  → structured chunks JSONL
  → location lookup index
  → BM25/sparse baseline
  → retrieval smoke tests
```

Khi hoàn tất, hệ thống phải làm được ba việc:

1. Tra đúng đoạn theo trích dẫn kiểu `Điều 13`, `khoản 4 Điều 13`, `điểm a khoản 4 Điều 13`, hoặc `Mục/Bảng/Phụ lục` nếu tài liệu không theo Điều.
2. Tìm top-k chunk bằng keyword/BM25 cho các câu hỏi phổ biến, chưa cần LLM.
3. Xuất metadata đủ để giai đoạn sau gắn citation và xây router/engine chuyên biệt.

### Không làm trong giai đoạn này

- Chưa build chatbot/agent hoàn chỉnh.
- Chưa gọi LLM để sinh câu trả lời.
- Chưa làm vector DB production nếu BM25/location-first chưa ổn.
- Chưa làm rule-based calculator chi tiết cho mức phạt; chỉ chuẩn bị metadata và chunk để calculator dùng ở giai đoạn sau.

---

## 2. Việc cần làm theo thứ tự

### 2.1. Đóng băng corpus contract v1

Tạo một file catalog chuẩn, ví dụ `data/laws/corpus_v1_catalog.yaml`, làm nguồn thật cho chunk/index:

- Mỗi entry có `doc_id`, `official_symbol`, `title`, `issuer`, `doc_role`, `topics[]`, `implements_laws[]`, `source_files[]`.
- Cho phép một `doc_id` có nhiều file PDF/Markdown như `LAW-TTATGTDB-2024__phan1`, `__phan2`.
- Xác nhận 8 file hiện tại là corpus v1 chính thức sau khi lược bớt; các văn bản đã bỏ chỉ quay lại khi mở rộng v2.

Khuyến nghị thực thi:

- Chọn **8 file PDF theo manifest hiện tại** làm v1 chính thức.
- Không bổ sung `TT-38`, `TT-51`, `TT-35`, `TT-73`, `TT-72` trong giai đoạn 2.
- Nếu sau này mở rộng, tạo manifest/catalog v2 riêng thay vì sửa ngầm corpus v1.

### 2.2. Thiết kế schema chunk JSONL

Mỗi dòng JSON là một chunk:

```json
{
  "chunk_id": "ND-168-2024::dieu_6::khoan_2::diem_a",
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

Quy ước:

- `chunk_id` ổn định, chỉ gồm ASCII, sinh từ `doc_id` + `article_path`.
- `text` giữ nội dung gốc sạch.
- `enriched_text` dùng cho retrieval, có prepend văn bản + điều khoản.
- `article_path` là object để lookup chính xác; không chỉ lưu string.
- Bảng Markdown phải nằm cùng chunk chứa caption gần nhất, không tách caption khỏi bảng.

### 2.3. Implement chunker offline

Thêm package hoặc module `chunking/`:

- Đọc Markdown có YAML front matter.
- Parse heading `# Chương`, `# Phần`, `## Điều`, `### Mục`.
- Nhận dạng khoản bằng pattern `1. ...`, `2. ...`.
- Nhận dạng điểm bằng pattern `a) ...`, `b) ...`, gồm cả chữ `đ)`.
- Giữ bảng Markdown và blockquote diễn giải bảng như một block nguyên tử.
- Nếu một Điều quá dài, split theo khoản; nếu khoản vẫn quá dài, split theo điểm; nếu vẫn dài thì split theo đoạn nhưng giữ `level = paragraph`.

Output:

- `data/laws/chunks/corpus_v1_chunks.jsonl`
- `data/laws/chunks/corpus_v1_lookup.json`
- `data/laws/chunks/corpus_v1_stats.json`

Stats tối thiểu:

- Số chunk theo `doc_id`.
- Số chunk theo `level`.
- Số heading/Điều parse được.
- Số chunk quá dài.
- Số chunk không có `article_path.article`.
- Số bảng được giữ trong chunk.

### 2.4. Location-first lookup

Tạo lookup index từ chunk JSONL:

- Key chuẩn: `doc_id|article`, `doc_id|article|clause`, `doc_id|article|clause|point`.
- Hỗ trợ alias `official_symbol` → `doc_id`.
- Parser query ban đầu chỉ cần regex deterministic:
  - `Điều 6 Nghị định 168`
  - `khoản 2 Điều 6`
  - `điểm a khoản 2 Điều 6`
  - `Điều 13 Thông tư 47`

Acceptance:

- Lookup trả đúng chunk hoặc danh sách chunk con.
- Nếu user chỉ hỏi `Điều 6`, trả toàn bộ chunk thuộc Điều 6 theo đúng thứ tự.
- Nếu hỏi thiếu doc hint, lookup trả `ambiguous` với danh sách candidate, không đoán.

### 2.5. BM25/sparse retrieval baseline

Làm baseline không cần vector DB trước:

- Tokenize đơn giản cho tiếng Việt: lowercase, bỏ punctuation nhẹ, giữ số/ký hiệu như `168`, `GPLX`, `NĐ`.
- Index trên `enriched_text`.
- Filter được theo `doc_id`, `doc_role`, `topics`.
- Dùng `rank_bm25` nếu chấp nhận thêm dependency; nếu muốn zero-dependency thì implement BM25 nhỏ trong repo.

Khuyến nghị:

- Giai đoạn này dùng **zero-dependency BM25** để giảm rủi ro setup.
- Vector embedding/Qdrant chuyển sang giai đoạn 3 sau khi chunk/location-first ổn.

### 2.6. Gold set nhỏ để kiểm thử retrieval

Tạo `tests/fixtures/gold_queries_v1.yaml` với 20 câu hỏi đầu:

- 5 câu penalty/points.
- 5 câu rules-of-road.
- 4 câu registry/plates.
- 4 câu inspection/procedures.
- 2 câu location-only.

Mỗi case có:

- `query`
- `expected_doc_ids[]`
- `expected_article_paths[]`
- `mode`: `location` hoặc `bm25`

Acceptance ban đầu:

- Location-first: pass 100% trên case location.
- BM25: Recall@10 đạt ít nhất 0.80 trên gold set nhỏ.
- Không yêu cầu generation/citation answer ở giai đoạn này.

---

## 3. Thứ tự milestone đề xuất

### Milestone 2A — Corpus contract và docs

Kết quả:

- Có catalog corpus v1 rõ ràng, bám đúng 8 file đã lược.
- Manifest và docs thống nhất 8 file PDF là v1 hiện hành.
- HTML docs được rebuild để đọc kế hoạch trong `docs/html/index.html`.

### Milestone 2B — Chunker + stats

Kết quả:

- Chạy được `py -3 -m chunking --input data/laws/preprocessed/_pilot --out data/laws/chunks/corpus_v1_chunks.jsonl`.
- Có `lookup.json` và `stats.json`.
- Test unit parser/chunker pass.

### Milestone 2C — Location-first retrieval

Kết quả:

- Có CLI smoke test: nhập location query → trả chunk đúng.
- Parser không đoán khi thiếu doc hint.

### Milestone 2D — BM25 baseline + gold set

Kết quả:

- Có CLI query BM25 top-k.
- Có gold set và test Recall@10.
- Có báo cáo ngắn trong docs về chất lượng retrieval hiện tại.

---

## 4. Rủi ro và cách xử lý

- **OCR noise làm sai heading/khoản/điểm:** thêm regex hậu xử lý có test; không sửa tay từng file Markdown nếu pattern có thể tổng quát.
- **Bảng bị tách khỏi caption:** chunker coi bảng là block nguyên tử và không split giữa caption/bảng/facts.
- **Corpus v1 không thống nhất:** bắt buộc milestone 2A trước khi gọi output là v1.
- **Markdown quá dài ở một Điều:** split theo khoản/điểm trước, chỉ split đoạn khi không còn cấu trúc nhỏ hơn.
- **Location query thiếu văn bản:** trả ambiguous thay vì dùng BM25 đoán.

---

## 5. Tiêu chí hoàn thành giai đoạn 2

Giai đoạn 2 được xem là xong khi:

- Có một corpus contract thống nhất và được docs/html phản ánh.
- Có file chunks JSONL, lookup index, stats cho pilot hoặc v1 chính thức.
- Location-first tra được Điều/Khoản/Điểm bằng CLI/test.
- BM25 baseline chạy được và có Recall@10 trên gold set nhỏ.
- Chưa cần LLM, chưa cần chatbot, nhưng dữ liệu đã sẵn sàng cho router + specialized engines ở giai đoạn 3.
