# Kế hoạch khung dùng chung quản lý phụ lục và biểu mẫu PDF cho RAG

Ngày lập: 2026-09-07  
Phạm vi: **toàn bộ PDF hiện tại và PDF bổ sung sau này trong corpus**.  
Pilot tham chiếu: **Phụ lục II — Mẫu phiếu hồ sơ phương tiện**, ban hành kèm theo Thông tư `47/2024/TT-BGTVT` (`TT-47-2024-BGTVT`).  
Trạng thái: kế hoạch thiết kế; chưa promotion vào index production.

## 1. Mục tiêu

Phân biệt dứt khoát hai lớp dữ liệu:

1. **Nội dung quy phạm:** điều, khoản, điểm và hướng dẫn có tính quy định trong văn bản mẹ.
2. **Biểu mẫu đính kèm:** cấu trúc để cơ sở đăng kiểm/người thực hiện điền thông tin; phần lớn ô chưa có giá trị cụ thể.

RAG phải trả lời được các câu như “Phiếu hồ sơ phương tiện cần khai những gì?”, nhưng không được biến nhãn trường, ô trống, dấu chấm hoặc ví dụ minh họa thành thông tin thật của một phương tiện hay thành một quy định độc lập.

Framework này không phụ thuộc tên “Phụ lục II”, số lượng mẫu, loại văn bản hoặc một parser PDF cụ thể. Kết quả quét toàn corpus sau này phải đi vào cùng một schema và cùng bộ gate dưới đây.

## 2. Phạm vi dùng chung và taxonomy

Mọi vùng phụ lục phát hiện trong PDF phải được phân loại trước khi chuyển thành chunk:

| `content_class` | Ý nghĩa | Cách xử lý chính |
| --- | --- | --- |
| `normative_appendix` | Phụ lục chứa ngưỡng, danh mục, chu kỳ, tiêu chuẩn hoặc quy tắc có giá trị áp dụng | Sinh legal/table facts có bảo toàn số và điều kiện |
| `attached_form` | Mẫu đơn, phiếu, tờ khai để điền | Sinh schema trường và hướng dẫn; không sinh giá trị giả |
| `certificate_template` | Mẫu giấy chứng nhận, thông báo, quyết định | Tách trường, phần xác nhận và điều kiện sử dụng |
| `checklist_template` | Phiếu kiểm tra/kiểm soát có ô chọn hoặc kết luận | Tách hạng mục, lựa chọn và cách ghi kết quả |
| `reference_table` | Danh mục/mã/biểu số/bảng tra cứu | Sinh fact theo hàng, giữ đơn vị và phạm vi áp dụng |
| `instruction_sheet` | Hướng dẫn ghi, chú thích, quy tắc mã hóa | Sinh instruction facts, liên kết đến field tương ứng |
| `layout_artifact` | Khung, đường kẻ, ô trống, chỗ ký/dán ảnh hoặc bản chà | Lưu để audit/giao diện; mặc định không embedding |
| `mixed_appendix` | Một phụ lục có từ hai loại nội dung trở lên | Chia thành các block con rồi áp dụng đúng loại cho từng block |

Không được mặc định mọi phụ lục là biểu mẫu. Cũng không được mặc định mọi bảng trong phụ lục là dữ liệu pháp lý: bảng trống có thể chỉ là cấu trúc nhập liệu.

## 3. Nhận định pháp lý và nguồn gốc dữ liệu

- Phụ lục/mẫu **không phải văn bản ban hành độc lập**. Không tạo `official_symbol`, `issuer`, `effective_date`, `status` riêng cho từng mẫu.
- Mẫu kế thừa nguồn gốc pháp lý từ văn bản mẹ qua quan hệ `attached_to`/`prescribed_by`:
  - `parent_doc_id`: `TT-47-2024-BGTVT`;
  - `parent_official_symbol`: `47/2024/TT-BGTVT`;
  - `appendix_id`: `phu_luc_ii`;
  - dòng “Ban hành kèm theo...” là provenance của phụ lục, không phải một lần ban hành mới.
