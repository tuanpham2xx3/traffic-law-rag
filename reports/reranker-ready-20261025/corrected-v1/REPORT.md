# Bản sửa có truy vết — 2026-10-25

## Kết quả

Đạt `PASS_TARGETED_REPAIR` cho 7 fact đã bị nêu lỗi và 2 cặp query trùng; integrity PASS, 0 lỗi. Bản gốc 500 câu không đổi. Edition mới có **498 câu, 1.439 negative khác nội dung trong từng query, tối thiểu 2/câu**; 443 câu có 3 và 55 câu có 2. Không sinh bù câu, không train/deploy, không tạo validation/test.

7 fact: 0105 ghi miễn lần 1–2, từ lần 3 thu 50% Biểu 2 cùng ngày/trong giờ làm việc; 0133 ghi 50% Biểu 1 sau 01 ngày và trong 07 ngày, không tính nghỉ; 0134 ghi hạng tương ứng và CX sang C; 0303 ghi che đậy và thấp hơn thành thùng tối thiểu 10 cm; 0316 liệt kê đặc điểm và giữ điều kiện năm sản xuất đối với xe có niên hạn; 0318 giữ nguyên hiện trường, che đậy thi thể; 0319 giữ 1.000 m và ngoại lệ. Quote giữ nguyên từ passage, riêng 0134 mở rộng thêm dẫn chiếu thực có trong nguồn.

Codex đối chiếu 20 cặp từng được nhận negative liên quan 7 fact đã sửa; provenance mới tại fact-rejudgments.json. 1 cặp 0316 dẫn chiếu đúng quyết định tịch thu chưa đủ rõ được chuyển uncertain, không label=0. 8 cặp trùng nội dung trong từng query bị loại khỏi edition. Nhãn full/partial/unlabeled cũ cho 7 query chỉ có giá trị lịch sử theo fact cũ; không tự đưa sang edition.

Query 0093 trùng 0022 và 0490 trùng 0466 được loại; bản ghi, lý do và chunk alternate-positive chờ duyệt giữ ở removed-duplicates.json. Không âm thầm nhập alternate-positive.

## Bằng chứng

- `py -X utf8 -m tools.data.repair_step12_facts`: PASS_TARGETED_REPAIR; summary.json và draft.jsonl.
- `py -X utf8 -m tools.data.audit_corrected_facts`: PASS, 0 lỗi; integrity.json. Kiểm hash nguồn/corpus/tokenizer, fact revision, passage runtime/384 pair tokens, source train, verdict provenance, label, distinct negative content và bundle.
- `py -X utf8 -m unittest tests.test_verified_negatives tests.test_reranker_dataset_repair tests.test_synthetic_pilot_validation tests.test_synthetic_pilot_v2 tests.test_synthetic_500`: 39/39 PASS; test validator, không phải chấm chất lượng 498 đáp án.
- Kiểm HTML có 7 card sửa, số liệu498/min2 và train_ready=false. Review độc lập bằng subagent xác nhận điều kiện, ngoại lệ và 2 cặp trùng; các góp ý về quote/hash/manifest đã sửa trước audit cuối.

Mở review.html để xem 7 câu sửa và negative mới. Fact-changes.json cho before/after; negatives.jsonl có provenance; manifest.json khóa các đầu ra cố định. REPORT.md/integrity.json không vào manifest generator để tránh vòng hash khi chạy lại audit.

## Giới hạn và bước tiếp

Đây là **targeted repair Silver**, chưa chứng nhận đã rà ngữ nghĩa toàn bộ 498 câu. Chưa capture query chuẩn hóa live, chưa có evaluation độc lập được duyệt; **train_ready=false, train_admitted=0**. Theo yêu cầu, sinh validation/test để sau.

Bài học: sửa/tách fact phải đổi phiên bản và kiểm lại nhãn liên quan; không tái dùng chỉ số fact/verdict cũ. Đếm độ đa dạng negative theo nội dung, không chỉ chunk ID. Sau targeted repair, việc còn lại là audit ngữ nghĩa rộng hơn nếu cần, thiết kế evaluation độc lập và baseline trước Colab; không tự sinh hai paraphrase để quay về số 500.
