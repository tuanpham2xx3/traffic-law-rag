# TRAIN431 - kế hoạch hai nhánh sau khi dữ liệu sẵn sàng train

Ngày chốt: 2026-11-05

## 1. Sửa sai trong kế hoạch trước

Kế hoạch phân vai trước đã trộn hai mục tiêu khác nhau:

1. dùng bộ TRAIN431 + validation70 hiện tại để chạy thí nghiệm learning curve;
2. xây một bộ đánh giá mới có độ phủ đầy đủ theo topic, risk và diagnostic role.

Validation70 đã được khóa trước khi có taxonomy phân tầng. Vì vậy thiếu topic trong
validation70 là một giới hạn đo lường của revision hiện tại, không phải lỗi integrity
và không được dùng để chặn toàn bộ thí nghiệm TRAIN431. Cũng không được thay câu trong
validation70 sau khi đã nhìn coverage hoặc kết quả model.

Từ checkpoint này, hai mục tiêu được tách thành hai nhánh độc lập.

## 2. Nhánh A - thí nghiệm TRAIN431 hiện tại

### A0. Dữ liệu đầu vào

- safeTRAIN431: 431 câu / 1.349 cặp;
- validation: 70 câu x 50 candidates, 70/70 đã review;
- locked test: 100 câu x 50 candidates, chưa mở;
- exposed regression: 14 câu, không dùng chọn model;
- readiness authority: 7/7 `READY_TO_TRAIN`.

### A1. Quy tắc lựa chọn checkpoint

Hard gate chỉ dùng các metric có mẫu đầy đủ trên toàn validation70:

- macro MRR@10;
- macro nDCG@10;
- all-fact coverage@10;
- fact recall@10/@20;
- document mismatch@10;
- paired bootstrap theo contract đã khóa.

Topic/risk/diagnostic slice được xử lý như sau:

- nhóm có từ 5 câu trở lên: báo cáo guard metric;
- nhóm có 1-4 câu: `descriptive_only`;
- nhóm có 0 câu: `not_measured_in_revision_v1`;
- không được tính nhóm 0-4 câu là hard gate và không được suy diễn chất lượng tổng quát.

Các câu trên là hợp đồng đích, **chưa được runner v4 thực thi**. Role metadata đã có ở
`reports/train431-question-roles-v1/01-train-validation-labels-v5/`, nhưng bundle v4
không chứa metadata đó và runner hiện vẫn trả `HOLD_MISSING_TOPIC_RISK_LABELS`.

### A1.1. Việc phải hoàn thành trước khi nhánh A chạy — DONE

1. [x] Tạo contract/bundle derivative v2 create-only; không sửa contract hoặc bundle v4.
2. [x] Gắn 70 role rows bằng `query_id` + query hash vào validation, xác minh exact 70/70.
3. [x] Runner xuất macro metrics và per-query metrics như cũ, cộng group metrics từ
   role rows. Chỉ group có n>=5 mới tham gia group guard; n=1..4 là descriptive-only;
   n=0 là not-measured. Không suy nhãn từ query text.
4. [x] Selection dùng full-validation macro gates và các group guard đã khai báo;
   thiếu label, mismatch hash, hoặc thiếu score row vẫn phải HOLD.
5. [x] CPU dry-run trên fixture 70 câu; test không được bundle hóa hoặc đọc, optimizer
   steps=0, group denominator khớp coverage matrix. Selection gate logic được chạy bằng
   focused unit tests; không tạo metric giả thành kết quả model.
6. [x] Focused tests và verifier PASS:
   `PASS_ROLE_AWARE_SELECTION_CONTRACT` mới đánh dấu nhánh A sẵn sàng.

Kết quả: bundle v5, 18 files / 502,880,998 bytes; 70 role rows; test labels excluded;
15 focused tests pass. Colab GPU chưa chạy.

### A2. Gate

Nhánh A hiện đạt `READY_FOR_CONTROLLED_TRAINING_WITH_DESCRIPTIVE_SLICES` khi:

1. role assignment và test seal PASS;
2. validation70 vẫn khớp exact với snapshot đã khóa;
3. contract/bundle v2 và runner thật sự thực thi hard gate toàn tập cùng quy tắc denominator ở trên;
4. bundle không chứa test labels;
5. CPU fixture và verifier PASS;
6. optimizer steps vẫn bằng 0 trước khi người dùng chạy notebook trên Colab.

Thiếu topic/risk trong validation70 không tự nó làm nhánh A HOLD. Hiện runner vẫn HOLD
trong bundle v4 vì chưa nhận role sidecar; bundle v5 bên dưới đã hoàn tất A1.1 và là
bundle dùng cho lần chạy tiếp theo.

### A3. Khi được chạy GPU

Chạy S150, S300, S431 với epoch 1 và 2. Chọn đúng một checkpoint bằng validation70.
Chỉ sau khi selection receipt bất biến được tạo mới được mở locked test đúng một lần.
Không sửa model theo lỗi test trong revision này.

## 3. Nhánh B - evaluation v2 phủ all case

Nhánh B không thay đổi TRAIN431, validation70 hoặc locked test v1.

### B0. Định nghĩa `all case`

Evaluation v2 chỉ được gọi là phủ all case khi có đủ:

- 9/9 topic;
- R1, R2, R3 và R4 source-relative;
- các diagnostic role: atomic fact, hard negative, multi-fact, số liệu/ngưỡng,
  điều kiện/ngoại lệ, actor/vehicle, table row, cross-reference,
  amendment/temporal, natural language và source identity;
- mỗi slice dùng làm hard gate có tối thiểu 5 câu;
- mỗi câu có source/page/quote hash, required facts nguyên tử và pool 50 candidates;
- không giao query/fact/component/semantic alias với TRAIN431 hoặc evaluation v1.

Không ép mỗi câu chỉ có một nhãn; một câu có thể đóng góp cho nhiều diagnostic role.

### B1. Source eligibility

1. Lập ledger candidate theo component, không theo regex topic đơn thuần.
2. Reviewer đọc quote + parent context và loại false positive.
3. Xác minh trang PDF gốc trước khi authoring. Nếu PDF chưa có trong workspace thì row
   giữ `HOLD_PDF_UNAVAILABLE`, không tự coi OCR là xác minh hình ảnh.
4. Với amendment/temporal, chỉ dùng claim source-relative cho đến khi relation/current-law
   closure được chứng nhận.
5. Screen semantic overlap với toàn bộ positive TRAIN431 và evaluation v1.

### B2. Allocation

Allocator chỉ cấp slot từ source rows đã PASS B1. Nó phải tối ưu coverage matrix, pin
component/family, và fail nếu không đủ denominator. Không có slot thì không soạn câu.

### B3. Authoring và review

Mỗi slot tạo một câu tự nhiên, answer, required facts, exact evidence và citation.
Reviewer độc lập phải PASS 100%; HOLD/UNCERTAIN không được nhập evaluation.

### B4. Candidate pools

Dựng pool 50 bằng retrieval chung. Review toàn bộ pair theo `SUPPORTS_ALL`,
`SUPPORTS_PARTIAL`, `ZERO_FACT`; zero uncertain; mọi required fact phải xuất hiện trong
pool union. Retrieval miss được sửa ở retrieval chung rồi rebuild, không chèn positive.

### B5. Freeze

Chỉ freeze evaluation v2 khi:

- coverage matrix đạt B0;
- source/PDF/fact/pool hashes PASS;
- semantic/component leakage bằng 0;
- tất cả labels được review;
- split và test policy được khóa trước khi có model score.

## 4. Nhánh quyết định