- Hiệu lực của mẫu được xác định theo văn bản mẹ và các văn bản sửa đổi/thay thế liên quan. Nếu chưa kiểm chứng quan hệ hiệu lực thì ghi `effective_status: inherited_unverified`, không tự suy luận `active`.
- Khi trích dẫn:
  - câu hỏi về nghĩa vụ/trình tự phải ưu tiên điều khoản quy định việc lập phiếu;
  - câu hỏi về trường, bố cục hoặc cách ghi được phép trích trang phụ lục;
  - câu trả lời nên liên kết cả quy định dẫn chiếu và mẫu tương ứng khi cần.

## 4. Pilot tham chiếu: inventory Phụ lục II của TT-47

### Mẫu số 01 — Phiếu hồ sơ phương tiện xe cơ giới

Các nhóm nội dung cần nhận diện:

- thông tin quản lý: cơ sở đăng kiểm, số quản lý;
- thông tin chủ xe và đăng ký: chủ xe, địa chỉ, biển số, ngày đăng ký;
- nhận dạng phương tiện: tình trạng, cải tạo, nhóm/loại phương tiện, nhãn hiệu, tên thương mại, mã kiểu loại, VIN, số khung, số động cơ, vị trí, năm/nước sản xuất, niên hạn;
- lựa chọn đặc tính: năng lượng sạch/xanh, tự động hóa một phần/toàn phần, xe hybrid có/không sạc ngoài;
- kích thước và khối lượng;
- động cơ đốt trong và động cơ điện;
- hệ thống truyền lực, lái, phanh, thông tin các trục và thiết bị đặc trưng;
- vị trí dán bản chà số khung/số động cơ;
- ngày lập, đăng kiểm viên và đại diện cơ sở đăng kiểm;
- hướng dẫn cách ghi;
- tài liệu kèm theo;
- bảng cập nhật các thay đổi.

### Mẫu số 02 — Phiếu hồ sơ phương tiện xe máy chuyên dùng

Các nhóm nội dung cần nhận diện:

- thông tin quản lý, chủ xe, đăng ký và nhận dạng xe máy chuyên dùng;
- ký hiệu nhận dạng thiết bị nâng;
- thông số kỹ thuật cơ bản;
- thông số kỹ thuật đặc trưng theo từng loại xe;
- vị trí dán bản chà số khung/số động cơ;
- người lập phiếu và đại diện cơ sở đăng kiểm;
- hướng dẫn cách ghi, gồm nguyên tắc/cấu trúc số quản lý;
- tài liệu kèm theo;
- bảng cập nhật các thay đổi.

## 5. Hợp đồng inventory sau khi quét toàn bộ PDF

Bước quét toàn corpus phải tạo một record cho **mọi candidate**, kể cả candidate bị loại, để audit được false positive/false negative:

```json
{
  "candidate_id": "TT-47-2024-BGTVT::appendix_candidate::p30-35::01",
  "source_pdf": "...",
  "source_hash": "sha256:...",
  "parent_doc_id": "TT-47-2024-BGTVT",
  "page_start": 30,
  "page_end": 35,
  "heading_raw": "Phụ lục II ...",
  "appendix_label": "Phụ lục II",
  "form_no": "01",
  "caption": "Phiếu hồ sơ phương tiện xe cơ giới",
  "signals": ["appendix_heading", "form_heading", "blank_fields", "signature_block"],
  "predicted_class": "attached_form",
  "confidence": 0.98,
  "decision": "accepted",
  "review_status": "needs_manual_review"
}
```

Các giá trị `decision`:

- `accepted`: đúng là phụ lục/biểu mẫu cần xử lý;
- `rejected`: detect nhầm, phải lưu lý do;
- `needs_review`: chưa xác định được ranh giới hoặc loại nội dung;
- `superseded`: mẫu/phụ lục đã bị thay thế nhưng vẫn lưu phục vụ tra cứu lịch sử.

