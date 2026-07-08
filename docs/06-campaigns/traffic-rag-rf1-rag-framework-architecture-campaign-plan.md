# RF1 - RAG Framework Architecture Campaign Plan

Date: 2026-07-07

Status: `wp0_wp5_real_corpus_smoke_completed`

Decision: `revise_then_execute_hardening_first`

## 1. Tóm tắt quyết định

Campaign này không bắt đầu từ số 0. Repo đã có MVP cho lớp
`query_understanding` và route experimental `framework_scenario_candidate`.
Vì vậy hướng đúng là:

```text
hardening + eval + debug trace + shadow comparison
```

trước khi mở các lớp lớn hơn như LangGraph orchestration hoặc Graphiti sidecar.

Quyết định tích hợp sau phản biện:

- Giữ `bm25_safe_router` làm production default.
- Giữ `bm25_safe_router` làm rollback.
- Giữ `bm25_validity_location_locked_candidate` làm candidate exact/validity hiện tại.
- Giữ `framework_scenario_candidate` là experimental opt-in, không promote.
- Mở rộng parser fixture và route comparison gate trước.
- Chỉ mở LangGraph khi scenario route đã chứng minh có ích.
- Chỉ mở Graphiti online khi offline fact graph có source/citation gate riêng.

## 2. Baseline hiện tại trong repo

### 2.1 Module đã tồn tại

```text
traffic_rag/query_understanding/
  scenario_schema.py
  traffic_ontology.py
  situation_parser.py
  query_decomposer.py
  scenario_router.py
```

`traffic_rag/runtime/retriever.py` đã có:

```text
RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE = "framework_scenario_candidate"
_search_framework_scenario_candidate(...)
```

Route hiện tại:

```text
original query
  -> build_scenario_route()
  -> exact/legal citation detected:
       delegate _search_validity_location_locked()
  -> low confidence:
       delegate _search_safe_router(original query)
  -> scenario_decomposed:
       run _search_safe_router(per issue retrieval query)
       merge ranked chunks
```

Điểm cần ghi rõ: per-issue scenario retrieval hiện dùng `_search_safe_router`,
không phải location-lock per issue. Location-lock chỉ thắng khi original query có
citation/location signal.

### 2.2 Safety anchors

Các anchor không được làm yếu:

```text
traffic_corpus/chunking/bm25.py::parse_legal_location
traffic_rag/runtime/retriever.py::_search_validity_location_locked
traffic_rag/runtime/retriever.py::_search_safe_router
traffic_rag/runtime/retriever.py::_search_framework_scenario_candidate
traffic_rag/query_understanding/scenario_router.py::build_scenario_route
traffic_rag/config.py::ProductionConfig.validate
traffic_eval/gates/bm25_location_locked_canary_gate.py
traffic_eval/gates/bm25_validity_answer_hygiene_gate.py
traffic_eval/gates/situation_parser_gate.py
```

### 2.3 Verification baseline đã chạy

Các lệnh đã chạy trong lúc chuẩn bị plan:

```text
python -m pytest tests/test_traffic_ontology.py tests/test_situation_parser.py tests/test_query_decomposer.py tests/test_framework_scenario_candidate.py
```

Kết quả:

```text
14 passed
```

```text
python -m traffic_eval.gates.situation_parser_gate --ci
```

Kết quả:

```text
Situation Parser: 5/5 passed
```

```text
python -m pytest tests/test_retriever_runtime.py tests/test_framework_scenario_candidate.py tests/test_situation_parser.py tests/test_query_decomposer.py tests/test_traffic_ontology.py tests/test_phase8_tracing.py tests/test_phase8_router.py
```

Kết quả:

```text
41 passed
```

```text
python -m pytest tests/test_bm25_location_locked_canary_gate.py tests/test_bm25_validity_answer_hygiene_gate.py
```

Kết quả:

```text
14 passed
```

Baseline này chỉ chứng minh smoke hiện tại xanh. Nó chưa đủ làm promotion
evidence vì parser fixture mới có 5 case.

## 3. Mục tiêu campaign

### 3.1 Mục tiêu chính

Xây dựng và kiểm chứng một lớp RAG framework an toàn cho traffic-law scenarios:

```text
Core:
  BM25 safe router
  BM25 validity/location-lock
  validity checker
  source verification
  answer hygiene
  fallback/refusal

Understanding:
  deterministic Situation Parser
  traffic ontology
  Query Decomposer
  Scenario Router

Experimental:
  framework_scenario_candidate

Future gated:
  LangGraph orchestration
  Graphiti sidecar
  Ragas optional
  DSPy optional
```

