# RF15 v2 — Evidence-first implementation plan cho benchmark 300 câu

Ngày: 2026-07-13
Trạng thái: `ready_for_implementation`
Thay thế thứ tự thực hiện trong kế hoạch remediation trước đó: không mở rộng
profile hoặc tối ưu pass rate trước khi khóa contract benchmark và telemetry.

## 1. Kết luận thiết kế đã phản biện

Hai phản biện độc lập về policy/evidence và benchmark/Lab cùng xác nhận:

1. Hướng fail-closed, evidence profile theo family, direct/bypass tách riêng và
   LLM bị giới hạn là đúng.
2. Thứ tự cũ chưa đủ chặt. `M0/M1 benchmark contract + telemetry` phải đứng
   trước mọi sửa profile/runtime dựa trên live pass rate.
3. `107/300` là assertion-pass của harness hiện hữu; `217/300` chỉ là outcome
   label match. Không chỉ số nào tự chứng minh đúng căn cứ pháp lý.
4. Không được cộng pass từ targeted rerun Gemini vào baseline để tạo score. Mỗi
   full score phải đến từ một full run có cùng evaluation envelope đã freeze.

## 2. Baseline và vấn đề đo lường

Baseline live 300 có 300 ID unique, 3 shard đủ 100 case, quota/rate limit = 0.
Tuy nhiên runner hiện tại không assert đầy đủ nhiều field fixture:

- plan: `required_slots`, `scenario_count`, `intent`;
- leaf: `intent`, `vehicle_type`, `expected_disposition`;
- source/oracle: `expected_source_verdict`, `expected_policy_reason`,
  `source_basis`.

Do đó hiện tại vừa có false negative (đòi leaf cho direct/bypass), vừa có false
positive (direct/bypass có thể pass mà source basis không được kiểm đầy đủ).

Targeted run gần nhất cũng cho thấy cần tách loại lỗi:

```text
193 baseline failures
57 assertion pass ở targeted run đầu
136 failures còn lại
86 outcome mismatch
50 contract/provenance-only failure
36 source_verification_failed
24 provider_empty_citations
```

Các số này là triage signal, không phải release metric.

## 3. Invariant không được thương lượng

```text
legal answer với source_verdict=not_required             = 0
legal signal chưa có contract mà generic answer          = 0
material-slot missing có retrieval/provider/citation     = 0
cross-action/cross-vehicle citation                      = 0
profile citation mismatch                                = 0
RF15 single/multi answer leaf thiếu provenance/audit     = 0
fixture field bị silently ignored                        = 0
benchmark runtime/corpus/fixture manifest mismatch       = 0
```

Lưu ý: zero retrieval/provider chỉ áp dụng cho root policy thiếu **material
slot** hoặc unsupported đã được policy quyết định. Validity/exact/direct có
thể cần controlled evidence lookup; không gộp chúng vào zero-call policy.

## 4. M0 — Freeze evaluation envelope

### Mục tiêu

Mọi run phải tái lập và so sánh được; ba key chỉ tách quota, không loại bỏ
model/provider nondeterminism.

### Thay đổi

1. Thêm manifest redacted cho từng run và từng shard:

```json
{
  "fixture_sha256": "...",
  "fixture_case_count": 300,
  "corpus_fingerprint": "...",
  "main_rf15_commit": "...",
  "lab_commit": "...",
  "dirty_file_hashes": {"...": "..."},
  "profile_registry_sha256": "...",
  "policy_registry_sha256": "...",
  "prompt_template_sha256": "...",
  "model_config": {"model_id": "...", "temperature": null},
  "lab_port": 8911,
  "key_slot": 1
}
```

2. `GET /benchmark-info` trả view redacted của manifest runtime/profile/corpus,
   không trả key, prompt hay provider payload.
3. Runner chụp benchmark-info trước/sau shard; fail nếu khác nhau ngoài
   `key_slot`, port và timestamp.
4. Model ID `unknown` được ghi là telemetry defect, không được dùng để suy
   reliability theo model.

### Acceptance

- 100% shard summary có manifest;
- không có secret trong artifact;
- aggregate bị từ chối khi fixture/corpus/profile/runtime hash khác nhau.

## 5. M1 — Version hóa fixture thành execution contract

Không sửa oracle theo behavior hiện tại. Giữ fixture query source, tạo sidecar
reviewed contract theo ID:

`data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.contract.jsonl`.

### Schema tối thiểu

```json
{
  "id": "v2_signal_001",
  "contract_version": "rf15-v2-contract-v1",
  "mode": "rf15_single_leaf",
  "route_contract": {
    "expected_route": "single_leaf_focused",
    "required_action_occurrences": [
      {"action_key": "traffic_light_violation", "vehicle_type": "motorcycle", "occurrence": 1}
    ],
    "policy_reason": "reviewed_profile_selected"
  },
  "evidence_contract": {
    "profile_ids": ["traffic_light_motorcycle"],
    "citation_ids": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"],
    "validity_required": true
  },
  "outcome_contract": {"expected_outcome": "answer", "source_verdict": "passed"},
  "source_basis": {"reviewer": "<owner>", "review_ref": "<record>"}
}
```

