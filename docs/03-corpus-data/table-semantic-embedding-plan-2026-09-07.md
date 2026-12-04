# Kế hoạch chuyển 38 bảng hợp lệ thành dữ liệu ngữ nghĩa cho RAG

Ngày lập: 2026-09-07  
Trạng thái: đã chốt đầu vào, chưa promotion vào index production.

> **TODO trước lần re-chunk/re-embed kế tiếp:** dựng `embedding_text` theo từng hàng/đối tượng và metadata bảng; không embed raw Markdown table như vector duy nhất. Giữ Markdown chỉ cho review/citation, sau đó chạy A/B retrieval có nhóm câu hỏi số/range trước khi promotion.

## 1. Phạm vi đã khóa

- Đầu vào là đúng **38 vùng bảng đã xác nhận hợp lệ** trong `pdf_table_candidate_audit_20260907.jsonl`:
  - `LAW-DUONGBO-2024`: 2 vùng bảng, trang 67.
  - `TT-47-2024-BGTVT`: 36 vùng bảng.
- 148 candidate đã bị parser loại không được đưa trở lại luồng bảng.
- Một vùng bảng trên một trang chưa chắc là một bảng logic hoàn chỉnh. Các bảng nối trang phải được ghép bằng `logical_table_id` trước khi tạo facts.
- “Training embed” trong kế hoạch này nghĩa là tạo chunk có nghĩa rồi chạy embedding/index; không fine-tune Gemini hay model embedding.

Nguồn kiểm chứng:

- `data/laws/eval/research/pdf_table_candidate_audit_20260907.jsonl`
- `docs/03-corpus-data/pdf-table-manual-checklist-2026-09-07.md`
- PDF gốc là nguồn sự thật cuối cùng.

## 2. Quyết định biểu diễn

Mỗi bảng được giữ đồng thời ở hai lớp:

1. **Bản trung thực:** Markdown table đã chuẩn hóa, dùng để đối chiếu và trích dẫn.
2. **Bản ngữ nghĩa:** các câu fact ngắn theo từng hàng/đối tượng, dùng cho BM25, embedding và retrieval.

Không dùng một đoạn `> Diễn giải:` dài chứa toàn bộ bảng như hiện tại vì lặp header, dễ vượt chunk, làm loãng vector và khó truy đúng một hàng.

**Quy định bắt buộc trước khi embed:** không lấy raw Markdown table làm vector duy nhất. Markdown table (`table_source`) chỉ giữ cho review/citation; mỗi hàng phải có `embedding_text` dạng câu độc lập, có đầy đủ tên bảng/văn bản, chủ thể, giá trị và đơn vị. Các số hiệu/range cần giữ nguyên chuỗi nguồn và, khi cần tra cứu số, lưu thêm dạng chuẩn hóa có cấu trúc (ví dụ `51 đến 59` → `51, 52, ..., 59`) mà không thay đổi source cell.

Ví dụ:

```text
Bảng: Danh mục quy hoạch trong Luật Đường bộ 2024.
Mục 23: Quy hoạch kết cấu hạ tầng đường bộ được quy định tại Luật Đường bộ số 35/2024/QH15.
```

Với biểu mẫu chưa điền, chỉ mô tả cấu trúc, tuyệt đối không tạo giá trị giả:

```text
Biểu mẫu yêu cầu ghi: biển đăng ký, số động cơ, số khung, loại phương tiện và nhãn hiệu - số loại.
```

## 3. Hợp đồng dữ liệu đầu ra

Mỗi bảng logic có một record manifest và nhiều `semantic_fact`:

```json
{
  "table_id": "TT-47-2024-BGTVT::p43-44::t1",
  "doc_id": "TT-47-2024-BGTVT",
  "pages": [43, 44],
  "article_path": {"article": null, "clause": null, "point": null},
  "caption": "...",
  "table_type": "rule_matrix",
  "header": ["Loại phương tiện", "Chu kỳ đầu", "Chu kỳ định kỳ"],
  "source_bbox": [[...], [...]],
  "review_status": "verified",
  "source_hash": "sha256:..."
}
```

```json
{
  "fact_id": "TT-47-2024-BGTVT::p43-44::t1::r2.3",
  "table_id": "TT-47-2024-BGTVT::p43-44::t1",
  "row_key": "2.3",
  "fact_text": "...",
  "embedding_text": "Bảng ... Đối tượng ... có ... .",
  "source_cells": {"Loại phương tiện": "...", "Chu kỳ đầu": "12", "Chu kỳ định kỳ": "06"},
  "units": {"Chu kỳ đầu": "tháng", "Chu kỳ định kỳ": "tháng"},
  "page_start": 44,
  "page_end": 44,
  "confidence": 1.0,
  "review_status": "verified"
}
```

