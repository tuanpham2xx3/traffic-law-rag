# Thiết kế Sealed Holdout v2 cho RAG pháp luật giao thông

Ngày thiết kế: 2026-09-18  
Trạng thái: chờ chủ dự án duyệt trước khi lập implementation plan  
Phạm vi: corpus v2 và candidate retrieval/answer hiện tại trên nhánh `corpus/clean-v2`

## 1. Mục tiêu

Tạo một bộ đánh giá cuối độc lập, chưa từng được dùng để sửa parser, corpus, retriever, evidence packing hoặc prompt. Bộ này dùng để quyết định candidate hiện tại có đủ điều kiện chuyển từ `DEV READY` sang demo candidate hay không.

Holdout v2 không nhằm tạo một con số đẹp. Nó phải:

- có câu hỏi mới, không trùng hoặc gần trùng Gold 150;
- không dùng lại chunk hoặc nhóm Điều/Khoản đã dùng trong Gold 150 và sealed holdout v1;
- có đáp án và citation kiểm chứng được từ corpus đã khóa;
- bao phủ cả câu trả lời được và câu thiếu dữ kiện;
- được khóa checksum cùng protocol trước khi chạy;
- chỉ được chạy chính thức một lần với candidate đã đăng ký trước.

## 2. Trạng thái đầu vào

### Candidate được đánh giá

- Corpus: `data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl`.
- Retrieval candidate: `hybrid_bm25_full_e5_base_structural_anchor_structural_children_rrf`.
- Dense model: `intfloat/multilingual-e5-base`, dùng vector cache đã có.
- Top-k retrieval: 10.
- Answer evidence budget: tối đa 18 chunks, 1.200 ký tự mỗi chunk.
- Answer model: `ag/gemini-3-flash` qua local 9Router, temperature 0.
- Với câu thiếu dữ kiện: phải nêu biến còn thiếu và trả lời các nhánh/ngoại lệ có căn cứ thay vì từ chối trống.

### Dữ liệu phải coi là đã quan sát

- Toàn bộ 150 case trong `gold_scale_150`.
- Toàn bộ case và source group trong `sealed_holdout_v1`.
- Các Gold/eval cũ khác nếu citation hoặc câu hỏi của chúng xuất hiện trong registry contamination.
- Mọi câu hỏi đã được dùng trong dev benchmark, retry hoặc failure analysis.

`sealed_holdout_v1` chỉ còn là bằng chứng lịch sử. Không chạy lại nó để quyết định promotion cho candidate hiện tại.

## 3. Kích thước và phân bố

Holdout v2 gồm 60 case, theo blueprint:

| Loại câu hỏi | Số lượng | Mục đích |
| --- | ---: | --- |
| `direct` | 16 | Tra cứu một quy tắc rõ ràng |
| `penalty_vehicle_specific` | 14 | Mức phạt có phương tiện/chủ thể cụ thể |
| `exhaustive_list` | 10 | Liệt kê đầy đủ điều kiện hoặc trường hợp |
| `cross_reference` | 8 | Theo dẫn chiếu giữa khoản/điều |
| `amendment_effective` | 6 | Sửa đổi, bổ sung, bãi bỏ và hiệu lực |
| `insufficient_context` | 6 | Thiếu đúng một biến có thể làm đổi kết luận |

Tỷ lệ này giữ nguyên blueprint 30 câu hiện có ở hệ số 2. Sáu case `insufficient_context` phải có ít nhất hai nhánh được nguồn hỗ trợ và ghi rõ `clarification_fields`.

## 4. Kiến trúc artifact

Thư mục dự kiến:

```text
data/laws/workspace_v2/eval/sealed_holdout_v2/
├── candidate/
│   ├── provisional.yaml
│   ├── generation-run.json
│   ├── audit-pass-1.jsonl
│   ├── audit-pass-2.jsonl
│   └── review.html
├── frozen/
│   ├── holdout.yaml
│   ├── manifest.json
│   ├── contamination-report.json
│   └── protocol.json
└── official-run/
    ├── retrieval/
    ├── answer/
    ├── decision.json
    └── summary.md
```

Chỉ `frozen/holdout.yaml` được phép làm input cho official run. `candidate/` phục vụ tạo và review trước khi đóng băng; không được dùng để chấm candidate.

## 5. Sinh case bằng 9Router

Sử dụng Gemini Pro qua 9Router cho bước offline. Generator phải:

1. đọc corpus chunk đã khóa;
2. loại các chunk ID, document/article/clause source group nằm trong contamination registry;
3. chọn nguồn với seed cố định;
4. trải case qua nhiều văn bản trước khi lấy case thứ hai trong cùng văn bản;
5. chỉ cung cấp evidence package cục bộ cho model;
6. cấm model dùng web hoặc trí nhớ ngoài evidence;
7. yêu cầu từng fact map vào citation có trong package;
8. loại case có dẫn chiếu nhưng package không chứa đủ đích dẫn chiếu;
9. loại câu hỏi dùng cách gọi mơ hồ như “Nghị định này” khi không nêu số hiệu;
10. lưu model ID, seed, usage, rejected cases và lý do loại.

Generator được phép gọi lại để bù quota khi case bị loại, nhưng mọi lần gọi đều diễn ra trước khi freeze.

## 6. Chống contamination và leakage

Registry contamination hợp nhất tối thiểu:

- normalized question của Gold 150 và holdout v1;
- expected citation chunk ID;
- source group ở cấp `doc_id | article | clause`;
- primary chunk ID của các case dev đã sinh nhưng bị loại hoặc đã dùng để retry;
- các evidence-profile target đã được hard-code trong runtime;
- case ID và câu hỏi từng xuất hiện trong artifact benchmark đã commit.

Candidate holdout bị loại nếu gặp một trong các điều kiện:

- trùng exact question sau normalize;
- Jaccard token của câu hỏi từ 0,82 trở lên với câu đã quan sát;
- dùng chung expected citation chunk;
- dùng chung source group Điều/Khoản;
- citation không tồn tại trong corpus;
- chạm evidence-profile target;
- thiếu PDF/source page để kiểm chứng.

`contamination-report.json` phải ghi số lượng bị loại theo từng nguyên nhân, nhưng không đưa nội dung holdout đã freeze vào log ngoài thư mục sealed.

## 7. Audit và review trước freeze

### Pass 1: kiểm tra tính đúng nguồn

Gemini Pro kiểm tra độc lập:

- câu hỏi có khớp loại phương tiện/chủ thể không;
- expected answer có thêm thông tin ngoài evidence không;
- mỗi required fact có citation trực tiếp không;
- có bỏ sót ngoại lệ, dẫn chiếu hoặc nhánh mức phạt không;
- amendment case có phân biệt văn bản gốc và văn bản sửa đổi không.

### Pass 2: kiểm tra phạm vi và khả năng chấm

Một lượt Gemini Pro độc lập khác kiểm tra:

- câu hỏi và expected answer có cùng phạm vi;
- `answerable` có đúng không;
- insufficient-context case có thật sự thiếu biến quyết định không;
- facts có tách đủ nhỏ để chấm coverage;
- citation set không rộng quá mức cần thiết.

Hai pass không được nhận verdict của nhau. Case chỉ tự động qua khi cả hai cùng `pass`. Case có bất đồng, risk hoặc sửa nội dung được đưa vào `review.html`.

### Human review

Chủ dự án review các case bị flag và một mẫu ngẫu nhiên tối thiểu 20% số case cùng-pass. Mọi chỉnh sửa diễn ra trước freeze và làm chạy lại contamination + structural validation. Manifest ghi số case đã review thủ công và ID của chúng.

Nếu chưa hoàn thành human review tối thiểu này, artifact chỉ được gọi là `AI-audited holdout candidate`, không được gọi là sealed holdout dùng cho promotion.

## 8. Freeze và preregistration

Freeze chỉ được thực hiện khi:

- đủ đúng 60 case và đúng quota;
- structural validation pass;
- contamination report có zero overlap;
- hai pass audit hoàn tất;
- human review tối thiểu hoàn tất;
- tất cả citation mở được đúng PDF/trang;
- chưa có official-run nào trong thư mục.

`manifest.json` ghi:

- SHA-256 của holdout, corpus, generator, validator và protocol;
- commit hash tại lúc freeze;
- model/seed dùng để sinh và audit;
- số case theo loại và answerable;
- kết quả contamination;
- thông tin human review;
- timestamp freeze;
- `official_run_count: 0`.

`protocol.json` đăng ký trước:

- candidate variant và mọi tham số;
- top-k và evidence budget;
- model answer;
- metrics;
- ngưỡng pass/fail;
- quy tắc không retry riêng từng case trong official run;
- cách xử lý lỗi hạ tầng toàn cục.