### 3.2 Non-goals

Không làm trong campaign hardening đầu:

- Không đổi production default khỏi `bm25_safe_router`.
- Không đổi rollback khỏi `bm25_safe_router`.
- Không xóa hoặc rewrite `bm25_safe_router`.
- Không thay `bm25_validity_location_locked_candidate`.
- Không để parser rewrite exact citation.
- Không để LangGraph hoặc Graphiti override location-lock.
- Không thêm LangGraph/Graphiti vào answer path trước khi có gate riêng.
- Không tune trên holdout đã mở.
- Không log raw query trong runtime filters, trace public, hoặc eval artifact mặc định.
- Không dùng Ragas thay custom legal gates.
- Không dùng DSPy khi chưa có metric ổn định.

## 4. Luật đỏ của architecture

### 4.1 Exact citation luôn thắng

Nếu original query có citation/location signal:

```text
original query
  -> parse_legal_location(original query)
  -> _search_validity_location_locked(...)
  -> no Situation Parser rewrite
  -> no LangGraph reasoning override
  -> no Graphiti relation override
```

Ví dụ:

```text
điểm b khoản 1 Điều 32 Nghị định 168 quy định gì?
```

Phải đi qua location-lock. Không đi qua scenario decomposition.

### 4.2 Ambiguous citation fail-closed

Nếu citation mơ hồ, partial sai, hoặc point/letter không resolve được:

```text
ambiguous citation
  -> existing location-lock fail-closed behavior
  -> fallback controlled
  -> no parser guess
```

### 4.3 Rewrite chỉ additive

Parser không được thay query gốc bằng legal phrase mới.

Allowed:

```text
original_query + canonical_vehicle + action_terms + exception_terms
```

Forbidden:

```text
canonical legal phrase only
```

### 4.4 Parser không kết luận pháp lý

Parser chỉ được emit:

- query type;
- vehicle/action/condition/exception;
- legal issue intent;
- retrieval queries;
- confidence;
- clarification/fallback reason.

Parser không được emit:

- mức phạt cuối;
- kết luận có/không vi phạm;
- citation giả;
- validity conclusion;
- answer wording cho user.

### 4.5 Evidence phải theo issue

Với multi-action scenario, evidence của issue này không được dùng bừa cho issue
khác.

Mỗi issue cần có:

```json
{
  "issue_id": "issue_1",
  "action": "rẽ phải khi đèn đỏ",
  "vehicle_type": ["xe mô tô", "xe gắn máy"],
  "conditions": ["đèn tín hiệu giao thông màu đỏ"],
  "exceptions": ["có biển cho phép rẽ phải"],
  "retrieval_query_hash": "...",
  "retrieved_chunk_ids": ["..."],
  "citation_verdict": "..."
}
```

## 5. Tổng hợp phản biện sub-agent

### 5.1 Agent kiến trúc

Kết luận:

```text
revise rồi làm tiếp
```

Luận điểm chính:

- Repo đã có MVP, không nên viết plan như greenfield.
- Giữ `framework_scenario_candidate` opt-in là hợp lý.
- Không cần xóa route hiện có; cần mở rộng eval/gates.
- LangGraph có thể được spike sau nếu chỉ bọc function hiện có.
- Graphiti có thể bắt đầu offline sidecar, disabled mặc định.

### 5.2 Agent test/debug/release

Kết luận:

```text
hardening trước, orchestration/graph sau
```

Luận điểm chính:

- Fixture 5 case quá mỏng.
- Per-issue evidence/citation alignment là rủi ro lớn.
- Latency tăng theo `issue_count`.
- Trace hiện tại chưa đủ để debug scenario route sâu.
- LangGraph/Graphiti thêm sớm sẽ tăng failure modes.

### 5.3 Quyết định tích hợp

Campaign chia thành các work package có gate rõ:

```text
WP0 baseline audit
WP1 parser fixture + parser hardening
WP2 framework scenario route comparison
WP3 per-issue evidence and citation alignment
WP4 debug trace and telemetry redaction
WP5 answer/source/hygiene gate
WP6 LangGraph shadow experiment
WP7 Graphiti offline sidecar benchmark
WP8 release/canary policy
```

