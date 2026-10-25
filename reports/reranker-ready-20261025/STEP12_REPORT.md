# Nghiệm thu bước 1–2 — 2026-10-25

## Phạm vi và kết luận

Người dùng chốt chỉ audit và xuất thống kê/HTML; tạo validation/test mới để sau. Không train, không deploy. Đã hoàn thành kiểm tra cơ học và phân loại lỗi phát hiện; **chưa đạt nghiệm thu ngữ nghĩa toàn bộ 500 câu**. Gate `STOP_NOT_MET_500_SEMANTIC_ACCEPTANCE`, không admission train. Đây là Silver, không phải 100% chuyên gia xác nhận.

500 positive giữ nguyên để truy vết, hash `5ee13c566bf67d2a8df4ce9fea4f09ab7f6a55f043387bc8b4e4d3d14b78238f`. Nguồn 297 chunk thuộc 124 article families; không phải 500 nghiệp vụ độc lập và không phải % phủ toàn PDF. Có 250 natural language, 150 direct, 50 multi-intent, 50 noisy. Lexical cosine >=0.80 không có cặp nhưng vẫn phát hiện trùng nghĩa dưới ngưỡng.

## Kết quả nhãn

- 1.452 negative được nhận theo bộ kiểm hiện tại: 863 hard, 97 hard replacement, 5 hard Codex review, 480 easy, 7 manual easy replacement. 452 câu có 3 negative, 48 câu có 2. 7 câu chưa có hard negative; danh sách trong step12-summary.json.
- 189 candidate không nhận negative: 72 full, 31 partial, 11 uncertain, 72 thiếu verdict, 3 none bị lọc vì lý do thừa nhận thiếu context. Full chỉ là positive candidate chờ kiểm chứng, không tự nhập positive.
- Codex trực tiếp đối chiếu 19 cặp, nhận 12 negative; ghi rõ reviewer, không giả kết quả API. Còn lại giữ full/partial/uncertain.
- 9 câu quarantine: 0105, 0133, 0134, 0303, 0316, 0318, 0319 vì fact mô tả chủ đề thay vì ghi đủ đáp án; 0093 trùng 0022 và 0490 trùng 0466. Có quote cụ thể không có nghĩa fact đã đủ cụ thể. Không thay fact rồi tái sử dụng verdict cũ âm thầm.
- `audited-draft.jsonl` có 491 dòng provisional, vẫn chưa train-ready. Đây không phải khẳng định chỉ còn đúng 9 lỗi: semantic review là targeted, chưa phải rà chuyên gia toàn bộ 500 đáp án.

## Lệnh và bằng chứng

1. `py -X utf8 -m tools.data.finalize_negative_review`: 19 cặp reviewer Codex, 12 nhận negative; raw codex-negative-adjudication.json.
2. `py -X utf8 -m tools.data.verify_reranker_negatives`: 500/500 min2, 1.452 negative; negative-summary.json. Tổng nhánh negative 136 request, 6 provider failures, usage có ghi nhận 1.211.787 prompt +187.137 completion =1.398.924 token. Usage của request thất bại có thể thiếu; không gọi là tổng tuyệt đối nhà cung cấp.
3. `py -X utf8 -m tools.data.audit_refilled_500`: PASS cơ học nguồn/quote/token/Gold/source caps/lexical dedup; positive-integrity.json.
4. `py -X utf8 -m tools.data.audit_verified_negatives`: PASS, 0 lỗi; kiểm corpus/positive hash, nguồn train, passage, token packet, verdict raw và cặp trùng; negative-integrity.json.
5. `py -X utf8 -m tools.data.report_reranker_step12`: step12-summary.json, manifest hash, HTML, quarantine và draft provisional.
6. `py -X utf8 -m unittest tests.test_verified_negatives tests.test_reranker_dataset_repair tests.test_synthetic_pilot_validation tests.test_synthetic_pilot_v2 tests.test_synthetic_500`: 39/39 PASS. Đây là test validator, không phải 39 câu Gold hay chứng nhận 500 đáp án đúng.

## Xem và bước tiếp theo

Mở `step12-review.html`: tìm QUARANTINE hoặc ID, xem positive và tất cả candidate/verdict. `review.html` có link PDF theo metadata; chưa audit lại endpoint PDF trong lượt này. `negative-review.html` có kiểm cơ học. Full/partial/uncertain/missing được xuất riêng dạng JSON, không mất dữ liệu.

Hành động tiếp theo: sửa 7 fact từ quote nguồn, kiểm lại toàn bộ nhãn liên quan; loại/ghi weight cho 2 câu trùng ý trước khi train. Sau đó cần rà semantic rộng hơn và hard-negative coverage. Không sinh bù hoặc tạo validation/test trong phạm vi lượt này. Validation/test độc lập và baseline vẫn khóa train; live mới chỉ xác nhận tokenizer/passage config, chưa capture normalized query thực.

## Bài học lưu lại

Không gán non-designated chunk là negative: phần mở đầu có thể chứa đáp án. Không dùng min2 hay lexical dedup làm chứng nhận chất lượng ngữ nghĩa. Báo lỗi ngay khi phát hiện, giữ artifact gốc, phân biệt audit cơ học với nghiệm thu nội dung. Quy tắc lâu dài đã lưu AGENTS.md; báo cáo này là nguồn trạng thái hiện hành thay cho các summary cũ.
