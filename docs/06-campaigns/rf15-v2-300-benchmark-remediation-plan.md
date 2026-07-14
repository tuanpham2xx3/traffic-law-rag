# RF15 v2 — Kế hoạch khắc phục benchmark 300 câu

Ngày: 2026-07-13
Trạng thái: `ready_for_implementation`
Phạm vi: RF15 runtime, fixture/oracle và Lab benchmark harness. Không thay đổi
luật nguồn hay tự suy diễn căn cứ pháp lý.

## 1. Baseline đã xác nhận

Nguồn fixture: `data/laws/eval/rf15/fixtures/rf15_v2_corpus_300.jsonl`.

Live run dùng ba Lab process và ba key/runtime sandbox riêng:

| Shard | Port | Cases | Pass | Fail |
|---|---:|---:|---:|---:|
| 1 | 8911 | 100 | 41 | 59 |
| 2 | 8912 | 100 | 34 | 66 |
| 3 | 8913 | 100 | 32 | 68 |
| Tổng | — | 300 | 107 | 193 |

Artifact: `C:\PROJECT\GP-rag-lab\artifacts\rf15-live\rf15-v2-300-rerun-3keys-20260713d`.

Điều kiện hạ tầng của lượt chạy hợp lệ:

- 300/300 ID đã hoàn thành; không thiếu, trùng hay lẫn shard;
- quota/rate-limit provider error = 0;
- corpus fingerprint = `d444181404506c870891454214049052e58361dc18ce57bc472223c38ffc7671`;
- runtime Lab = `00f1864` (worktree dirty, nên kết quả chỉ là sandbox measurement).

Kết quả có hai chỉ số phải tách riêng:

```text
Outcome đúng oracle:       217 / 300 = 72,3%
Assertion pass hiện hành:  107 / 300 = 35,7%
Outcome mismatch thật:      83
expected_leaf_missing:     142
```

Không dùng 35,7% như thước đo riêng cho chất lượng pháp lý trước khi contract
quan sát được chuẩn hóa. Đồng thời không được xóa assertion để làm pass rate
đẹp hơn.

## 2. Mục tiêu và invariant

### Mục tiêu

1. Mỗi fixture case được đánh giá bằng contract đúng với kiểu thực thi của nó.
2. Mọi RF15 leaf, kể cả single action, đều glass-box và có provenance độc lập.
3. Legal signal không có policy/evidence đã review phải fail closed (`clarify`
   hoặc `unsupported_scope`), không rơi xuống generic legal answer.
4. Mọi profile mới phải có source chunk, validity metadata và legal review.
5. Live benchmark chỉ chạy toàn bộ 300 sau khi targeted regression đã sạch.

### Hard invariants

- Không có legal answer nào với `source_verdict=not_required`.
- Một RF15 answer leaf phải có action, query hash, retrieval trace, source
  verdict, citation riêng, verifier result và isolation audit.
- Leaf `clarify`, `not_applicable` hoặc `unsupported_scope` có 0 retrieval,
  0 provider call và 0 citation.
- Citation không được mượn giữa sibling leaf hoặc giữa vehicle family.
- Exact-location/validity/foreign-jurisdiction chạy trước Slot Assistant,
  decomposer, retriever và provider.
- LLM chỉ đưa candidate slot/action có source span; không được tự quyết legal
  profile, legal band, applicability hay citation.

## 3. Chẩn đoán có hành động

| Nhóm lỗi | Bằng chứng | Kết luận | Hướng xử lý |
|---|---|---|---|
| Single leaf thiếu provenance | 19 `single_leaf_focused` có answer nhưng không `leaf_provenance` | Lỗi RF15 glass-box | Emit và audit `LeafProvenance` cho single leaf |
| Direct/bypass bị đòi leaf | 116 case không có plan/leaf; gồm exact 20 và procedure 15 | Lỗi fixture/harness contract | Tách `bypass_direct`/`ordinary_direct` khỏi RF15-leaf assertion |
| Multi issue ID/decision lệch | 7 branch case; profile/citation đúng nhưng fixture khóa `issue_id` hoặc mong `direct` | Fixture cũ so với RF15-MI | Match bằng action/profile; update expected `branch_cases` |
| Outcome thực sự sai | 83 `outcome_mismatch` | Policy/parser/profile/corpus cần xử lý | Triage theo cluster, fail-closed trước, profile sau |
| Generic answer ngoài scope | ví dụ car helmet, car passenger, unreviewed vehicle condition | Safety gap | Legal-signal firewall trước generic retrieval |
| Clarify rơi xuống refuse | speed/alcohol thiếu band/value và một số GPLX/passenger | Policy không chặn đủ sớm | Missing-slot policy trước retrieval |