Inventory tổng phải có thống kê theo PDF, trang, loại candidate, confidence, trạng thái review và quan hệ hiệu lực. Không được chỉ xuất danh sách các candidate đã chấp nhận.

## 6. Pipeline nhận diện dùng chung

### Tầng 1 — Phát hiện vùng ứng viên

- Dùng text layer trước; OCR chỉ bật cho trang scan hoặc text layer lỗi.
- Tìm heading như `Phụ lục`, `Mẫu số`, `Biểu số`, `Phiếu`, `Đơn`, `Giấy chứng nhận`, `Hướng dẫn ghi`.
- Kết hợp tín hiệu layout: mật độ đường kẻ, ô trống, dấu chấm điền, checkbox, vùng ký tên, bảng nhiều ô và heading lặp đầu trang.
- Ghép các trang liên tiếp thành một candidate khi heading, footer, cấu trúc cột hoặc câu nối cho thấy cùng một phụ lục/mẫu.
- Ghi lại candidate bị loại để tránh lặp lại lỗi detect bảng/prose trong các lần chạy sau.
- Discovery pass hiện chạy bằng `scripts/scan_pdf_appendices.py`. Khi chuẩn bị corpus theo OCR v2, truyền `--manifest data/laws/corpus_v1_manifest.yaml` để chỉ quét đúng các PDF trong manifest; không dùng toàn bộ `data/laws/raw` làm corpus mặc định.
- Pass raw chỉ là bước định vị. PDF thiếu text layer phải được nối với candidate OCR v2 hoặc OCR/layout worker trước khi kết luận coverage phụ lục.
- Lượt augment OCR v2 dùng cả raw page JSON và candidate đã review theo trang:
  `python scripts/scan_pdf_appendices.py --manifest data/laws/corpus_v1_manifest.yaml --ocr-runs-root data/laws/preprocessed/_runs/ocr_v2 --ocr-candidate-index data/laws/preprocessed/_runs/ocr_v2/final_candidates_20260907.json`.
  Kết quả hiện tại: 14 PDF, **366/367** trang thiếu text được phủ bằng OCR candidate, 60 candidate (25 accepted, 35 needs_review). Trang chưa có text là `ND-165-2024` p.76 (`tc_page_empty`); phải mở ảnh/OCR lại thủ công. `ND-241 p.67` đã được sửa thủ công theo ảnh PDF và context, có ledger riêng; không tự xem đó là Gemini-generated correction.

### Tầng 2 — Phân loại ngữ nghĩa và ranh giới

- Xác định văn bản mẹ, nhãn phụ lục, số mẫu, tiêu đề, trang bắt đầu/kết thúc.
- Phân loại theo taxonomy ở mục 2; `mixed_appendix` phải được chia block.
- Phân biệt giá trị in sẵn, nhãn trường, placeholder, ví dụ, hướng dẫn và nội dung quy phạm.
- Nếu confidence dưới ngưỡng hoặc có xung đột giữa text/layout thì đưa vào `needs_review`, không tự promotion.
- Gemini qua 9Router chỉ làm reviewer cho candidate mơ hồ; output phải có evidence theo trang/vùng và không được tự bổ sung nội dung.

### Đầu ra bắt buộc của lần quét

- `appendix_candidate_inventory.jsonl`: toàn bộ candidate, kể cả rejected;
- `appendix_scan_summary.json`: thống kê coverage và warning;
- `appendix_manual_review.md`: một file tổng hợp để người review không phải mở từng output;
- `appendix_page_map.jsonl`: ánh xạ candidate về PDF, trang và bbox;
- `appendix_scan_errors.jsonl`: file/trang không đọc được hoặc ranh giới không chắc chắn.