```text
TRAIN431 readiness 7/7
  -> A: triển khai contract/bundle/runner role-aware v2
       -> verifier PASS: sẵn sàng chạy Colab có kiểm soát
       -> hiện tại: HOLD_IMPLEMENTATION_NOT_COMPLETE
       -> verifier FAIL: sửa đúng contract/bundle, không đụng data

  -> B: evaluation v2 all-case
       -> source/PDF/semantic PASS: allocation -> author -> pool -> freeze
       -> thiếu nguồn/PDF/capacity: HOLD đúng row/slice, không chặn nhánh A
```

## 5. Điều kiện được ngừng

- Nhánh A DONE khi contract và bundle revision mới PASS, test còn khóa và supervisor
  xác nhận có thể chạy learning curve mà không phụ thuộc coverage slice thiếu.
- Nhánh B DONE khi evaluation v2 đạt toàn bộ B0-B5.
- Có thể báo hoàn thành nhánh A trước nhánh B; không được báo `all case` khi B chưa DONE.
- Không gọi provider, không chạy optimizer, không thay production trong kế hoạch chuẩn bị này.

## 6. Execution record - 2026-11-05

Nhánh A implementation đã PASS:

- Role-aware contract: `reports/train431-learning-curve-v1/00-contract-v2/`.
- Role-aware bundle: `reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5/`.
- CPU fixture: `reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json`.
- `py -3.12 -m tools.eval.verify_train431_learning_curve --bundle reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5 --cpu-fixture reports/train431-learning-curve-v1/01-harness-preflight/cpu-fixture-v5.json`
  trả `PASS_ROLE_AWARE_SELECTION_CONTRACT`; 70 role rows, min group n=5, test labels excluded.
- `py -3.12 -m pytest tests/test_train431_learning_curve.py tests/test_train431_question_roles.py -q`
  trả 15 passed.
- Python compile pass. Optimizer steps=0; provider calls=0; test vẫn khóa.
- Colab GPU runtime chưa được xác minh; không coi CPU fixture là GPU preflight.

Nhánh B all-case chưa đạt. Independent audit 44 ứng viên: 28 topic mismatch/out of scope;
16 được xem là có thể phù hợp, nhưng chỉ 15 qua đồng thời source-adequacy và focused TRAIN
overlap. Câu "không có PDF gốc" trong audit cũ đã được đính chính: `data/laws/unified37/v1/sources.jsonl`
bind các PDF hash-pinned trong `data/laws/unified37/v1/sources/pdfs/`. Audit mới xác nhận
44/44 hash và page bounds; reviewer độc lập đã render/đọc 16 trang cho 15 ứng viên strict-pass,
và xác nhận 15/15 trích đoạn khớp. Receipt mới cũng ghi các sửa nhãn topic/diagnostic/page.
29 ứng viên còn lại chưa được visual-review; chưa có câu hỏi/pool mới. Không dùng kết quả này
để tuyên bố all-case hoặc cấp quyền authoring. Kiểm tra thêm theo `component-split-proposal.jsonl`
cho thấy chỉ 1/15 ứng viên strict-pass nằm trong validation proposal, 2/15 nằm trong test
proposal, 12/15 thuộc bucket train proposal; split chưa freeze. Sau PDF review, một ứng viên
giả nhóm phí là hỗ trợ từ quỹ, không có source candidate strict-pass cho licensing-points,
và không có R1. Một gạch đầu dòng Điều 22 không phải table row. Vì thế không được cộng 15
như 15 slot evaluation; cần mở rộng source review theo đủ 9 topic và dựng lại split có kiểm soát
trước khi authoring.

### Nhánh B execution record — all-topic source review v1 (2026-11-05)

The 44-row audit above is historical and superseded for source discovery by:

- Discovery: `reports/train431-question-roles-v1/03-topic-gap-source-review-v4/`.
- PDF identity/page audit: `reports/train431-question-roles-v1/04-candidate-pdf-binding-audit-v2/`.
- Three-shard independent review: `reports/train431-question-roles-v1/06-independent-all-topic-source-review-v3/`.

Results:

- 85 lexical discovery rows collapsed to 80 distinct source units. Independent row judgments: 52 PASS and 33 HOLD; conservative deduplication and conflict handling leave **49 distinct source candidates**.
- Corrected source counts: registration 1, inspection 17, fees 6, infrastructure 8, transport 3, traffic safety 12, amendment/validity 2, licensing-points 0, sanctions 0. These are source candidates, not eval questions. They do not meet 9/9 or the minimum-five-per-hard-gate requirement.
- PDF hash and physical page bounds: 85/85 PASS. Text-layer exact search: 44 exact, 39 pages with no text layer, 2 passage mismatches. The independent review reports visual checks by shard; do not infer every page was visually checked.
- Duplicate and conflict holds include cargo weight (`au::3904963adaccb30b83cbad28`), an oversight/exception passage (`au::4fc3bb9669d92d5509fd296a`), a generic compliance passage (`au::1206ce00edb95916e1d74b1c`), and a generic transport obligation (`au::1608822cd2223502f6fb21b8`). Out-of-domain ND-184 clauses and unapproved BXD overlays remain HOLD.
- Of the 49 source candidates, 40 components appear in the unfrozen structural proposal: 26 train, 7 validation, 7 test. These are proposed buckets, not a split. Locked-test content was not opened; the locked test's component identity remains unavailable for safe disjointness proof.
- A separate context corpus has 1,267 exact-table row chunks. They were not adjudicated as eval sources. The R6 inventory has 68 `unverified_table_fact` answer units; no table case is admitted by this review.
- No question or candidate pool was created; provider calls=0, optimizer steps=0, production changes=0.

**Current state: HOLD_BRANCH_B_NOT_ALL_CASE.** Continue with source-only expansion for underfilled categories and a separate exact-table source audit. If those cannot meet the slice minima with protected components, the evaluation design needs additional approved source editions before authoring. Question/pool authoring and split freeze remain closed; no current-law/effect closure is claimed.



### Branch B continuation - supplemental source review and lock incident (2026-11-05)

The 47-row supplemental source packet was independently reviewed. Receipt: `reports/train431-question-roles-v1/07-independent-underfilled-source-review-v2/`. Four rows are strict new source candidates; one amendment/transition row needs a narrower PDF locator; one candidate row is held because the reviewer shard has a PASS-count inconsistency. Combined with the prior 85-row packet, 53 strict source candidates remain, with topic gaps and no authorized questions or pools. Branch B is still HOLD.

A broad text-search command accidentally printed one item from the original locked test pool. No file was changed, and the item was not used for labels, training, or metrics. The original test must no longer be called blind to this review session; exclude it from any blind estimate. Do not inspect further locked-test content. This incident does not alter the separate Branch A readiness receipt.


Receipt reconciliation: v3 (`reports/train431-question-roles-v1/07-independent-underfilled-source-review-v3/`) supersedes the provisional v2 receipt. The reviewer confirmed rows 1,2,14,15,16 are PASS; the reported aggregate of four was a typo. Total source candidates are 55, still below topic minima. No question authoring or split allocation is authorized.


### Branch B latest source disposition (2026-11-05)

Use `07-independent-underfilled-source-review-v5/` as the current supplemental receipt; v2-v4 are superseded. The corrected total is 54 strict source-candidate units across 44 components. An additional 25-row phrase-search packet was PDF-bound and visually reviewed; it produced only two plausible ND-166 source passages and zero B1 admissions because source approval/current validity is unassessed. TT-19 is an unapproved overlay; TT-12 candidate is also an unapproved overlay. Report details: `08-semantic-topic-source-review-v1/`.

Raw-PDF official-source expansion candidates and current successor findings are in `09-source-expansion-inventory-v1/STATUS.md`. The corpus has not been modified. Next: acquire and pin the official source versions, create a new source/corpus revision, independently review exact passages and source relations, then prove component isolation before authoring. Do not use the exposed original locked test as a blind estimate, do not inspect it further, and do not loosen B0 minima to compensate for missing sources. Branch B is **HOLD** until B0-B5 pass.