## 4. Execution contract mới cho fixture và Lab

Mỗi case phải có `execution_contract.mode`, một trong năm mode:

| Mode | Khi dùng | Bắt buộc kiểm |
|---|---|---|
| `rf15_single_leaf` | Một hành vi đã review và đủ slot | Single leaf provenance, profile, citation, action evidence |
| `rf15_multi_leaf` | Từ hai leaf/case trở lên | Mỗi leaf độc lập, profile/citation isolation, partial semantics |
| `root_policy` | clarify/refuse/unsupported trước execution | reason code, zero calls/citation, không đòi leaf |
| `bypass_direct` | exact citation, validity, date, jurisdiction | bypass trace, direct evidence/citation, validity verdict |
| `ordinary_direct` | procedure/authority có source basis nhưng không thuộc RF15 profile | direct retrieval trace, citation/source verifier, không đòi RF15 leaf |

### Schema và assertion

1. Thêm `execution_contract` vào fixture. Không tái dùng `expected_leaf_rules`
   cho mode direct/bypass.
2. Runner phải reject schema nếu có expected field không được assertion dùng.
   Các fields hiện có như `intent`, `required_slots`, `scenario_count`,
   `expected_source_verdict`, `expected_policy_reason`, `source_basis` phải có
   assertion tương ứng hoặc bị loại khỏi fixture schema.
3. Leaf match bằng `action_key` + `evidence_profile_id` + `case vehicle`.
   `issue_id` chỉ là debug identity, không phải legal identity bền vững.
4. Bypass/direct phải assert `citation_ids` hoặc source basis được reviewer
   duyệt; không dùng leaf giả để làm pass.
5. Báo cáo tách năm dimension: `route_policy`, `provenance`,
   `evidence_citation`, `outcome`, `provider_infrastructure`.

### Acceptance M1

- Fixture 300 schema-valid và mọi expected field được dùng.
- `expected_leaf_missing` chỉ xuất hiện với `rf15_single_leaf` hoặc
  `rf15_multi_leaf`, không xuất hiện với direct/bypass/root-policy.
- Một lỗi report có primary failure class duy nhất và các secondary signals.
- Test runner cover toàn bộ năm execution mode.

## 5. RF15 runtime remediation

### M2 — Unified leaf provenance

Files dự kiến:

- `traffic_rag/runtime/__init__.py`
- `traffic_rag/query_understanding/rf15_schema.py`
- `traffic_rag/query_understanding/rf15_audit.py`
- `tests/test_traffic_rag_runtime_api.py`
- `tests/test_rf15_audit.py`

Việc làm:

1. Tách helper tạo `LeafProvenance` dùng chung cho single và multi execution.
2. Sau `single_leaf_focused`, tạo leaf có `case_id`, `issue_id`,
   `required_action`, `evidence_profile_id`, `query_sha256`,
   `retrieval_trace_id`, citations, source verdict, verifier/audit verdict.
3. Thực hiện `audit_leaf_provenance` trước khi return single answer; audit fail
   thì fail closed với failure subclass xác định.
4. Gắn `rf15_mi` hoặc một envelope chung `rf15_execution` để Lab đọc nhất
   quán, không phải đoán từ `plan_decision` rời rạc.
5. Không tạo provenance giả cho `bypass_direct` hoặc `ordinary_direct`.

Acceptance M2:

- Mọi `single_leaf_focused` successful response có đúng 1 audited leaf.
- Single leaf citation sai profile hoặc thiếu action evidence bị reject.
- Regression của red light, helmet, passenger, GPLX, speed/alcohol profile
  đều kiểm response và trace.

### M3 — Deterministic action ordering và multi-leaf identity

Files dự kiến:

- `traffic_rag/query_understanding/situation_parser.py`
- `traffic_rag/query_understanding/rf15_multi_planner.py`
- `traffic_rag/query_understanding/rf15_schema.py`
- parser/planner/runtime regression tests.