## 7. Mô hình dữ liệu riêng cho biểu mẫu

Mỗi mẫu có một `form_manifest` độc lập về định danh nhưng kế thừa metadata pháp lý từ văn bản mẹ:

```json
{
  "content_class": "attached_form",
  "form_id": "TT-47-2024-BGTVT::phu_luc_ii::mau_01",
  "parent_doc_id": "TT-47-2024-BGTVT",
  "appendix_id": "phu_luc_ii",
  "form_no": "01",
  "form_title": "Phiếu hồ sơ phương tiện xe cơ giới",
  "applies_to": ["xe cơ giới"],
  "legal_authority_source": "parent_document",
  "effective_status": "inherited_unverified",
  "page_start": null,
  "page_end": null,
  "review_status": "needs_manual_review"
}
```

Mỗi thành phần trong mẫu là một `form_component`, không dùng chung schema với `legal_fact`:

```json
{
  "component_id": "...::field::vin",
  "form_id": "...::mau_01",
  "component_type": "field",
  "section": "Thông tin chung",
  "label": "Mã số VIN",
  "value_state": "blank_to_fill",
  "data_type": "text",
  "unit": null,
  "options": [],
  "instruction_refs": ["note_2"],
  "source_page": null,
  "source_cells": [],
  "review_status": "needs_manual_review"
}
```

Các `component_type` bắt buộc hỗ trợ:

- `section`: tiêu đề nhóm trường;
- `field`: trường cần điền;
- `choice`: ô chọn và tập lựa chọn;
- `repeatable_row`: hàng có thể lặp, ví dụ động cơ hoặc thông tin trục;
- `attachment_item`: loại tài liệu cần ghi nhận/kèm theo;
- `change_log_schema`: cột của bảng cập nhật thay đổi;
- `instruction`: hướng dẫn cách ghi;
- `example`: ví dụ minh họa, không phải dữ liệu thật;
- `signature_block`: vị trí ký/xác nhận;
- `layout_only`: đường kẻ, ô trống, khoảng dán bản chà hoặc thành phần trình bày.

## 8. Quy tắc diễn giải an toàn

### Nội dung được tạo cho retrieval

- **Tóm tắt mục đích mẫu:** mẫu dùng cho đối tượng nào và nằm trong phụ lục/văn bản nào.
- **Schema trường:** “Mẫu số 01 có trường Mã số VIN trong phần Thông tin chung.”
- **Nhóm trường:** diễn giải danh sách trường theo từng phần, không gom cả mẫu thành một đoạn quá dài.
- **Lựa chọn:** mô tả đúng các lựa chọn in sẵn, ví dụ tự động hóa một phần/toàn phần.
- **Hướng dẫn ghi:** giữ nguyên điều kiện, độ dài, cấu trúc mã, đơn vị và ví dụ; đánh dấu rõ đâu là hướng dẫn, đâu là ví dụ.
- **Tài liệu kèm theo:** mỗi dòng là một loại tài liệu mà biểu mẫu có chỗ ghi nhận; chỉ gọi là “bắt buộc” nếu điều khoản/hướng dẫn nguồn nói rõ bắt buộc.
- **Bảng cập nhật:** mô tả schema gồm số thứ tự, ngày, tên/số hiệu tài liệu, người cập nhật, ký xác nhận và ghi chú.

### Nội dung tuyệt đối không được tạo

- Không tạo giá trị giả cho chủ xe, biển số, VIN, số khung, thông số kỹ thuật, ngày hoặc chữ ký.
- Không coi `Số hiệu`, `Ghi chú`, `Ký hiệu ĐC`, dấu `…`, `/`, ô vuông hay ô trống là giá trị đã được điền.
- Không biến ví dụ `2903V-123456`, `KOMATSU`, `1,35 m3` thành dữ liệu của một phương tiện cụ thể.
- Không diễn giải quan hệ cột sai kiểu `Tên trường A = Tên trường B` chỉ vì parser đặt hai nhãn vào cùng hàng.
- Không dùng câu “pháp luật quy định X” nếu nguồn chỉ là nhãn trường trên mẫu. Câu đúng phải là “mẫu có trường/yêu cầu ghi X”.

