# Gold expansion 150 + 60 (provisional)

Nguồn: corpus v2 5.088 chunks. Gemini 3.1 Pro qua 9Router sinh và audit độc lập.
Không dùng bộ này như Gold nghiệm thu cho đến khi các case risk được xử lý và
holdout candidate được duyệt/đóng niêm phong riêng.

| Split | Số câu | Gemini pass | Cần sửa | Evidence thiếu | Người đã duyệt |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev | 150 | 128 | 19 | 3 | 26 |
| Holdout candidate | 60 | 57 | 3 | 0 | 0 |

Phân bố dev: direct 40, penalty 35, exhaustive 25, cross-reference 20,
amendment/effective 15, insufficient-context 15. Holdout candidate tương ứng
16/14/10/8/6/6. Structural validation: 0 chunk chung, 0 nhóm văn bản-điều-khoản
chung giữa hai split, 0 câu gần trùng trong 210 câu; citation và PDF-page tồn tại.
Chưa có kiểm tra ngữ nghĩa độc lập hoàn chỉnh đối với các Gold lịch sử.

Một câu người duyệt (`synthetic_ce3125f4759c`) bị AI audit mới gắn `needs_fix/high`
vì có thể thiếu điểm g/l của khoản 2 Điều 24 ND-241. Giữ nguyên quyết định duyệt,
nhưng phải mở PDF kiểm tra lại trước khi dùng. Hai nhóm nguồn của dev cũng trùng
với holdout cũ đã nghỉ dùng; không dùng bộ cũ làm sealed benchmark mới.

- `dev_provisional.yaml`, `holdout_candidate_provisional.yaml`: dữ liệu gốc, chưa chỉnh
  sau audit.
- `gemini_audit/`: verdict từng case và token thực tế (950.958 total tokens).
- `structural_validation.json`: kiểm tra cấu trúc và overlap.
- `dev-pdf-review.html`, `holdout-candidate-pdf-review.html`: duyệt PDF đúng trang.

AI pass không phải human approval. Không dùng lỗi holdout candidate để tuning
retrieval/generation; chỉ dùng thống kê tổng và thay case không đạt trước khi seal.
