# Chốt đủ 500 positive candidates đã sửa

Phạm vi nghiệm thu của lượt "sinh đủ": 500 query–positive theo hợp đồng reranker local. **PASS**. Chưa phải bộ train-ready.

- Input: giữ 444 cặp từ bước repair; sinh bù 56. Audit toàn tập sau đó thay thêm 3 câu sát ngưỡng (TF-IDF thay đổi khi fit toàn tập); bản gốc và raw response vẫn giữ.
- Count: 500 ID duy nhất, 500 quote/fact packet qua kiểm tra runtime passage + tokenizer pair tối đa 384 token.
- Không có cặp câu cosine TF-IDF ký tự 3–5 >=0,80 trên phép đo toàn tập cuối. Đây là screen lexical, không bảo đảm không còn tương đương ngữ nghĩa dưới ngưỡng.
- 297 chunk nguồn, 124 family; cap 3 câu/chunk, 8 câu/family. Không tuyên bố 500 ý pháp lý độc lập.
- 250 natural_language, 150 direct, 50 multi_intent, 50 noisy. Phân loại này qua judge, chưa phải review ngôn ngữ học độc lập.
- Đổi phân bổ chủ đề khi nhóm nguồn cũ không đủ nội dung mới: sanctions 76; registration 58; inspection 73; traffic_rules 108; road_infrastructure 131; fees 31; license_points 23. Không giữ quota cũ bằng câu lặp. Các file quota-reallocation.json và final-dedup-replacements.json ghi những thay đổi gần nhất; lịch sử state/response và git giữ nguồn thay thế.
- Không trùng câu chuẩn hóa/family với Gold inventory đã kiểm. Không coi đây là bằng chứng không còn mọi loại leakage lịch sử.
- Input SHA256: 5ee13c566bf67d2a8df4ce9fea4f09ab7f6a55f043387bc8b4e4d3d14b78238f.

## Artifact

- positive_candidates.jsonl: bộ 500 đã sửa, có passage thực, facts/quote, token audit, provenance và train_admitted=false.
- positive-integrity.json: audit toàn tập, token hash, cap, count, độ phủ và trạng thái PASS.
- review.html: xem/tìm 500 câu và mở PDF theo trang nguồn; liên kết kế thừa mapping cùng snapshot, chưa probe lại mạng.
- refill-state.json và author/judge response: lịch sử phần nhận/từ chối; không xóa các lần fail.

## Kiểm chứng

`py -m tools.data.audit_refilled_500`: PASS, 500, errors=[], near_pairs_ge_080=[].

`py -m unittest tests.test_reranker_dataset_repair tests.test_synthetic_pilot_validation tests.test_synthetic_pilot_v2 tests.test_synthetic_500`: 33 regression tests.

Lệnh sinh: `py -m tools.data.refill_reranker_500`; nhánh hoàn thiện nguồn mới `--complete`; dọn cặp sát ngưỡng `--dedup-clean`. Cache response tồn tại được dùng lại; không chạy lệnh sinh để chỉ đọc báo cáo.

## Giới hạn và việc sau

Không train, chưa có negative labels và chưa có validation/test mới. Query vẫn là câu standalone, không giả là query/claim được BE live chuẩn hóa. Live contract chưa verified: tài khoản Daytona hiện tại không chứa BE pháp luật; đã read-only kiểm tra, không sửa sandbox khác.

Tổng plan train-ready còn khóa bởi capture BE đúng môi trường, positive/negative verification và validation/test độc lập. Hoàn thành số 500 positive không mở khóa train tự động và không chứng minh mọi câu đúng pháp lý 100%.