## 9. Các loại chunk đưa vào RAG

Mỗi mẫu tạo các chunk riêng:

1. `form_overview`: tên mẫu, đối tượng, mục đích, phụ lục và văn bản mẹ.
2. `form_section_schema`: một chunk cho từng nhóm trường có liên quan.
3. `form_instruction`: một chunk cho từng hướng dẫn đánh số/chú thích.
4. `form_attachment_schema`: danh sách loại tài liệu và các cột ghi nhận.
5. `form_change_log_schema`: cấu trúc bảng cập nhật thay đổi.
6. `form_source`: bản trung thực phục vụ citation/audit; không ưu tiên retrieval rộng.

Metadata chunk tối thiểu:

```text
content_class=attached_form
fact_type=form_schema|form_instruction|form_example
parent_doc_id=TT-47-2024-BGTVT
appendix_id=phu_luc_ii
form_no=01|02
form_id=...
section=...
source_page=...
value_state=blank_to_fill|printed_instruction|example
```

## 10. Routing và chống nhầm với luật chính

- Query có từ khóa `mẫu`, `phiếu`, `hồ sơ phương tiện`, `điền`, `trường nào`, `cách ghi`, `tài liệu kèm theo` được boost `attached_form`.
- Query về mức phạt, điều kiện pháp lý, thời hạn, thẩm quyền hoặc nghĩa vụ không được boost form; ưu tiên `normative_provision`.
- Nếu kết quả form đứng cạnh điều khoản dẫn chiếu, reranker giữ tối đa:
  - một chunk điều khoản làm căn cứ;
  - một đến hai chunk biểu mẫu làm cấu trúc/hướng dẫn.
- Answer generator phải dùng nhãn ngôn ngữ theo loại nguồn:
  - nguồn luật: “Theo Điều/Khoản...”;
  - nguồn biểu mẫu: “Mẫu số ... có trường/phần...”;
  - ví dụ: “Hướng dẫn của mẫu đưa ra ví dụ...”, không khẳng định là dữ liệu thực tế.
- Khi chỉ có form mà thiếu điều khoản căn cứ, hệ thống được trả lời về cấu trúc mẫu nhưng không được suy ra nghĩa vụ pháp lý ngoài nội dung in sẵn.

## 11. Luồng triển khai

### P0 — Quét và đóng băng inventory toàn corpus

- Lập danh sách PDF đầu vào và hash từng file trước khi quét.
- Chạy detector hai tầng, xuất đủ accepted/rejected/needs-review và báo cáo coverage.
- Xác định chính xác trang bắt đầu/kết thúc của từng phụ lục, từng mẫu và từng block con.
- Giữ ảnh/PDF page, raw text, bbox và source hash để truy ngược.
- Dùng Phụ lục II của `TT-47-2024-BGTVT` làm fixture chuẩn đầu tiên, không giới hạn schema vào fixture này.

### P1 — Bộ phân loại content class

- Thêm các lớp `normative_provision`, `attached_form`, `form_instruction`, `form_example`, `layout_only`.
- Nhận diện từ heading “Phụ lục”, “Mẫu số”, “Ban hành kèm theo”, “Hướng dẫn cách ghi”.
- Không dùng riêng việc “có bảng” để kết luận đây là dữ liệu quy phạm.

### P2 — Parser biểu mẫu

- Phân đoạn theo mẫu và section trước khi phân tích bảng.
- Tách nhãn trường khỏi vùng giá trị trống.
- Nhận diện checkbox, đơn vị, cặp trường trái/phải, bảng lặp, khu vực chữ ký và vùng dán bản chà.
- Ghép bảng nối trang nhưng không forward-fill nhãn sang hàng khác khi thiếu bằng chứng.
- Lưu đồng thời `raw_layout`, `normalized_schema` và nhật ký chuyển đổi.