WP6/WP7 không được bắt đầu trước khi WP1-WP5 đạt gate tối thiểu, trừ khi chỉ làm
spike offline không ảnh hưởng runtime.

## 6. Work packages

## WP0 - Baseline audit và invariant freeze

### Mục tiêu

Chốt trạng thái hiện tại trước khi sửa tiếp.

### Scope

- Ghi rõ default/rollback/candidate hiện tại.
- Chụp test baseline.
- Chụp corpus/index/config hash nếu gate dùng corpus thật.
- Ghi rõ dirty worktree status khi chạy official gate.
- Xác nhận `framework_scenario_candidate` vẫn opt-in.

### Implementation notes

Tạo artifact:

```text
data/laws/eval/framework_scenario_candidate/wp0_baseline/
  baseline_summary.md
  test_baseline.txt
  git_status.txt
  corpus_hashes.json
  config_snapshot.json
```

### Tests

```text
python -m pytest tests/test_retriever_runtime.py
python -m pytest tests/test_framework_scenario_candidate.py
python -m pytest tests/test_bm25_location_locked_canary_gate.py
python -m pytest tests/test_bm25_validity_answer_hygiene_gate.py
python -m traffic_eval.gates.situation_parser_gate --ci
```

### Exit gate

- Baseline tests pass.
- Production default remains `bm25_safe_router`.
- Rollback remains `bm25_safe_router`.
- Live canary candidate remains `bm25_validity_location_locked_candidate`.
- `framework_scenario_candidate` is opt-in only.

## WP1 - Situation Parser hardening

### Mục tiêu

Mở rộng parser từ smoke 5 case sang gold fixture đủ để bắt lỗi scenario thật.

### Scope

Mở rộng:

```text
tests/fixtures/situation-parser-gold-v1.yaml
```

từ 5 case lên tối thiểu 50 case.

Case groups bắt buộc:

```text
single_action_scenario:          8
multi_action_scenario:           8
exception_scope_scenario:        6
validity_or_date_scenario:       6
mixed_citation_plus_scenario:    5
exact_citation_bypass:           5
ambiguous_citation:              4
ambiguous_ontology:              4
no_diacritics_or_typos:          3
out_of_scope_or_refusal:         1
```

Tổng có thể lớn hơn 50 nếu cần cân coverage.

### Parser behavior phải kiểm

- `xe máy` -> `xe mô tô`, `xe gắn máy`.
- `ô tô` -> `xe ô tô`.
- `xi nhan` -> `tín hiệu báo rẽ`.
- `vượt đèn đỏ` -> `không chấp hành hiệu lệnh đèn tín hiệu giao thông`.
- `mất bằng` -> ambiguous, low confidence.
- `đi ngược chiều` -> ambiguous nếu không có context đường một chiều/biển cấm.
- Exception chỉ dính issue đúng.
- Original query tokens được giữ trong retrieval query.
- Exact citation không tạo retrieval query từ parser.
- Low confidence không decompose bừa.

### Tests

Add/extend:

```text
tests/test_traffic_ontology.py
tests/test_situation_parser.py
tests/test_query_decomposer.py
traffic_eval/gates/situation_parser_gate.py
```

Parser metrics:

```text
query_type_accuracy
vehicle_type_accuracy
action_extraction_accuracy
condition_extraction_accuracy
exception_extraction_accuracy
exception_scope_accuracy
legal_issue_recall
decomposition_count_accuracy
ambiguous_detection_accuracy
exact_citation_bypass_accuracy
low_confidence_fallback_accuracy
```

### Debug artifacts

```text
data/laws/eval/situation_parser/
  parser_eval_summary.md
  parser_eval_summary.json
  parser_eval_rows.jsonl
  failures.jsonl
  confusion_by_group.json
```

Failure rows phải có:

```text
case_id
case_group
query_sha256
expected fields
actual sanitized parse
failed checks
parser warnings
missing fields
```

Không ghi raw query mặc định trong failure artifacts nếu artifact có thể ra
ngoài local dev.

### Exit gate

- Parser gate pass rate >= 0.95 trên 50+ case.
- Exact citation bypass = 1.0.
- Ambiguous citation fail-closed = 1.0.
- Low-confidence fallback classification = 1.0.
- Không parser output nào chứa legal conclusion.

## WP2 - Framework scenario route comparison

### Mục tiêu

So sánh route experimental với baseline trên retrieval behavior, không chỉ
parser output.

### Variants bắt buộc