Các trường số, ngày, đơn vị, ký hiệu văn bản, điều/khoản/điểm phải giữ nguyên chuỗi nguồn. `fact_text` chỉ được diễn đạt lại quan hệ giữa các ô, không được bổ sung kiến thức ngoài bảng.

## 4. Luồng thực hiện

### P0 — Đóng băng inventory và nhận dạng bảng logic

- Chuyển 38 record accepted thành manifest có ID ổn định.
- Nhóm các vùng nối trang thành một bảng logic dựa trên caption, chữ ký header, thứ tự hàng và vị trí trang liên tiếp.
- Chốt loại bảng cho từng bảng logic:
  - danh mục/quy định;
  - ma trận điều kiện, chu kỳ hoặc ngưỡng;
  - thông số kỹ thuật;
  - checklist/kết quả kiểm định;
  - so sánh trước và sau cải tạo;
  - biểu mẫu/trường trống.
- Xuất ledger để duyệt; không sửa PDF hoặc candidate gốc.

### P1 — Chuẩn hóa cấu trúc bằng code xác định

- Chuẩn hóa số cột và hàng; bỏ header lặp ở trang tiếp theo.
- Ghép header nhiều tầng và forward-fill ô gộp chỉ khi có bằng chứng hình học/text rõ ràng.
- Giữ nguyên xuống dòng có nghĩa trong ô; chuẩn hóa khoảng trắng và escape Markdown.
- Gắn đơn vị từ header vào giá trị nhưng không thay đổi giá trị gốc.
- Với hàng tiếp nối, ghép vào hàng trước theo quy tắc cấu trúc; trường hợp mơ hồ gắn `REVIEW_REQUIRED`, không đoán.
- Lưu cả `raw_cells` và `normalized_cells` để diff được.

### P2 — Sinh facts theo loại bảng

- **Danh mục/quy định:** một fact cho mỗi mục, gồm tên mục và văn bản/cơ quan có thẩm quyền.
- **Ma trận điều kiện/chu kỳ/ngưỡng:** một fact cho mỗi đối tượng × điều kiện; nói rõ tên cột trong câu.
- **Thông số kỹ thuật:** một fact cho mỗi thông số có giá trị, luôn kèm đơn vị.
- **Checklist/kết quả:** một fact cho mỗi hạng mục và yêu cầu/kết luận tương ứng.
- **Trước/sau cải tạo:** một fact so sánh cho từng thông số; không kết luận tăng/giảm nếu một phía trống.
- **Biểu mẫu trống:** tạo một `form_schema_fact` mô tả các trường phải khai; bỏ các hàng chỉ có dấu chấm/ô trống khỏi embedding.
- Bảng rộng được tách theo hàng hoặc nhóm cột nhưng mỗi fact luôn lặp đủ chủ thể để đứng độc lập khi retrieval.

### P3 — Gemini 3.1 Pro qua 9Router, chỉ cho ca mơ hồ

- Code xử lý mặc định; Gemini chỉ nhận bảng/hàng có header gộp khó hiểu, hàng nối trang hoặc câu fact đọc không tự nhiên.
- Input gồm ảnh đúng trang, cells đã trích, caption và bối cảnh điều khoản; không gửi cả tài liệu nếu không cần.
- Output bắt buộc là JSON: `fact_text`, `cell_mapping`, `uncertain_cells`, `evidence`.
- Chỉ nhận kết quả nếu mọi số, đơn vị, ký hiệu và trích dẫn trong output ánh xạ được về `source_cells`.
- Cache request/response/hash qua 9Router để không gọi lại và để audit được.

### P4 — Tích hợp chunking và index

- Thay `table_to_facts()` dạng một block dài bằng bộ sinh fact có cấu trúc.
- Mỗi bảng có:
  - một chunk `table_source` chứa Markdown chuẩn hóa;
  - nhiều chunk `table_fact` ngắn;
  - tùy loại, một chunk `table_summary` không chứa dữ kiện mới.
- Thêm vào chunk metadata: `table_id`, `fact_id`, `row_key`, `table_type`, `source_cells`, `page_start`, `page_end`.
- `embedding_text` của fact gồm tên văn bản + vị trí điều khoản + caption + chủ thể + câu fact; không chứa cú pháp bảng `|`/`---` nếu không cần.
- `enriched_text` có thể giữ cả context bảng cho BM25, nhưng vector embedding phải ưu tiên `embedding_text` từng hàng.
- Với bảng mã số/range, giữ `source_codes` nguyên bản và thêm `normalized_codes` để exact/BM25 bắt được từng số; không dùng bản mở rộng để thay citation nguồn.
- BM25 và dense embedding cùng index `table_fact`; chỉ trả citation từ `table_source`/PDF page liên kết.
- Khử trùng lặp kết quả theo `table_id + row_key`; tránh source chunk và fact chunk chiếm hết top-k.
- Build vào namespace/version mới, không ghi đè index đang chạy.

## 5. Kế hoạch kiểm thử và chấm điểm