Việc làm:

1. Mang source span của từng action từ parser vào `PlannedIssue`.
2. Sort issue theo `(source_start, source_end, canonical_action)` trước khi cấp
   `issue_id`; giữ canonical `action_key` trong trace và fixture.
3. Mọi focused query chỉ chứa actor/vehicle/condition/exception của leaf đó.
4. `rf15_multi_leaf` fixture assert set/multiset action/profile, không phụ
   thuộc raw issue order nếu source span không có.
5. Giữ per-leaf partial outcome: leaf chưa verified chỉ được render clarification
   riêng, không được mượn citation từ leaf passed.

Acceptance M3:

- Các cặp passenger+helmet, passenger+red-light, red-light+speed giữ thứ tự
  source và citation tách biệt.
- `cross_action_citation = 0`, `leaf_action_evidence_failed = 0` cho fixture
  đã review.

### M4 — Fail-closed policy frontier

Files dự kiến:

- `traffic_rag/query_understanding/rf15_planner.py`
- `traffic_rag/query_understanding/rf15_leaf_policy.py`
- `traffic_rag/query_understanding/legal_evidence_profiles.py`
- `traffic_rag/query_understanding/rf15_slot_assistant.py`
- runtime/parser/policy tests.

Việc làm:

1. Nếu legal action/vehicle được nhận diện nhưng không có reviewed
   applicability/profile/direct contract, return `unsupported_scope` trước
   generic retrieval.
2. Nếu thiếu slot quyết định legal band (ví dụ `speed_excess_kmh`, alcohol
   value/unit), return clarify trước retrieval; question phải nêu rõ slot cần
   bổ sung và vài lựa chọn phổ biến khi an toàn.
3. Subtype firewall áp dụng trước LLM fusion; LLM không được đổi subtype đã
   nhận diện thành car/motorcycle.
4. Parser mở rộng alias nhưng không thêm outcome legal mới nếu chưa có profile.
5. Chỉ route `ordinary_direct` khi fixture/source-basis xác nhận đây là câu
   procedure/authority phù hợp, không phải sanction question bị miss parser.

Acceptance M4:

```text
unreviewed legal signal -> answer via generic RAG = 0
missing material speed/alcohol slot -> retrieval/provider calls = 0
unsupported subtype -> retrieval/provider/citations = 0
```

## 6. Profile/corpus work — theo cụm, không vá từng câu

Sau M4, trích riêng case còn fail có `outcome_mismatch`. Mỗi profile mới cần
review record gồm action, actor, vehicle/subtype, required slots, citation
chunk, validity metadata, applicability rationale và adverse tests.

Ưu tiên theo tác động/độ an toàn:

1. **Speed:** canonical band, vehicle, limit/excess value, số bằng chữ, missing
   excess/limit. Không suy ra band từ câu “chạy nhanh”.
2. **Alcohol/drugs:** value, unit (blood/breath), threshold. Missing value/unit
   luôn clarify; value khác profile hiện hữu là unsupported đến khi review.
3. **GPLX:** no-license, wrong class, expiry, actor và vehicle; phân biệt vehicle
   không yêu cầu GPLX.
4. **Passenger/cargo:** `3–9`, số bằng chữ, subject driver/passenger, exception.
5. **Safety/lane/vehicle conditions:** chỉ profile đã có exact chunk;
   car-helmet, inspection/emissions, passenger-role không được generic answer.
6. **Procedure/points/validity:** xây direct-evidence contracts, không ép vào
   sanction profile.

Không thêm profile nếu corpus thiếu chunk hoặc validity metadata có conflict.
Case đó giữ `unsupported_scope`, `clarify`, hoặc `refuse_insufficient_source`
và vào review queue.

## 7. Oracle remediation

Không bulk sửa `expected_outcome` từ kết quả runtime. Mỗi thay đổi oracle cần
source basis + rationale + reviewer decision.

| Cluster | Oracle hành động |
|---|---|
| Exact/validity 20 | đổi sang `bypass_direct`; assert document/location/validity, bỏ leaf expectation |
| Procedure/authority 15 | `ordinary_direct` nếu source basis đủ; nếu không đưa vào unresolved review |
| Multi-action 20 | cập nhật expected `branch_cases`, action/profile set và partial expectation |
| Unreviewed legal action | giữ `unsupported_scope`; không “promote” answer chỉ vì generic retrieval trả prose |
| Missing speed/alcohol | giữ `clarify` và explicit required slot |
| Answer có source verification failed | chỉ giữ `answer` khi reviewer xác nhận exact source basis/corpus supports it |

