# TRAIN431 — kế hoạch phân vai câu hỏi và phân tầng đánh giá

Ngày lập: 2026-11-05
Đầu vào khóa: safeTRAIN431 = 431 câu / 1.349 cặp; validation = 70 câu × 50 candidates; locked test = 100 câu × 50 candidates.
Kế hoạch cha: `docs/superpowers/plans/2026-11-05-train431-controlled-learning-curve.md`.

## 1. Mục tiêu

Gắn vai trò rõ ràng cho từng câu hỏi trong toàn bộ vòng đời thí nghiệm, đồng thời bổ sung nhãn topic/risk cần cho báo cáo theo nhóm. Việc phân vai phải ngăn ba lỗi:

1. câu dùng để tối ưu model lại xuất hiện trong validation/test;
2. câu regression đã bị lộ được dùng để tuyên bố khả năng tổng quát;
3. một chỉ số macro tốt che khuất nhóm câu khó hoặc nhóm pháp luật quan trọng bị giảm.

Kế hoạch này chỉ tạo metadata derivative và verifier. Không sửa câu hỏi, đáp án, evidence, candidate pool, split, nhãn relevance hoặc bytes của các artifact đã khóa.

## 2. Năm trục nhãn độc lập

Không gộp các trục sau thành một trường chung.

### 2.1 `process_role` — vai trò trong quy trình

Mỗi câu có đúng một giá trị:

| Vai trò | Tập áp dụng | Được dùng để làm gì | Không được dùng để làm gì |
|---|---|---|---|
| `train_optimization` | 431 câu TRAIN | cập nhật trọng số model | chọn checkpoint, báo chất lượng cuối |
| `validation_selection` | 70 câu validation | chấm baseline và 6 checkpoint; chọn đúng một winner | optimizer, sửa câu theo lỗi model |
| `locked_test_acceptance` | 100 câu test khóa | nghiệm thu winner đúng một lần | chọn epoch, threshold, hyperparameter |
| `exposed_regression` | 14 câu evaluation bị lộ và các family lịch sử đã lộ | phát hiện lỗi cũ tái xuất hiện | tuyên bố generalization hoặc model selection |
| `engineering_fixture` | fixture tổng hợp | kiểm metric, tie, hash, test lock, lỗi schema | đánh giá chất lượng pháp lý/model |
| `production_monitoring` | câu phát sinh sau deploy, nếu có | drift/error monitoring và xây revision tương lai | đưa ngược vào TRAIN hiện tại |

Một `query_id`, `scope_id`, relation component hoặc semantic alias không được xuất hiện ở hai vai trò TRAIN/validation/locked test.

### 2.2 `topic` — chủ đề pháp luật

Taxonomy v1 gồm chín nhóm đã được định hướng trong corpus:

1. `registration_plates` — đăng ký xe, biển số;
2. `inspection_technical` — đăng kiểm, kiểm định, điều kiện kỹ thuật;
3. `fees_finance` — phí, lệ phí và nghĩa vụ tài chính;
4. `road_infrastructure` — kết cấu hạ tầng, quản lý và khai thác đường bộ;
5. `transport_business` — kinh doanh vận tải, hành khách, hàng hóa;
6. `sanctions_violations` — hành vi vi phạm và xử phạt;
7. `licensing_points_training` — GPLX, điểm GPLX, đào tạo và sát hạch;
8. `traffic_rules_safety` — quy tắc giao thông, phương tiện, người tham gia và an toàn;
9. `amendment_validity` — sửa đổi, thay thế, bãi bỏ, chuyển tiếp và hiệu lực.

Cho phép `topic_secondary[]` khi câu thật sự giao hai chủ đề. Không ép câu vào quota bằng cách chọn topic gần đúng. Không xác định được thì `topic=unknown`, gate giữ đỏ và đưa review.

### 2.3 `diagnostic_roles[]` — năng lực mà câu đo

Một câu có thể mang nhiều nhãn:

- `atomic_fact_ranking`: tìm một fact trực tiếp;
- `hard_negative_disambiguation`: phân biệt passage gần nghĩa nhưng sai chủ thể, phương tiện, điều kiện hoặc văn bản;
- `multi_fact_completeness`: cần đủ từ hai required facts trở lên;
- `numeric_or_threshold`: số tiền, thời hạn, tải trọng, tốc độ, tỷ lệ hoặc ngưỡng;
- `condition_exception_polarity`: điều kiện, ngoại lệ, phủ định, cho phép/cấm;
- `actor_vehicle_scope`: đúng chủ thể, loại phương tiện hoặc thẩm quyền;
- `table_row_interpretation`: fact nằm trong bảng và cần giữ header/unit;
- `cross_reference_relation`: cần dẫn chiếu hoặc quan hệ giữa điều/văn bản;
- `amendment_temporal`: sửa đổi, bãi bỏ, hiệu lực, chuyển tiếp;
- `natural_language_robustness`: scenario, colloquial, follow-up, thiếu chủ ngữ hoặc diễn đạt đời thường;
- `source_identity`: phân biệt văn bản/phiên bản có nội dung gần nhau.