### Mode bắt buộc

| Mode | Contract phải kiểm |
|---|---|
| `rf15_single_leaf` | action occurrence, applicability, profile, citation, provenance, audit |
| `rf15_multi_leaf` | từng occurrence, isolation, partial semantics, không mượn citation |
| `root_policy` | reason/disposition; zero-call chỉ khi policy class yêu cầu |
| `bypass_direct` | bypass trace, exact location/validity/source basis |
| `ordinary_direct` | direct provenance, source verifier, citation/source basis |

### Linter

1. Mọi fixture ID có đúng một contract compatible.
2. Mọi expected field phải được một assertion tiêu thụ; field không dùng là
   schema error, không phải warning.
3. Contract được reviewer ký source basis trước khi runner dùng.
4. Không suy `mode` từ outcome, absence of leaf, provider prose hoặc current
   implementation behavior.

### Acceptance

- 300/300 IDs có contract version/source basis;
- `fixture_fields_silently_ignored = 0`;
- mode-specific unit test cover cả năm mode.

## 6. M2 — Lab assertion và failure taxonomy

Files dự kiến:

- `C:\PROJECT\GP-rag-lab\tools\rf15_live_gemini_benchmark.py`
- `C:\PROJECT\GP-rag-lab\tools\rag_lab.py`
- `C:\PROJECT\GP-rag-lab\tests\test_rf15_live_gemini_benchmark.py`

### Thay đổi

1. Assert theo `mode`, không dùng one-size-fits-all leaf assertion.
2. Một row có đúng một `primary_failure_class`; ghi secondary signals riêng.
3. Tách taxonomy:

```text
fixture_contract
runtime_route
parser_policy
evidence_profile
source_validity
provider_reliability
transport_infrastructure
```

4. `provider_empty_citations`, citation-outside-context và transport failure
   không được đếm là parser/policy regression.
5. Multi leaf identity là:

```text
(canonical_action_key, actor, vehicle, material_slots, source_span_occurrence)
```

`issue_id` chỉ là presentation/debug ID. Match chỉ profile/action cũng không
đủ vì có thể che duplicate same-action leaf.

### Acceptance

- Direct/bypass không phát sinh fake leaf;
- duplicate same-action leaf không thể pass nhầm;
- report phân biệt outcome/policy/evidence/provider rõ ràng.

## 7. M3 — Deterministic parser/policy firewall

Sửa lỗi deterministic trước profile expansion. Bắt đầu bằng cluster speed:
`v2_speed_004` có expected clarify nhưng parser/route không nhận đủ action,
rơi generic BM25 rồi provider empty citation. Đây là parser/policy bug, không
phải thiếu profile.

### Việc làm

1. Tạo regression tái lập cho mọi residual có `parser_policy` primary class.
2. Parse action, vehicle, actor, material slot và source span bằng rule parser
   trước LLM.
3. Khi legal signal được nhận diện:

```text
reviewed profile/direct contract -> controlled evidence execution
missing material fact           -> clarify trước retrieval
unreviewed applicability        -> unsupported_scope trước retrieval
```

4. Không có legal generic fallback sau khi đã nhận diện legal action.
5. Subtype firewall chạy trước assistant fusion; assistant không được hạ subtype
   thành car/motorcycle.
6. Source span dùng để tạo stable occurrence ID; sort chỉ phục vụ render, không
   thay identity legal.

### Acceptance

- speed/alcohol missing slot: 0 retrieval/provider/citation;
- recognized unreviewed action: 0 generic answer;
- subtype routing/citation cross-family = 0;
- parser/policy matrix offline pass 100% cho cluster đã review.

## 8. M4 — Shared evidence executor và universal provenance

Không duy trì verifier riêng cho RF15 leaf và direct route. Xây
`EvidenceExecutionContract` dùng chung:

```text
route mode
action/actor/vehicle constraints
applicability disposition
retrieval filters
allowed citation targets
validity policy
answer action assertions
```

### Adapter

- RF15 single/multi trả `LeafProvenance` audited.
- Direct/bypass trả `DirectProvenance`, không giả dạng leaf.
- Tất cả legal route trả envelope chung `rf15_execution`:

```json
{
  "execution_mode": "...",
  "route_id": "...",
  "policy_reason": "...",
  "retrieval_call_count": 0,
  "provider_call_count": 0,
  "evidence": [],
  "audit": {"passed": true}
}
```

### Acceptance

- 100% single/multi answer leaf có audited provenance;
- 100% direct answer có audited direct provenance;
- answer thiếu citation/verifier/validity theo contract bị fail closed;
- Lab không suy mode từ prose/plan field rời rạc.

## 9. M5 — Legal review và profile rollout theo family

Sau M3/M4, export residual ledger. Mỗi record chỉ có một decision:

```text
parser_policy_fix
profile_needed
direct_contract_needed
oracle_change
unsupported_scope
provider_reliability
```

Mỗi profile/direct contract mới cần legal review record:

```text
canonical action + actor + vehicle/subtype + required slots
positive and negative applicability
exceptions
effective/transition policy
exact chunk IDs + validity metadata
adversarial regression IDs
review owner/version/date
```

Ưu tiên rollout:

1. Speed bands (vehicle, excess km/h, context, boundary/missing cases).
2. Alcohol/drugs (value, unit, band, missing value/unit).
3. GPLX (none/wrong class/expiry/vehicle requirements/actor).
4. Passenger/cargo (count semantics, driver inclusion, exception, vehicle).
5. Safety/lane/vehicle condition theo actor/vehicle rõ ràng.
6. Procedure, authority, points, exact/validity bằng direct contracts, không
   ép vào sanction profile.

Không có source/validity review thì giữ `clarify`, `unsupported_scope` hoặc
`refuse_insufficient_source`; không thêm profile gần đúng.

## 10. M6 — LLM controls

LLM chỉ có hai vai trò production:

1. Slot/action assistant: closed enum, source span required, confidence,
   abstain; parser deterministic thắng khi conflict. Không tạo action/profile/
   slot mới, không chọn band/citation.
2. Answer generation: chỉ dùng evidence đã được executor chấp thuận. Retry chỉ
   được giữ cùng retrieved chunks/contract; không broad retrieval để tìm prose
   dễ trả lời hơn.

Triển khai assistant ở shadow/replay trước; report accept/reject/span mismatch
theo cluster. LLM offline chỉ dùng tạo adversarial fixture/review candidate.

## 11. Test và benchmark ladder

### T0 — Offline deterministic

- Contract linter, source-basis linter, all-field-consumed test.
- Five-mode assertion tests.
- Parser/policy/profile/direct provenance matrix.
- Profile negative/exception/transition tests.
- No network/provider calls.

### T1 — Targeted 3-key live

1. Chỉ chạy IDs thuộc cluster vừa sửa.
2. Stratify mỗi shard theo `category × mode × expected_outcome`; không chỉ
   modulo fixture index nếu có thể làm một shard chứa toàn nhóm khó.
3. Retry policy freeze trước run: ví dụ tối đa 2 retry chỉ cho transport hoặc
   provider-empty-citation, report first-pass/retry-pass/flaky riêng.
4. Không chọn best result giữa các attempt.

### T2 — Stability

Case phụ thuộc Gemini phải chạy ít nhất 3 lần với cùng envelope. Báo cáo:

```text
evidence-valid rate
outcome-valid rate
first-pass / retry-pass / flaky
p50 / p95 latency
per-model breakdown
```

Một case chỉ gọi là stable khi evidence-valid >= 2/3; provider failure không
được biến thành policy pass hoặc policy fail.

### T3 — Full 300

Chỉ chạy khi T0/T1 không còn hard-safety failure và T2 đã có stability report.
Ba Lab key slots 1/2/3 chạy 3 shard; aggregate chỉ nhận 300 unique IDs có cùng
manifest. Chạy full fixture 3 lần trước khi công bố score.

## 12. Release gates và commit order

### Gate

```text
M0 manifest consistency                         = pass
M1 contract coverage / all fields consumed      = 300 / 300
M2 legal generic fallback                       = 0
M3/M4 provenance/evidence hard gates            = 0 failures
M5 reviewed profile matrix                      = pass per promoted family
M6/T1 provider reliability                      = separate metric
T3 full fixture                                 = 3 repeat runs, no safety failure
```

Không có mục tiêu global pass rate trước khi M1 oracle review xong. Mục tiêu
đầu tiên là safety/evidence correctness, sau đó mới là coverage.

### Commit order

1. `rf15-eval-envelope-contract`
2. `rf15-lab-mode-assertions`
3. `rf15-parser-policy-firewall`
4. `rf15-shared-evidence-provenance`
5. `rf15-<family>-reviewed-profile`
6. `rf15-llm-shadow-controls`
7. `rf15-benchmark-run-<manifest>`

Mỗi commit chỉ stage file thuộc milestone; không commit artifact có key, raw
prompt, raw provider output hoặc unrelated dirty changes.

## 13. Checklist bắt đầu

- [ ] Freeze fixture/corpus/profile/prompt/runtime/Lab manifest schema.
- [ ] Tạo contract sidecar cho 300 rows và review owner/source basis.
- [ ] Chuyển runner sang mode-specific assertions; add all-field linter.
- [ ] Triage residual bằng deterministic trace vào ledger sáu decision classes.
- [ ] Fix cluster parser/policy trước: speed missing/edge recognition.
- [ ] Implement shared evidence/direct provenance envelope.
- [ ] Promote one reviewed profile family at a time.
- [ ] Run T0 → T1 → T2 → T3, không bỏ cấp.