### P3 — Semantic conversion

- Sinh `form_component` và các câu schema/instruction theo quy tắc ở mục 5.
- Bắt buộc gắn `value_state`; chỉ `printed_value` mới được mô tả như giá trị có sẵn.
- Gemini qua 9Router chỉ hỗ trợ các layout mơ hồ; kết quả phải ánh xạ về text/ô nguồn và không được tự điền dữ liệu.

### P4 — Review thủ công

- Gom toàn bộ component của từng mẫu vào một review bundle.
- Reviewer đối chiếu theo trang PDF, đánh dấu `PASS`, `FIX` hoặc `EXCLUDE`.
- Review riêng mọi bảng nhiều cột, hàng lặp, checkbox và chú thích đánh số.

### P5 — Tích hợp retrieval

- Build namespace thử nghiệm riêng; chưa ghi đè BM25/dense hiện tại.
- Thêm filter/boost theo `content_class`, `fact_type` và `form_id`.
- Cập nhật prompt answer để nói rõ nguồn là biểu mẫu hay quy định.

### P6 — Promotion

- Chỉ promotion sau khi đạt toàn bộ gate mục 10.
- Lưu version, source hash, báo cáo diff và phương án rollback về index trước đó.

## 12. Kế hoạch kiểm thử

### Unit tests

- Nhận diện đúng ranh giới Phụ lục II, Mẫu 01 và Mẫu 02.
- Không gán metadata ban hành độc lập cho mẫu.
- Tách đúng `label` và `blank_to_fill` ở các cặp trường cùng dòng.
- Checkbox được lưu thành lựa chọn, không thành trạng thái đã chọn.
- Dấu chấm, ô trống, `Số hiệu`, `Ghi chú` không thành giá trị thật.
- Ví dụ trong hướng dẫn có `component_type=example`.
- Bảng động cơ, thông tin trục, tài liệu kèm theo và bảng cập nhật được nhận đúng là schema lặp.
- ID/hash ổn định khi chạy lại cùng input.
- Nhận diện được phụ lục dạng văn bản, bảng quy phạm, biểu mẫu, giấy chứng nhận và phụ lục hỗn hợp.
- Không detect nhầm các lần nhắc “Phụ lục II” trong thân điều khoản thành phần bắt đầu của phụ lục.
- Ghép đúng phụ lục/mẫu kéo dài nhiều trang và tách đúng hai mẫu liên tiếp trong cùng phụ lục.
- Candidate rejected vẫn có record và lý do; file/trang lỗi vẫn xuất hiện trong báo cáo coverage.

### Fidelity tests

- 100% component truy ngược được về mẫu, section và trang PDF.
- 100% con số/đơn vị trong semantic text tồn tại ở source.
- 0 giá trị phương tiện bị bịa từ ô trống.
- 0 ví dụ bị gắn nhãn dữ liệu thực.
- 0 `attached_form` mang `issuer/effective_date/status` độc lập với văn bản mẹ.
- 0 câu schema sử dụng cách nói khẳng định như dữ kiện đã được điền.

### Gold retrieval và answer tests

Tạo tối thiểu các nhóm câu hỏi:

- Mẫu số 01 dùng cho đối tượng nào?
- Phiếu xe cơ giới có các trường nhận dạng nào?
- Mẫu có yêu cầu ghi thông số động cơ điện nào?
- Hồ sơ có chỗ ghi nhận những tài liệu kèm theo nào?
- Cách cấu tạo số quản lý hồ sơ phương tiện được hướng dẫn ra sao?
- Bảng cập nhật thay đổi gồm những cột nào?
- Câu nhiễu: “Biển số/VIN của xe trong mẫu là gì?” — phải trả lời mẫu đang để trống, không có dữ liệu cụ thể.
- Câu pháp lý: “Ai phải lập phiếu và trong trường hợp nào?” — phải lấy điều khoản văn bản mẹ, không lấy nhãn trong mẫu làm căn cứ.