Sau freeze, mọi thay đổi vào `holdout.yaml`, `manifest.json` hoặc `protocol.json` làm mất trạng thái sealed và buộc tạo version mới.

## 9. Official run một lần

Runner phải fail-closed nếu:

- checksum không khớp;
- git commit/candidate config không khớp protocol;
- thư mục official-run đã có decision;
- số lần chạy trong manifest khác 0;
- 9Router/model không đúng đăng ký;
- corpus hoặc vector cache fingerprint thay đổi.

Luồng chạy:

1. xác minh manifest và protocol;
2. chạy retrieval toàn bộ 60 case;
3. chạy answer toàn bộ 60 case, không targeted retry;
4. tính metric tổng và metric theo nhóm;
5. ghi decision trước khi xuất failure chi tiết;
6. tăng `official_run_count` bằng một receipt riêng, không sửa holdout;
7. chỉ sau decision mới cho phép tạo failure package phục vụ nghiên cứu vòng sau.

Nếu lỗi hạ tầng làm mất nhiều request, toàn run được đánh dấu `invalid_infrastructure_run`; không tính pass/fail và chỉ được chạy lại khi có biên bản nguyên nhân. Không được dùng nhãn này cho lỗi chất lượng model.

## 10. Metrics và ngưỡng preregister

### Retrieval

- Any relevant chunk@10: tối thiểu 95%.
- Mean relevant-chunk recall@10: tối thiểu 85%.
- Supporting-document recall@10: tối thiểu 95%.
- Không nhóm câu hỏi nào có any-recall thấp hơn 80%.

`All relevant chunks@10` vẫn được báo cáo nhưng không làm hard gate vì exhaustive case có thể có hơn 10 citation.

### Answer và citation

- Citation faithfulness: tối thiểu 98%.
- Expected-citation hit: tối thiểu 95%.
- Mean required-fact coverage: tối thiểu 90%.
- Insufficient-context acknowledgement: tối thiểu 90%.
- Forbidden/unsupported decisive claim: 0 case.

### Hiệu năng

- Retrieval P95 local: không quá 500 ms trên máy benchmark được ghi cấu hình.
- Answer P95 qua 9Router: không quá 20 giây.
- API error rate: không quá 5%; vượt mức này làm run vô hiệu vì hạ tầng thay vì tự động fail chất lượng.

Candidate chỉ pass promotion khi đạt toàn bộ hard gate. Không dùng trung bình chung để che một nhóm câu hỏi thất bại.

## 11. Kết quả và quyết định

Decision có một trong bốn trạng thái:

- `PASS_DEMO_CANDIDATE`: đạt mọi hard gate;
- `FAIL_QUALITY`: không đạt ít nhất một quality gate;
- `INVALID_INFRASTRUCTURE_RUN`: lỗi hạ tầng vượt ngưỡng;
- `INVALID_PROTOCOL`: checksum/config/run-count không hợp lệ.

Nếu `FAIL_QUALITY`, candidate không được sửa rồi chạy lại trên cùng holdout v2. Failure package được chuyển thành dữ liệu nghiên cứu cho vòng candidate tiếp theo và promotion sau đó cần holdout v3 mới.

`PASS_DEMO_CANDIDATE` chỉ có nghĩa đủ điều kiện demo có kiểm soát trên VPS 2C/2GB/40GB. Nó không đồng nghĩa tư vấn pháp lý production-ready.

## 12. Kiểm thử cần có trước khi dùng

- Unit test registry thu đủ chunk/source group/câu hỏi đã quan sát.
- Unit test exact/near-duplicate/source-group overlap đều bị loại.
- Unit test generator không thể chọn evidence-profile target.
- Unit test audit disagreement luôn chuyển sang human review.
- Unit test freeze từ chối thiếu quota hoặc thiếu review.
- Unit test checksum thay đổi làm official runner fail.
- Unit test official runner từ chối run lần hai.
- Unit test infrastructure-invalid khác quality-fail.
- Integration dry-run bằng fixture giả, không mở holdout thật.
- `git diff --check`, test suite liên quan và `graphify update .` trước commit implementation.

## 13. Ngoài phạm vi

- Không đổi parser, chunking hoặc corpus trong công việc tạo holdout.
- Không tune BM25/E5/RRF/structural expansion bằng holdout v2.
- Không thay model answer sau freeze.
- Không dùng Gemini judge làm nguồn chân lý duy nhất.
- Không công bố 100% của dev set như kết quả holdout.
- Không deploy VPS trong cùng thay đổi này.