Các nhãn này dùng để báo metric slice và tìm lỗi; chúng không thay đổi `process_role`.

### 2.4 `difficulty` — độ khó truy hồi/rerank

- `D1`: một fact trực tiếp, evidence rõ;
- `D2`: một fact nhưng có distractor gần nghĩa, số liệu, chủ thể hoặc điều kiện;
- `D3`: nhiều fact, bảng, ngoại lệ, cross-reference hoặc natural language khó;
- `D4`: amendment/temporal hoặc nhiều quan hệ dễ chọn nhầm phiên bản.

Difficulty dựa trên cấu trúc câu, required facts và pool candidates; không dựa trên model hiện tại trả lời đúng hay sai. Như vậy nhãn không bị target leakage.

### 2.5 `legal_risk` — mức hậu quả nếu evidence sai

- `R1`: định nghĩa/thủ tục thông thường, ít số liệu và ít ngoại lệ;
- `R2`: nghĩa vụ, điều kiện, chủ thể hoặc quy trình có thể khiến tư vấn sai;
- `R3`: mức phạt, phí, thời hạn, ngưỡng, ngoại lệ, quyền/nghĩa vụ quan trọng;
- `R4`: hiệu lực, sửa đổi/bãi bỏ/chuyển tiếp hoặc current-law claim.

`legal_risk` không đồng nghĩa với `difficulty`. Câu dễ truy hồi vẫn có thể là R4. Vì global current-law closure chưa được chứng nhận, R4 chỉ được diễn giải source-relative trong revision này.

## 3. Phân vai hiện tại

### 3.1 TRAIN431

- 431/431 câu: `process_role=train_optimization`.
- Chỉ dùng query/passage/label đã duyệt để optimizer học xếp hạng.
- S150 ⊂ S300 ⊂ S431 giữ nguyên. Nhãn topic/diagnostic chỉ dùng thống kê learning curve, không dùng chọn lại câu sau khi thấy metric.

### 3.2 Validation70

- 70/70 câu: `process_role=validation_selection`.
- Hiện có 58 câu một fact, 10 câu hai facts, 1 câu ba facts, 1 câu bốn facts.
- Style hiện có: 43 direct, 8 scenario, 6 resolved follow-up, 5 colloquial và 8 chưa có style rõ.
- 12 câu nhiều fact bắt buộc có `multi_fact_completeness`.
- 19 câu scenario/follow-up/colloquial bắt buộc có `natural_language_robustness`; tám câu thiếu style phải review chứ không tự gán.
- Mọi câu vẫn được chấm macro. Các slice topic/risk/difficulty/diagnostic chỉ là báo cáo bổ sung và hard gate chống suy giảm nhóm.

Validation được xem trong suốt P3 nhưng chỉ để chọn checkpoint theo contract. Không sửa model dựa trên từng lỗi riêng sau khi selection đã freeze.

### 3.3 Locked test100

- 100/100 câu: role được ghi trong sealed receipt theo count + frozen manifest hash; không xuất ID từng câu.
- Nội dung, câu hỏi, evidence và labels đều khóa trong P0–P3; receipt không đọc `locked-test.jsonl`.
- Không tạo topic/risk labels cho test trước P4. Nếu cần metric theo nhóm, reviewer độc lập gắn nhãn trong cùng một lượt final-test sau khi selection đã freeze; scorer chỉ chấm winner đã chọn và xuất metric, không trả câu/nhãn test về tập train.
- Chỉ winner validation đã freeze được chấm test một lần. Fail trên test dẫn đến `RESEARCH_ONLY`; không sửa model theo test trong revision v1.

### 3.4 Regression và fixture

- 14 câu đã bị lộ: `exposed_regression` và giữ nguyên để kiểm lỗi tái xuất hiện.
- Các bộ lịch sử chạm TRAIN hoặc đã dùng tune: `exposed_regression`, không nhập vào validation/test mới.
- Fixture metric/hash/schema: `engineering_fixture`; kết quả của chúng không được cộng vào MRR/nDCG pháp lý.