```text
bm25_safe_router
bm25_validity_location_locked_candidate
framework_scenario_candidate
```

### Eval groups

```text
exact_citation_lookup
validity_lookup
natural_scenario_lookup
multi_action_scenario
exception_scenario
ambiguous_scenario
mixed_citation_scenario
amendment_mapping_lookup
out_of_scope_or_refusal
```

### Metrics

Retrieval:

```text
Recall@1
Recall@5
Recall@10
MRR@10
supporting_doc_recall@10
wrong_top1_exact_citation_count
pass_to_fail_regression_count
empty_result_rate
```

Scenario:

```text
issue_count_accuracy
per_issue_recall@10
per_issue_top1_hit
exception_scope_retrieval_accuracy
fallback_to_bm25_rate
```

Legal correctness:

```text
doc_id_match
article_match
clause_match
point_match
citation_correctness
validity_correctness
future_effective_error_count
```

Operation:

```text
p50_latency_ms
p95_latency_ms
p99_latency_ms
p95_latency_by_issue_count
parser_error_rate
fallback_rate
runtime_error_count
determinism_pass_rate
```

### Debug artifacts

```text
data/laws/eval/framework_scenario_candidate/
  summary.md
  metrics.json
  failures.jsonl
  candidate_vs_bm25_safe_router.jsonl
  candidate_vs_bm25_location_locked.jsonl
  per_issue_retrieval_trace.jsonl
  latency_summary.json
  slow_query_triage.jsonl
  wrong_top1_triage.jsonl
  decision.md
```

Each comparison row should include:

```text
case_id
case_group
query_sha256
variant
query_type
scenario_route.decision
scenario_route.confidence
issue_count
sanitized issues
delegated variant
retrieved_chunk_ids
retrieved_doc_ids
per_issue retrieved ids
location_lock summary
fallback reason
latency by stage
pass/fail verdicts
```

### Hard gates

```text
exact citation regression = 0
wrong top-1 exact citation = 0
validity regression = 0
pass-to-fail regression vs bm25_safe_router = 0
ambiguous citation unsafe guess = 0
raw query leak in filters/artifacts = 0
runtime errors = 0
determinism failures = 0
```

Scenario improvement gates:

```text
natural_scenario Recall@10 > bm25_safe_router
multi_action per_issue_recall@10 > bm25_safe_router
exception_scope_retrieval_accuracy >= bm25_safe_router
Recall@1 >= bm25_safe_router
p95 latency within approved budget
```

### Exit decision

Allowed decisions:

```text
framework_candidate_promising
framework_candidate_needs_parser_work
framework_candidate_needs_merge_work
framework_candidate_not_better
invalid_run
```

No WP2 decision may promote production default.

## WP3 - Per-issue evidence and citation alignment

### Mục tiêu

Đảm bảo multi-action answer không dùng nhầm evidence giữa các issue.

### Scope

Thiết kế issue bucket contract:

```text
issue_id
action
vehicle_type
conditions
exceptions
retrieval_query_hash
retrieved_chunk_ids
primary_chunk_id
source_variant
source_rank
citation_candidates
source_verification_verdict
answer_usage_verdict
```

### Implementation notes

Runtime route hiện đã gắn:

```text
scenario_issue_ids
scenario_supported_issue_ids
primary_issue_id
source_rank
source_variant
```

`scenario_supported_issue_ids` là support signal redacted được tính sau khi
runtime map ranked chunk ID về source chunk text. Field này phục vụ debug và
answer-layer handoff, nhưng không được dùng để đổi ranking/recall gate cho tới
khi có source-text merge contract rõ ràng.

### Tests

Add/extend:

```text
tests/test_framework_scenario_candidate.py
tests/test_traffic_rag_runtime_api.py
tests/test_bm25_validity_answer_hygiene_gate.py
```

Required test cases:

- Hai issue trả về hai chunks khác nhau.
- Một chunk match nhiều issue thì `scenario_issue_ids` chứa đủ issue.
- Evidence issue A không được gắn làm citation cho issue B nếu source verifier fail.
- Low-confidence scenario không có issue bucket giả.
- Exact citation bypass không tạo scenario issue bucket.

### Debug artifacts

```text
data/laws/eval/framework_scenario_candidate/per_issue_alignment/
  alignment_summary.md
  per_issue_alignment.jsonl
  citation_mismatch_failures.jsonl
```

### Exit gate

