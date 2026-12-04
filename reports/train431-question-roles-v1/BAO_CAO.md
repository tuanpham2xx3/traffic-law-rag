# Báo cáo phân vai bộ câu hỏi TRAIN431

## Mục tiêu

Tách vai trò sử dụng từng câu trong vòng đời thí nghiệm reranker: câu dùng để cập nhật trọng số, câu dùng chọn checkpoint, câu đã lộ chỉ dùng bắt regression, và test chỉ mở một lần sau khi đã khóa checkpoint. Các nhãn chủ đề, rủi ro, độ khó và năng lực được đo là metadata riêng; chúng không sửa query, fact, candidate, relevance label hay split.

## Kết quả phân vai

| Nhóm | Số lượng | Vai trò |
|---|---:|---|
| TRAIN | 431 câu / 1.349 cặp | `train_optimization` |
| Validation | 70 câu / 3.500 candidates | `validation_selection`; 70/70 có nhãn reviewer |
| Exposed regression | 14 câu | `exposed_regression`; loại khỏi metric selection |
| Locked test | 100 câu | `locked_test_acceptance`; chỉ ghi count/hash, chưa đọc |

TRAIN chỉ được gán process role; không gán topic/risk dựa trên nhãn suy diễn. Validation được gắn các trục topic, topic phụ, legal risk, difficulty, diagnostic role và style. Các trục này không bị gộp vào một nhãn duy nhất.

## Phân bố validation

### Topic

| Topic | Số câu |
|---|---:|
| `sanctions_violations` | 39 |
| `traffic_rules_safety` | 18 |
| `inspection_technical` | 5 |
| `transport_business` | 3 |
| `licensing_points_training` | 3 |
| `registration_plates` | 2 |
| `fees_finance` | 0 |
| `road_infrastructure` | 0 |
| `amendment_validity` | 0 |

### Các trục khác

- Risk: R2 32, R3 38; không có R1/R4.
- Difficulty: D1 2, D2 46, D3 22; không có D4.
- Required facts: 58 câu một fact, 10 câu hai facts, 1 câu ba facts, 1 câu bốn facts.
- Style: direct 43, scenario 8, resolved follow-up 6, colloquial 5, unknown 8.
- Diagnostic nổi bật sau adjudication: actor/vehicle scope 50, numeric/threshold 28, condition/exception/polarity 22, multi-fact completeness 12, natural-language robustness 19.
- Không có hard-negative disambiguation, table-row interpretation hoặc amendment-temporal case.

Sáu câu hai-fact (`v3-val-007`, `012`, `026`, `028`, `040`, `042`) không có một candidate đơn lẻ `SUPPORTS_ALL`; hai passage `SUPPORTS_PARTIAL` bổ sung nhau và phủ đủ các fact trong pool. Đây là nhóm đo hợp nhất evidence đa đoạn, không phải lỗi thiếu nguồn.

## Đánh giá và giới hạn

Verifier trả `PASS_ROLE_ASSIGNMENT_AND_TEST_SEAL` nhưng stratification trả `HOLD_STRATIFICATION_GAP`. Vì vậy:

1. Có thể dùng nhãn để báo cáo slice mô tả trên 70 validation.
2. Không thể tuyên bố chất lượng theo các topic/risk không có mẫu hoặc chỉ có 2–3 câu.
3. Nếu cần hard gate theo nhóm, phải tạo evaluation revision riêng, tách theo component/family, rồi khóa lại trước khi thấy kết quả. Không thay câu trong validation hiện tại để làm đẹp phân bố.
4. Test100 chưa mở; không dùng test để bù coverage hay chọn checkpoint.

`READY_TO_TRAIN` của gói dữ liệu nền không đồng nghĩa với `READY_FOR_STRATIFIED_SELECTION`. Trong lượt này chưa chạy optimizer, chưa gọi provider và chưa thay đổi production.

## Artifact và kiểm chứng

- Taxonomy: `reports/train431-question-roles-v1/00-taxonomy/`
- Bảng vai trò: `reports/train431-question-roles-v1/01-train-validation-labels-v5/question-roles.jsonl`
- Coverage: `reports/train431-question-roles-v1/01-train-validation-labels-v5/coverage-matrix.json`
- Independent review + adjudication receipt: `reports/train431-question-roles-v1/01-train-validation-labels-v5/independent-review-receipt.json`
- Sealed test receipt: `reports/train431-question-roles-v1/01-train-validation-labels-v5/sealed-test-role-receipt.json`
- Tests: `py -3.12 -m pytest tests/test_train431_question_roles.py tests/test_train431_learning_curve.py -q` — 13 passed.
- Existing regression selection: `py -3.12 -m pytest tests -q -k "train432 or train431"` — 89 passed, 5,538 deselected.
- Integrity/coverage: `py -3.12 -m tools.eval.verify_train431_question_roles` — role assignment and test seal pass; stratification held for the gaps above.
