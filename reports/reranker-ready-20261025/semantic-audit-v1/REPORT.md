# Audit toàn bộ bộ train Silver — 2026-10-25

## Kết luận và điểm dừng

**PASS_AUDIT_COMPLETE** cho phạm vi đã duyệt: audit toàn bộ bộ hiện có, xử lý/loại ca chưa chắc, xuất bản khóa và dừng trước sinh thêm. Không có nghĩa tất cả498 câu đúng, không phải chứng nhận pháp lý hiện hành, không phải train-ready. **Không sinh câu mới, không tạo validation/test, không train và không deploy.**

| Kết quả | Số lượng |
|---|---:|
| Query đầu vào corrected-v1 |498|
| Query có review/disposition |498|
| Query giữ ở frozen-draft.jsonl |378|
| Negative giữ ở frozen-negatives.jsonl |1.098|
| Query có3 negative |342|
| Query có2 negative |36|
| Quarantine chỉ vì trùng nghĩa |106|
| Quarantine chính vì positive/context |12|
| Quarantine chính vì thiếu2 negative hợp lệ |2|

Tổng quarantine120; nhóm lý do chính không chồng lặp. Danh sách lý do đầy đủ có thể chồng lặp, ví dụ một câu vừa thiếu context vừa trùng. Phần lớn số giảm là loại paraphrase, không phải120 câu đều sai luật. Giữ280 positive source chunks và123/124 article families của bộ đầu vào; độ phủ này không được diễn giải thành % toàn bộ PDF hoặc số intent độc lập tuyệt đối. Còn3 query không có hard negative:0022,0265,0466; min2 vẫn đạt bằng negative dễ đã kiểm chứng.

## Đã làm

1. Khóa input bằng hash. Gemini qua9router kiểm498 query và mọi negative đã chọn, đúng phần passage model thấy với pair384 tokens. Kiểm fact thực sự trả lời câu hỏi, điều kiện, chủ thể, ngoại lệ, số/đơn vị/phủ định; missing verdict không mặc định pass.
2. Phát hiện các fact chỉ ghi tên chủ đề; sửa19 query bằng chính quote visible, không thay query/nguồn. Rejudge riêng toàn bộ positive/negative của19 query:18 positive đạt;0138 vẫn thiếu nội dung khoản được dẫn chiếu nên quarantine.0497 được phục hồi đủ căn cứ khoản4 Điều20, Điều35–37 Luật Đường bộ và Nghị định này từ đoạn nguồn thực có.
3. Đối soát trùng nghĩa trong122 article families có nhiều câu.100 nhóm có kết quả Gemini,22 nhóm/130 câu được Codex đọc và ghi verdict riêng khi provider không ổn định. Rà thêm67 cross-family lexical neighbors (cosine>=0.50): Codex xác nhận18 cặp trùng, giữ49 cặp khác phương tiện/biểu giá/mốc thời gian/intent/phạm vi. Các đề xuất được ghi quyết định rõ ràng, không xóa chỉ vì giống chữ.
4. Codex kiểm lại cặp0271/0371: query và nguồn giống nhau, các danh từ rút gọn được nguồn định nghĩa bao gồm danh sách chi tiết; nhận duplicate. Các cặp khác như định nghĩa/in lại so với giá dịch vụ, tại cơ sở so với ngoài cơ sở, đa ý so với tập con được giữ riêng.
5. Giải component duplicate để chỉ giữ một đại diện tốt nhất theo positive pass, đủ negative và thứ tự ổn định. Không tạo vòng keep/remove hoặc bỏ sót member khi có quan hệ bắc cầu.
6. Xuất dispositions, quarantine, draft, negative, raw/hashes, HTML có link PDF trang nguồn theo metadata. Chưa kiểm HTTP endpoint PDF trong lượt này.

## Kiểm chứng và lệnh