## 4. Mục tiêu phân tầng, không phải quota làm đẹp

Không thay câu hoặc đổi split chỉ để đủ tỷ lệ. Sau khi label 70 validation và sealed-label 100 test, xuất coverage matrix. Mỗi split cần:

- có đủ chín topic hoặc ghi rõ topic thiếu;
- mỗi topic có tối thiểu một câu D2+ và một câu R2+ nếu corpus thực sự có capacity;
- có slice riêng cho multi-fact, natural language, numeric/threshold, exception/polarity, actor/vehicle, table và amendment/temporal;
- không topic nào chỉ có một câu rồi được dùng để kết luận thống kê mạnh;
- nhóm có dưới năm câu được báo `descriptive_only`, không dùng làm hard gate 2 điểm phần trăm;
- tuyệt đối không tạo/thay câu sau khi thấy metric của candidate để lấp coverage trong cùng revision.

Nếu validation70 thiếu coverage đáng kể, giữ nguyên validation70 làm selection revision v1 và báo giới hạn. Việc mở rộng evaluation phải là revision v2 với split/component mới và chưa nhìn kết quả test v1.

## 5. Schema derivative

Tạo `question-roles.jsonl`, một record cho mỗi câu:

```json
{
  "query_id": "...",
  "split": "validation",
  "process_role": "validation_selection",
  "topic": "registration_plates",
  "topic_secondary": [],
  "diagnostic_roles": ["atomic_fact_ranking", "actor_vehicle_scope"],
  "difficulty": "D2",
  "legal_risk": "R2",
  "source_relative_only": true,
  "classification_basis": {
    "required_fact_count": 1,
    "style": "direct",
    "evidence_scope_ids": ["..."],
    "candidate_pool_sha256": "..."
  },
  "review_status": "PASS",
  "reviewer": "independent-reviewer-id",
  "reason": "short evidence-bound reason"
}
```

Không lưu answer text hoặc test candidate labels vào metadata export. Test derivative sealed có manifest riêng và chỉ được final-test command đọc sau selection freeze.

## 6. Harness và các gate

### T0 — Freeze taxonomy

Tạo enum/schema và test fail cho unknown value, thiếu role, role/split không khớp và một query có hai process roles.

Gate: `PASS_ROLE_TAXONOMY`.

### T1 — Label TRAIN431 và validation70

1. Gắn process role bằng split hiện hữu.
2. Pre-label deterministic chỉ cho fact count, style và source-relative metadata.
3. Reviewer đọc query, required facts, evidence và candidate pool để gắn topic, difficulty, risk, diagnostic roles.
4. `unknown` hoặc bất đồng được adjudicate; không dùng model score để quyết định nhãn.

Gate: 501/501 records có enum hợp lệ; validation 70 có 70 review PASS; TRAIN label coverage 431/431. TRAIN không cần independent legal re-review vì role metadata không thay đổi admission, nhưng mọi nhãn validation dùng làm hard gate phải được review.

### T2 — Split and leakage verifier

Verifier kiểm:

- query/scope/component/semantic alias không giao giữa TRAIN, validation và test;
- 14 exposed rows chỉ có regression role;
- hash evaluation pools không đổi;
- role derivative không sửa source artifact;
- process role khớp split;
- test metadata không xuất vào notebook trước P4.

Gate: `PASS_ROLE_AND_SPLIT_ISOLATION`.

### T3 — Coverage matrix và gate feasibility

Xuất count theo `process_role × topic × difficulty × legal_risk × diagnostic_role × style × instrument`. Mỗi cell nhỏ hơn năm được đánh dấu descriptive-only. Không tự động đổi câu để làm đẹp matrix.

Gate:

- nếu 70 validation đủ nhóm để thực thi hard gate: `PASS_VALIDATION_STRATIFICATION`;
- nếu thiếu: `HOLD_STRATIFICATION_GAP` và liệt kê chính xác nhóm thiếu. Khi HOLD, có thể train để nghiên cứu nhưng không được mở locked test hoặc tuyên bố winner theo contract hiện tại.

### T4 — Re-freeze experiment contract

Tạo contract/bundle revision mới, pin hash `question-roles.jsonl`, coverage matrix và sealed-test-role manifest. Runner phải:

- báo macro + per-topic + per-risk + per-difficulty + per-diagnostic;
- áp dụng hard gate chỉ cho nhóm đủ denominator;
- giữ test ngoài train bundle;
- trả HOLD nếu role metadata thiếu hoặc hash sai.

Gate: `PASS_STRATIFIED_EXPERIMENT_CONTRACT`.