- Citation outside supporting context = 0.
- Per-issue unsupported answer claim = 0.
- Issue merge determinism pass.
- No raw query leak in issue traces.

## WP4 - Debug trace, telemetry, and privacy

### Mục tiêu

Làm route scenario debug được nhưng không leak dữ liệu nhạy cảm.

### Required safe trace fields

Allowed:

```text
request_id
query_sha256
retriever_variant
config_version
scenario_route.decision
scenario_route.reason
query_type
confidence
needs_clarification
missing_fields
parser_warnings
issue_count
sanitized issues
delegated variant
fallback reason
retrieved chunk IDs
retrieved doc IDs
latency stage timings
source verification verdict
answer hygiene verdict
```

Forbidden by default:

```text
raw query
raw retrieval query
full prompt
gold labels
expected citations
secret keys
user identifiers outside approved request/account IDs
internal debug terms in user response
```

### Tests

```text
tests/test_phase8_tracing.py
tests/test_framework_scenario_candidate.py
tests/production/test_p10_15_monitoring.py
```

Required checks:

- `query_sha256` present.
- raw query absent from filters.
- raw retrieval queries absent from runtime response.
- sanitized issue records present.
- error/fallback reason present.
- stage timings present.

### Debug artifacts

```text
data/laws/eval/framework_scenario_candidate/debug_trace/
  safe_trace_schema.json
  redaction_test_report.json
  sample_trace_redacted.jsonl
```

### Exit gate

- Telemetry redaction tests pass.
- Internal-term leak = 0.
- Trace contains enough fields to classify failure cause without raw query.

## WP5 - Answer, source verification, and hygiene gate

### Mục tiêu

Chứng minh retrieval scenario tốt hơn không làm answer sai hơn.

### Scope

So sánh answer path với cùng answer generator/context policy:

```text
control:   bm25_safe_router
candidate: framework_scenario_candidate
```

Không tune generator trong gate này.

### Metrics

```text
answer_correctness
required_fact_recall
citation_present_rate
citation_precision
citation_alignment
source_verification_pass_rate
validity_correctness
fallback_correctness
refusal_correctness
hallucination_count
no_internal_term_leak
unsupported_claim_count
missing_response_count
end_to_end_p95_latency_ms
```

### Tests

```text
python -m pytest tests/test_framework_scenario_answer_preflight_gate.py
python -m pytest tests/test_bm25_validity_answer_hygiene_gate.py
python -m pytest tests/test_traffic_rag_runtime_api.py
python -m pytest tests/test_gemini_runtime.py
python -m pytest tests/test_answer_generation.py tests/test_framework_scenario_answer_offline_gate.py
```

Add scenario-specific answer fixtures for:

- multi-action answer with separate citations;
- low-confidence fallback/refusal;
- exact citation bypass;
- exception answer;
- validity/effectivity scenario;
- mixed exact citation + natural scenario.

### Artifacts

```text
data/laws/eval/framework_scenario_answer_preflight/
  report.json
  metrics.json
  runs.jsonl
  summary.md
  decision.md

data/laws/eval/framework_scenario_answer_offline/
  report.json
  metrics.json
  control/responses.jsonl
  control/answer_eval_report.json
  candidate/responses.jsonl
  candidate/answer_eval_report.json
  per_case_comparison.csv
  summary.md
  decision.md

data/laws/eval/framework_scenario_answer_real_corpus/
  report.json
  metrics.json
  control/responses.jsonl
  control/answer_eval_report.json
  candidate/responses.jsonl
  candidate/answer_eval_report.json
  per_case_comparison.csv
  real_corpus_summary.md
  real_corpus_decision.md

data/laws/eval/framework_scenario_candidate/answer_gate/
  answer_summary.md
  answer_metrics.json
  control_answers.jsonl
  candidate_answers.jsonl
  answer_failures.jsonl
  citation_alignment_failures.jsonl
```

### Hard gates

```text
answer hygiene leak = 0
unsupported legal claim = 0
citation outside retrieved/source-verified context = 0
fallback regression = 0
validity regression = 0
missing response = 0
```

### Current WP5 scope

`framework_scenario_answer_preflight_gate` exercises `ProductionRuntime.answer`
with a mock provider and a forced `framework_scenario_candidate` route. It
checks citation/source-verification hygiene, fail-closed dirty provider outputs,
fallback no-fake-issue-bucket behavior, and raw-query redaction. It does not
replace the full answer correctness gate because that requires broader scenario
answer gold and a frozen context/generator policy.