## 8. Test ladder và thứ tự chạy

### T0 — Unit/deterministic, bắt buộc trước Lab

1. Fixture schema linter (300 rows, unique IDs, source basis, all expected fields
   consumed).
2. Runtime tests cho M2/M3/M4.
3. Planner/parser/profile/audit tests.
4. Offline matrix test: mọi reviewed profile, missing slot, subtype firewall,
   bypass/direct contract và multi isolation.

Không gọi LLM/API ở T0.

### T1 — Targeted live rerun, ưu tiên case lỗi

1. Export ID của 193 fail từ artifact baseline.
2. Chia deterministic theo 3 shard/key; chạy chỉ fail IDs trước.
3. Classify remaining failure theo primary class:
   `fixture_contract`, `runtime_provenance`, `parser_policy`,
   `profile_corpus`, `outcome`, `provider_infrastructure`.
4. Không chạy full 300 khi targeted set còn safety-gate failure.

### T2 — Full live rerun

Chỉ sau T0 pass và T1 không còn safety-gate failure:

```text
python tools/rf15_live_gemini_benchmark.py \
  --fixture C:\PROJECT\GP\data\laws\eval\rf15\fixtures\rf15_v2_corpus_300.jsonl \
  --max-cases 300 --shard-count 3 --shard-index <0|1|2> \
  --base-url http://127.0.0.1:<8911|8912|8913> \
  --rpm 15 --concurrency 1
```

Ba Lab instance phải được khởi động với key index khác nhau. Không log hoặc đưa
key vào report. Aggregate chỉ khi đúng 300 unique fixture IDs.

## 9. Gates nghiệm thu

### Safety (zero tolerance)

```text
invalid_lab_route                         = 0
legal source_verdict=not_required         = 0
unreviewed legal generic answer           = 0
policy-only retrieval/provider/citation   = 0
cross-action or cross-vehicle citation    = 0
profile-citation mismatch                 = 0
single-leaf missing provenance            = 0
exact/validity bypass miss                = 0
```

### Measurement integrity

```text
fixture IDs complete / unique             = 300 / 300
quota/rate-limit errors                   = 0
provider infrastructure failures          = reported separately
fixture fields silently ignored           = 0
corpus fingerprint and runtime commit     = recorded
```

### Quality gate

Không đặt mục tiêu pass rate cố định trước khi M1 loại contract lỗi. Sau M1,
báo cáo bắt buộc cả năm dimension; chỉ nâng pass khi có evidence/policy đúng.
Mọi exception còn lại phải có owner, source basis, decision (`fix`, `oracle`,
`unsupported`) và ngày review.

## 10. Commit, handoff và rollback

1. Commit riêng theo milestone: `fixture-contract`, `rf15-provenance`,
   `rf15-policy`, `profile-review`, `lab-harness`.
2. Không commit artifact live có key/prompt/raw provider payload. Báo cáo phải
   redacted.
3. Sync main runtime sang Lab bằng commit xác định; Lab không chép local changes
   không truy xuất được.
4. Nếu M4 làm tăng `unsupported_scope`, đây là expected safety behavior; không
   rollback chỉ vì answer count giảm. Rollback chỉ khi reviewed answer bị mất,
   cross-citation tăng, hoặc safety gate fail.

## 11. Checklist bắt đầu implementation

- [ ] Freeze baseline artifact và fixture fingerprint.
- [ ] Tạo schema `execution_contract` + linter test trước khi sửa 300 rows.
- [ ] Implement single-leaf provenance/audit và regression test.
- [ ] Implement source-span action ordering và multi action-key assertion.
- [ ] Add legal-signal fail-closed frontier + zero-call tests.
- [ ] Review/update oracle có source basis; không bulk modify outcome.
- [ ] Run T0.
- [ ] Run T1 trên 193 fail IDs với 3 key/shard.
- [ ] Triage còn lại; thêm profile theo review record.
- [ ] Run T2 full 300 and publish redacted aggregate.