### T5 — Train và sử dụng đúng vai trò

1. GPU preflight, optimizer steps = 0.
2. Train S150/S300/S431 từ cùng base model; epoch 1/2.
3. Chấm baseline và sáu checkpoint trên validation70.
4. Freeze selection dựa trên validation macro + group gates.
5. Không có winner → `RETAIN_BASELINE`, test vẫn khóa.
6. Có winner → mở locked test một lần; nếu dùng group metric thì independent labeling và scoring phải thuộc cùng final-test stage.
7. Test/parity/resource fail → `RESEARCH_ONLY`; tất cả pass → `PASS_RELEASE_CANDIDATE`.

## 7. Artifact dự kiến

```text
reports/train431-question-roles-v1/
  00-taxonomy/
  01-train-validation-labels-v5/
    question-roles.jsonl
    independent-review-receipt.json
    sealed-test-role-receipt.json    # count + manifest hash only; no test IDs/content
    coverage-matrix.json
  STATUS.md
  BAO_CAO.md
```

Mỗi stage create-only, có manifest input/output hash và verifier read-only.

## 8. Điều kiện hoàn thành và được chuyển sang train

Chỉ báo `READY_FOR_STRATIFIED_TRAINING` khi đồng thời:

1. taxonomy/schema đã freeze;
2. 431 TRAIN + 70 validation có role metadata đầy đủ;
3. 70 validation đã review và coverage matrix không HOLD;
4. test chỉ có role receipt từ IDs/hashes, test open count = 0;
5. split/alias/component leakage = 0;
6. evaluation pool hashes không đổi;
7. contract và bundle revision mới PASS;
8. CPU fixture và regression tests PASS, optimizer steps = 0.

Nếu chỉ thiếu coverage nhưng không có integrity lỗi, trạng thái là `RESEARCH_TRAINING_ONLY`: được phép chạy learning curve để nghiên cứu, nhưng không được mở locked test hoặc gọi model là release candidate.

## 9. Bước triển khai kế tiếp

1. Viết taxonomy/schema/verifier T0.
2. Gắn role + review 70 validation trước, vì đây là blocker trực tiếp hiện tại.
3. Xuất coverage matrix để biết contract hiện tại có khả thi không.
4. Gắn role receipt test100 bằng split IDs/hash mà không mở nội dung.
5. Re-freeze bundle và mới chạy Colab.

Không chạy optimizer trước khi T0–T5 PASS.

## 10. Execution checkpoint — 2026-11-05

- T0 taxonomy/schema: `PASS_ROLE_TAXONOMY`.
- T1 role/labels: 431 TRAIN + 70 validation + 14 exposed-regression rows assigned. Validation labels were independently reviewed 70/70 and exact-joined to the frozen validation questions, 3,500 candidates and 8,500 judgments. Deterministic adjudication aligns multi-fact labels to required-fact count (12) and natural-language labels to reviewed style (19), preserving reviewer labels separately. Test receipt contains only count/hash; test content remains unopened.
- Six two-fact validation rows have no single `SUPPORTS_ALL` passage, but all required facts are represented by the union of partial-support passages. Record them as multi-passage completeness diagnostics, not source gaps.
- T2 role assignment/test seal: `PASS_ROLE_ASSIGNMENT_AND_TEST_SEAL`; base split integrity continues to rely on the immutable readiness/allocation receipts. No locked-test IDs were read for a new leakage audit.
- T3 coverage: `HOLD_STRATIFICATION_GAP`. Validation lacks `fees_finance`, `road_infrastructure`, `amendment_validity`, R1/R4, and hard-negative/table/amendment-temporal diagnostics; several topics have fewer than five examples. These slices are descriptive-only. Do not tune per the thin slices or rewrite the frozen validation set.
- Outputs: `reports/train431-question-roles-v1/`; focused tests: 13 passed; existing TRAIN431/TRAIN432 regression selection: 89 passed, 5,538 deselected. Optimizer steps=0, provider calls=0.
- Next: revise the selection contract so groups under five are descriptive-only, or build a separate component-disjoint evaluation revision if hard group gates are required. Then rebuild/re-freeze the experiment bundle. Do not open the locked test to fix coverage.
> **Execution correction (2026-11-05):** Coverage HOLD trong tài liệu này không
> còn là blocker của controlled learning curve. Quyết định hai nhánh và điều kiện
> DONE hiện hành nằm tại `2026-11-05-train431-two-track-resolution.md`.
> Validation70 giữ nguyên; all-case coverage được xây ở evaluation v2 riêng.