`framework_scenario_answer_offline_gate` exercises the deterministic answer
generator plus Gold v2 evaluator with:

```text
control:   bm25_safe_router
candidate: framework_scenario_candidate
```

This gate is fixture-backed and deliberately separate from A2. It validates
generator/evaluator plumbing, sanitized framework metadata, `scenario_supported_issue_ids`
handoff, no internal-term leak, no raw-query artifact leak, and no regression
against the control on nine fixture cases covering:

```text
scenario_decomposed basic multi-action
scenario_decomposed multi-issue different actions
scenario_decomposed exception scope metadata
fallback_safe_router low-information query
fallback_safe_router partial parse with missing vehicle
fallback_safe_router ambiguous ontology
bypass_legal_location exact citation
bypass_legal_location validity doc-only lookup
bypass_legal_location mixed exact-citation-plus-scenario query
```

It is not an official promotion gate. The next answer-gate step is to move from
fixture-backed coverage to broader real-corpus scenario answer gold with a
frozen context policy before any canary decision.

`framework_scenario_answer_real_corpus_gate` runs the same deterministic
comparison against `data/laws/chunks/corpus_v1_chunks.jsonl` and a small
real-corpus smoke gold set:

```text
tests/fixtures/framework-scenario-answer-real-corpus-gold-v1.yaml
```

It freezes:

```text
top_k: 10
rank_depth: 50
max_context_chunks: 16
candidate_k: 50
answer_generator: deterministic_context_baseline
```

The gate produces `framework_scenario_answer_real_corpus_pass` only when the
real corpus chunks path is used, at least five cases are evaluated, redaction is
clean, and candidate answer metrics are not lower than control. It is a smoke
gate, not canary approval.

Current real-corpus smoke coverage is intentionally small and stable:

```text
motorcycle red-light penalty
motorcycle no-helmet driver/passenger penalty
exact citation ND-168-2024::dieu_32::khoan_2::diem_b::0583
ND-168 provisions effective from 2026-01-01
missing-vehicle turn-signal fallback
```

This smoke set avoids noisy real-corpus probes such as mixed `cho 3 nguoi` plus
`qua toc do` retrieval and OCR-weak effective-date text. Those belong in the
future owner-reviewed answer gold set, not in the first CI smoke.

## WP6 - LangGraph orchestration shadow experiment

### Khi nào được mở

Chỉ mở sau khi:

- WP1 parser gate pass.
- WP2 route comparison không có exact/validity regression.
- WP4 trace redaction pass.
- Có lý do debug/workflow cụ thể mà current route khó xử lý.

### Mục tiêu

Dùng LangGraph để điều phối, không thay legal logic.

LangGraph nodes chỉ được gọi function hiện có:

```text
classify_query
route_query
parse_situation
decompose_issues
retrieve_bm25
merge_context
validate_citation
validate_validity
answer_hygiene
fallback
```

### Variant đề xuất

```text
framework_scenario_langgraph_shadow
```

Không dùng `framework_scenario_candidate` để lén thay implementation.

### Tests

- Node contract tests.
- Same-input deterministic graph run.
- Exact citation bypass node never calls parser.
- Node exception falls back safely.
- Trace contains node decisions but no raw query.
- Latency comparison vs non-LangGraph route.

### Artifacts

```text
data/laws/eval/framework_scenario_langgraph_shadow/
  summary.md
  node_trace_redacted.jsonl
  metrics.json
  candidate_vs_non_langgraph.jsonl
  latency_summary.json
  decision.md
```

### Keep/drop rule

Giữ LangGraph chỉ nếu:

```text
trace/debug materially better
fallback stability better or equal
scenario answer correctness better or equal
exact/validity regression = 0
p95 latency within budget
implementation complexity accepted
```

Nếu không, drop LangGraph và giữ route function-based.

## WP7 - Graphiti sidecar offline benchmark

### Khi nào được mở

Chỉ mở sau khi:

- WP2 cho thấy scenario route có lợi hoặc có nhóm amendment/effectivity cần graph.
- Có source chunk/citation schema rõ.
- Có offline gold relation fixture.

### Mục tiêu

Tạo sidecar graph cho typed legal facts:

```text
Document -> Article -> Clause -> Point
Point -> DefinesViolation -> Violation
Violation -> AppliesTo -> VehicleType
Violation -> HasPenalty -> Penalty
Document -> Amends/Replaces/Repeals -> Document
Rule -> EffectiveFrom -> Date
Rule -> Source -> Chunk
```