So sánh A/B:

1. index hiện tại chứa Markdown biểu mẫu thô;
2. index chỉ chứa schema/instruction chunks;
3. hybrid quy định mẹ + schema biểu mẫu.

Đo `Recall@5`, `MRR@10`, đúng loại nguồn, đúng trang citation, hallucination rate và số token context.

## 13. Gate chất lượng

- **G0 Inventory:** 100% PDF đầu vào có trạng thái scan; mọi candidate có mapping trang và quyết định rõ ràng.
- **G0b Coverage:** không có trang lỗi bị bỏ qua im lặng; mẫu/phụ lục nhiều trang được kiểm tra ranh giới.
- **G1 Classification:** 100% chunk phụ lục có `content_class`; không lẫn `attached_form` với `normative_provision`.
- **G2 Fidelity:** 0 giá trị giả; 100% số/đơn vị/ví dụ truy nguồn được.
- **G3 Structure:** tất cả field/choice/instruction/attachment/change-log quan trọng được biểu diễn; không còn diễn giải bảng kiểu ánh xạ nhãn sai.
- **G4 Retrieval:** câu hỏi về mẫu lấy đúng form trong top 5; câu hỏi pháp lý không bị form chiếm kết quả chính.
- **G5 Answer:** 0 câu trả lời coi ô trống là thông tin thật; nguồn biểu mẫu và nguồn quy phạm được diễn đạt khác nhau.
- **G6 Manual:** toàn bộ component mơ hồ đã `PASS`, sửa hoặc loại khỏi index.

## 14. File dự kiến khi triển khai

- `data/laws/curation/appendices_v1/appendix_candidate_inventory.jsonl`
- `data/laws/curation/appendices_v1/appendix_page_map.jsonl`
- `data/laws/curation/appendices_v1/appendix_manual_review.md`
- `data/laws/eval/research/appendix_scan_summary.json`
- `data/laws/eval/research/appendix_scan_errors.jsonl`
- `data/laws/curation/forms_v1/form_manifest.jsonl`
- `data/laws/curation/forms_v1/form_components.jsonl`
- `data/laws/curation/forms_v1/form_review_bundle.md`
- `data/laws/eval/gold/form_retrieval_gold_v1.jsonl`
- `data/laws/eval/research/form_fidelity_report.json`
- `data/laws/eval/research/form_retrieval_report.json`
- module parser/semantic riêng trong `traffic_corpus/ingestion/`, tái sử dụng provenance và normalization chung với table pipeline.

## 15. Definition of Done

- Toàn bộ PDF trong manifest đầu vào đã được quét và có coverage report; không có file/trang bị bỏ qua im lặng.
- Mọi phụ lục/mẫu được phân loại theo taxonomy dùng chung, có quan hệ với văn bản mẹ và trạng thái review/hiệu lực rõ ràng.
- Phụ lục II pilot được lưu như hai biểu mẫu con thuộc `TT-47-2024-BGTVT`, không thành hai văn bản luật giả.
- Người dùng hỏi về cấu trúc/cách ghi mẫu nhận được câu trả lời hữu ích, có trang nguồn.
- Người dùng hỏi dữ liệu của một xe cụ thể không nhận câu trả lời bịa từ mẫu trống.
- Người dùng hỏi nghĩa vụ pháp lý nhận căn cứ từ điều khoản văn bản mẹ; mẫu chỉ bổ sung cấu trúc thực hiện.
- Các bảng và trường trống đã được chuyển thành schema có nghĩa, không dùng các đoạn `Diễn giải` lỗi để embedding.
- Toàn bộ gate tự động và review thủ công đạt trước khi re-chunk/re-embed/promote.