- `py -X utf8 -m tools.data.full_semantic_audit`: cuối cùng coverage PASS498/498 và122/122; summary.json. Lượt cuối chỉ tổng hợp cache/manual đã xác minh, không giả chúng là API mới.
- `py -X utf8 -m tools.data.prepare_semantic_repairs`:19 constrained fact corrections,0 câu mới.
- `py -X utf8 -m tools.data.review_semantic_repairs`:19/19 rejudged,18 positive pass.
- `py -X utf8 -m tools.data.integrate_manual_dedup`:22 manual groups +67 cross pairs. Reviewer Codex, raw loại manual,0 API request; không có ok/model Gemini giả.
- `py -X utf8 -m tools.data.freeze_semantic_audit`: PASS_AUDIT_COMPLETE; frozen-summary.json.
- `py -X utf8 -m tools.data.audit_frozen_semantics`: PASS,0 lỗi; integrity.json. Kiểm hash input/output/raw, unique partition498, fact revision, query, source text/token, raw verdict/model, nhãn và mỗi query>=2 negative khác nội dung; không có negative thừa không được tham chiếu.
- `py -X utf8 -m unittest tests.test_full_semantic_audit tests.test_verified_negatives tests.test_reranker_dataset_repair tests.test_synthetic_pilot_validation tests.test_synthetic_pilot_v2 tests.test_synthetic_500`: **46/46 PASS**. Đây là test validator, không phải retrieval/answer benchmark46 case.
- HTML có đúng498 card và lọc ID/accepted_silver/quarantine; nguồn, positive, facts và packet negative đều xem được.
- Reviewer cuối đối chiếu partition, source và fact revision của toàn1.098 negative. Phát hiện raw Codex cross chưa vào manifest; thêm regression guard: audit FAIL với unlocked_raw_reference trước sửa, sau thêm hash raw thì PASS0lỗi. Không còn blocker source/fact/provenance được reviewer nêu.

## Provider và token

121 request API mới của nhánh audit,14 request lỗi có cache; usage được trả về **1.343.885 input +268.484 output =1.612.369 token**. Request timeout có thể vẫn chạy upstream và không trả usage về client; đây không phải tổng billing/quota tuyệt đối. Không đo được tổng token Codex từ các file này, không bịa con số.

Client150s hết hạn trong khi router log ghi upstream393s; có tài khoản429 RESOURCE_EXHAUSTED nhưng tài khoản khác vẫn trả kết quả. Batch dedup6→2 không giải quyết triệt để. Đã dừng vòng lặp đó, Codex hoàn tất review bổ sung;19 repair được Gemini kiểm lại với timeout600s và hoàn tất. Không thay setting tài khoản/quota. stop.json lưu checkpoint STOP_PROVIDER trước recovery; frozen-summary.json/integrity.json mới là trạng thái cuối.

## Giới hạn và hành động tiếp theo đã khóa

Nhãn **source-relative Silver**: lỗi tương quan giữa các lượt cùng model vẫn có thể còn; Codex cũng không thay thế chuyên gia pháp lý. Semantic dedup theo family và67 lexical neighbors chưa chứng minh exhaustive toàn cặp. Một số query chỉ có easy negative; xem queries_without_hard_negative trong frozen-summary.json. Các candidate full/partial lịch sử không tự nhập làm positive mới. Dataset này dành reranker query–passage, không phải chứng nhận mọi câu trả lời tư vấn hoàn chỉnh hoặc pháp luật hiện hành.

**Dừng ở đây theo người dùng.** Nhánh sau mới thiết kế bộ validation/test độc lập, nguồn/intent cần mở rộng, bổ sung hard negative có kiểm chứng và sinh thêm nếu cần; rồi mới baseline/Colab. Không sinh hai paraphrase để quay lại số500. Runtime query chuẩn hóa live vẫn cần capture/đối chiếu trước train-ready.

Bài học đã lưu AGENTS.md: quote đúng không đủ nếu fact chỉ là tên chủ đề; passage phải chứa đủ căn cứ về chủ thể/điều kiện; sửa fact bắt buộc rejudge và xuất đúng fact revision; khác chunk ID không chứng minh khác nội dung; timeout client không chứng minh mọi provider đã hết quota; manual reviewer phải có provenance thật.