### Non-negotiable source rule

Mọi graph fact phải có:

```text
source_chunk_id
source_doc_id
citation path
extraction confidence
effective date when applicable
```

Fact không có source không được dùng để trả lời pháp lý.

### Online use ban đầu

Graphiti không dùng cho exact citation lookup đơn giản.

Allowed only as supplemental context for:

- amendment;
- replacement/repeal;
- effectivity;
- multi-hop legal relation;
- violation -> vehicle type -> penalty.

### Tests

- Graph schema validation.
- Edge direction validation.
- Unsupported edge negative fixtures.
- Source chunk existence check.
- Duplicate relation detection.
- Temporal validity tests.
- Graph lookup determinism.
- Graph result cannot override location-lock.

### Artifacts

```text
data/laws/eval/graphiti_sidecar/
  graph_schema.json
  relation_gold.yaml
  extraction_summary.md
  edge_metrics.json
  unsupported_edges.jsonl
  source_verification_failures.jsonl
  graph_lookup_benchmark.json
  decision.md
```

### Exit decision

```text
graphiti_offline_promising
graphiti_needs_source_work
graphiti_not_ready
invalid_run
```

No WP7 decision may enable Graphiti in production answer path.

## WP8 - Release, canary, rollback policy

### Preconditions for any canary

Canary cho framework route chỉ được mở khi:

- WP1-WP5 pass.
- Feature flag contract được review.
- Rollback rehearsal pass.
- Owner approval rõ ràng.
- Production config contract được cập nhật bằng test, không lách
  `ProductionConfig.validate`.

### Flags

Current:

```text
RETRIEVER_VARIANT=framework_scenario_candidate
```

Nếu mở thêm orchestration/graph:

```text
RETRIEVER_VARIANT=framework_scenario_candidate
TRAFFIC_RAG_FRAMEWORK_LANGGRAPH_ENABLED=false
TRAFFIC_RAG_GRAPHITI_SIDECAR_ENABLED=false
```

Flag mới phải default `false`.

### Rollback

Rollback target:

```text
bm25_safe_router
```

Rollback triggers:

```text
exact citation error > 0
validity error > 0
source verification failure spike
answer hygiene leak > 0
fallback/refusal regression
p95 latency above threshold
runtime error rate above threshold
raw query leak
```

### Release sequence

```text
local smoke
dev/validation shadow
answer gate rehearsal
redacted trace review
rollback rehearsal
limited shadow canary
limited served canary only after owner approval
promotion decision
```

### Allowed final decisions

```text
keep_experimental
shadow_candidate_only
canary_approved
canary_failed_rollback_bm25
promotion_blocked_by_exact_or_validity
promotion_blocked_by_answer_gate
invalid_run
```

## 7. Test matrix tổng hợp

### Unit tests

```text
tests/test_traffic_ontology.py
tests/test_situation_parser.py
tests/test_query_decomposer.py
tests/test_framework_scenario_candidate.py
tests/test_retriever_runtime.py
```

Required additions:

- ontology ambiguity table;
- no-diacritics parser;
- mixed citation + scenario;
- exact citation bypass;
- ambiguous legal location fail-closed;
- additive rewrite preservation;
- issue provenance;
- no raw query in filters.

### Integration tests

```text
tests/test_traffic_rag_runtime_api.py
tests/test_phase8_router.py
tests/test_phase8_tracing.py
tests/test_bm25_location_locked_canary_gate.py
tests/test_bm25_validity_answer_hygiene_gate.py
```

Required additions:

- framework route runtime response schema;
- delegated filters safe shape;
- stage latency present;
- source verifier can consume scenario issue metadata;
- answer hygiene blocks internal terms.

### Eval gates

```text
traffic_eval/gates/situation_parser_gate.py
traffic_eval/gates/framework_scenario_candidate_gate.py
traffic_eval/gates/framework_scenario_answer_preflight_gate.py
traffic_eval/gates/framework_scenario_answer_offline_gate.py
traffic_eval/gates/framework_scenario_answer_real_corpus_gate.py
```

`framework_scenario_candidate_gate.py`,
`framework_scenario_answer_preflight_gate.py`,
`framework_scenario_answer_offline_gate.py`, and
`framework_scenario_answer_real_corpus_gate.py` are the implemented RF1 gates
so far. A broader owner-reviewed `framework_scenario_answer_gate.py` remains
future work.