### Unit tests

- Header một tầng, nhiều tầng và header lặp khi nối trang.
- Ô gộp ngang/dọc, hàng nhiều dòng, ký tự `|`, dấu gạch và ô trống.
- Bảng trước/sau, bảng có đơn vị, bảng biểu mẫu trống.
- Không sinh fact giả từ dấu chấm hoặc placeholder.
- Không nhận lại các ví dụ prose từng bị detect nhầm là table.
- ID và hash ổn định khi chạy lại cùng input.

### Kiểm tra bảo toàn dữ liệu

- 38/38 vùng accepted có trong manifest; không lẫn 148 vùng rejected.
- 100% số, đơn vị, ngày, ký hiệu văn bản trong fact phải tồn tại trong ô nguồn.
- 100% fact truy ngược được tới `doc_id`, trang, bảng và hàng.
- Không còn một block `Diễn giải` dài lặp nguyên bảng.
- Không có fact trùng sau khi ghép bảng nối trang.
- Mọi ô có nội dung hoặc được dùng trong fact, hoặc có lý do loại rõ (`header`, `layout`, `blank_placeholder`, `duplicate_header`).

### Gold retrieval

- Tạo tối thiểu 2 câu hỏi cho mỗi bảng logic, phủ:
  - hỏi đúng một hàng;
  - hỏi có số/đơn vị;
  - hỏi so sánh hai cột;
  - hỏi trường cần điền của biểu mẫu;
  - câu hỏi nhiễu không có đáp án trong bảng.
- Chạy cùng bộ gold trên ba cấu hình:
  1. baseline Markdown hiện tại;
  2. chỉ `table_fact.embedding_text`;
  3. hybrid `table_source + table_fact.embedding_text`.
- Chấm `Recall@5`, `MRR@10`, đúng trang citation, answer support và số token context.
- Bắt buộc có nhóm câu hỏi số/range (ví dụ mã 53 thuộc địa phương nào) để phát hiện việc embedding làm mất thông tin số.

### Gate promotion

- **G0 Inventory:** đủ 38/38, phân nhóm nối trang đã review.
- **G1 Fidelity:** 100% số/đơn vị/ký hiệu được bảo toàn; 0 fact không có evidence.
- **G2 Structure:** 0 header lặp, 0 hàng trùng, 0 placeholder thành dữ kiện.
- **G3 Retrieval:** Recall@5 câu hỏi bảng không giảm so baseline; mục tiêu tăng ít nhất 10 điểm phần trăm ở câu hỏi theo hàng; citation đúng trang ≥ 95%.
- **G4 Answer:** 0 hallucination trên gold; mọi câu trả lời có thể đối chiếu source cells.
- **G5 Manual:** toàn bộ case `REVIEW_REQUIRED` được duyệt hoặc loại khỏi index.

Chỉ promotion khi tất cả gate bắt buộc đạt. Nếu hybrid không tốt hơn baseline thì giữ index cũ và dùng báo cáo failure để sửa converter.

## 6. File dự kiến khi triển khai

- Module: `traffic_corpus/ingestion/table_semantics.py`
- Script build: `scripts/build_table_semantic_facts.py`
- Manifest: `data/laws/curation/tables_v1/table_manifest.jsonl`
- Facts: `data/laws/curation/tables_v1/table_facts.jsonl`
- Gold questions: `data/laws/eval/gold/table_retrieval_gold_v1.jsonl`
- Báo cáo fidelity: `data/laws/eval/research/table_semantic_fidelity_report.json`
- Báo cáo retrieval: `data/laws/eval/research/table_semantic_retrieval_report.json`

## 7. Thứ tự triển khai

1. Làm pilot 2 bảng `LAW-DUONGBO-2024` trang 67 để khóa schema và câu fact.
2. Làm nhóm dễ: biểu mẫu 2 cột và danh mục có header rõ.
3. Làm bảng kỹ thuật/ma trận 4–6 cột.
4. Ghép và xử lý các bảng nối trang.
5. Chạy toàn bộ test fidelity, sau đó mới re-chunk/re-embed.
6. Chạy A/B retrieval, duyệt thủ công failure và promotion index mới.

## 8. Definition of Done

- Có manifest đầy đủ cho 38 vùng bảng và danh sách bảng logic sau ghép trang.
- Có bản Markdown trung thực và facts ngữ nghĩa kiểm chứng được cho mọi bảng được index.
- Không có bảng nào chỉ được embed dưới dạng một block Markdown; mọi bảng pass phải có `embedding_text` theo hàng/đối tượng và metadata truy ngược được.
- Toàn bộ test unit, fidelity và gold retrieval đạt gate.
- Index mới có version/rollback rõ ràng; index cũ không bị ghi đè.
- Có danh sách cuối gồm: bảng pass tự động, bảng đã duyệt thủ công, bảng bị loại và lý do.