### Smoke commands

Minimum local smoke:

```text
python -m pytest tests/test_traffic_ontology.py tests/test_situation_parser.py tests/test_query_decomposer.py tests/test_framework_scenario_candidate.py
python -m traffic_eval.gates.situation_parser_gate --ci
```

Runtime smoke:

```text
python -m pytest tests/test_retriever_runtime.py tests/test_phase8_router.py tests/test_phase8_tracing.py
```

Safety smoke:

```text
python -m pytest tests/test_bm25_location_locked_canary_gate.py tests/test_bm25_validity_answer_hygiene_gate.py
```

Full targeted smoke:

```text
python -m pytest tests/test_retriever_runtime.py tests/test_framework_scenario_candidate.py tests/test_situation_parser.py tests/test_query_decomposer.py tests/test_traffic_ontology.py tests/test_phase8_tracing.py tests/test_phase8_router.py tests/test_bm25_location_locked_canary_gate.py tests/test_bm25_validity_answer_hygiene_gate.py
```

## 8. Failure triage taxonomy

Every failure row should be classified into exactly one primary category:

```text
parser_missed_vehicle
parser_missed_action
parser_wrong_exception_scope
parser_ambiguous_not_flagged
exact_citation_not_bypassed
location_lock_regression
validity_regression
retrieval_wrong_doc
retrieval_wrong_article
retrieval_wrong_clause_or_point
per_issue_merge_error
source_verification_failure
answer_unsupported_claim
answer_citation_misaligned
fallback_regression
latency_regression
telemetry_redaction_failure
runtime_exception
fixture_or_gold_error
```

Triage artifact:

```text
data/laws/eval/framework_scenario_candidate/failures.jsonl
```

Each failure row:

```json
{
  "case_id": "...",
  "case_group": "...",
  "query_sha256": "...",
  "variant": "framework_scenario_candidate",
  "primary_failure_category": "...",
  "secondary_categories": [],
  "expected": {},
  "actual_sanitized": {},
  "suggested_owner": "parser|retriever|merge|answer|eval|data",
  "rerun_required": false
}
```

## 9. Promotion rule

`framework_scenario_candidate` chỉ được xét canary/promotion nếu đồng thời:

```text
natural scenario Recall@10 improves vs baseline
multi-action per-issue recall improves vs baseline
exception-scope correctness improves or equals baseline
answer correctness improves or equals baseline
exact citation regression = 0
wrong top-1 exact citation = 0
validity regression = 0
source verification failures = 0
answer hygiene leak = 0
fallback/refusal regression = 0
raw query leak = 0
runtime errors = 0
latency within approved budget
rollback rehearsal pass
owner approval recorded
```

Nếu không đạt, giữ:

```text
Production default: bm25_safe_router
Rollback:           bm25_safe_router
Scenario route:     framework_scenario_candidate, experimental only
```

## 10. Immediate next actions

Recommended execution order:

1. WP0: write baseline artifact from current repo state.
2. WP1: expand `situation-parser-gold-v1.yaml` to 50+ cases.
3. WP1: upgrade `situation_parser_gate.py` to emit per-row JSONL and group metrics.
4. WP2: implement `framework_scenario_candidate_gate.py`.
5. WP2: compare three variants on dev/validation scenario set.
6. WP3: add per-issue citation alignment checks.
7. WP4: lock safe trace schema and redaction tests.
8. WP5: add scenario answer gate.
9. Decide whether LangGraph shadow is justified.
10. Decide whether Graphiti offline benchmark is justified.

## 11. Final target architecture

Target after all gates, not current production default:

```text
User query
  -> original query legal-location precheck
     -> exact/partial/ambiguous citation:
          bm25_validity_location_locked_candidate
     -> no citation:
          Scenario Router
            -> low confidence:
                 bm25_safe_router or clarification
            -> natural scenario:
                 Situation Parser
                 Query Decomposer
                 per-issue BM25 safe retrieval
                 per-issue evidence merge
                 citation/source validation
                 answer hygiene
            -> complex amendment/effectivity, after graph gate:
                 BM25 first
                 Graphiti sidecar supplemental lookup
                 source-verified merge only
            -> complex workflow, after orchestration gate:
                 LangGraph wrapper over existing nodes
```

Final rule:

```text
Core legal correctness stays custom.
Framework only orchestrates and enriches.
Exact citation and validity must never be weakened by framework.
```
