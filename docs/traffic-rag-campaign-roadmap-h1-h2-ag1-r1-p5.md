# Traffic-RAG — Campaign Roadmap & Gate Registry

Ngày lập: 2026-06-27  
Owner kỹ thuật: Technical Owner  
Gold Owner / Final Approver: User  
Trạng thái tổng thể: `H2_completed_keep_frozen_control`

## 1. Mục tiêu của roadmap

File này quản lý chuỗi campaign sau C1/C2:

- `H1` — Fresh Locked Holdout.
- `H2` — Final Retrieval Gate cho C1 `calibrated_doc_guard`.
- `AG1` — Answer Gate cho C1.
- `R1` — Runtime Integration.
- `P5` — Typed Legal-Edge Benchmark.

Nguyên tắc chính:

- C1 chỉ đi theo đường promote: `H1 → H2 → AG1 → R1`.
- P5 là nhánh benchmark graph riêng, không chen vào promotion path của C1.
- C2 đã đóng, không dùng C2 reranker trong H2, AG1 hoặc R1.
- Không tune prompt, threshold, query expansion hoặc retriever trên fresh holdout.
- Fresh holdout chỉ được mở theo protocol đã đăng ký trước.

## 2. Campaign registry

| Campaign | Phụ thuộc | Mục tiêu | Trạng thái/đầu ra |
|---|---|---|---|
| H1 Fresh Locked Holdout | none | Tạo fresh holdout độc lập | `holdout_frozen` |
| H2 Final Retrieval Gate | H1 frozen | Quyết định C1 có pass retrieval gate không | `keep_frozen_control` |
| AG1 Answer Gate | H2 pass | Kiểm tra retrieval tốt hơn có cải thiện answer không | blocked: H2 did not pass |
| R1 Runtime Integration | AG1 pass | Đưa C1 vào API/app có rollback | blocked: AG1 not opened |
| P5 Typed Legal-Edge Benchmark | independent after H1 | Benchmark graph/typed legal edges riêng | `graph_benchmark_promising` hoặc `graph_not_ready` |

Tên `AG1` được dùng thay cho `A1` để tránh nhầm với agent A1 trong H1.

## 3. Thứ tự thực hiện bắt buộc

```text
H1 Fresh Locked Holdout
  ├─ nếu frozen/pass QA → H2 Final Retrieval Gate
  │    ├─ nếu H2 pass → AG1 Answer Gate
  │    │    ├─ nếu AG1 pass → R1 Runtime Integration
  │    │    └─ nếu AG1 fail → giữ C1 research candidate, mở campaign generation riêng
  │    └─ nếu H2 fail → keep frozen BM25/control, không mở AG1 cho C1
  └─ P5 Typed Legal-Edge Benchmark có thể chạy riêng sau H1, không block H2/AG1/R1
```

Không được đảo thứ tự `H2 → AG1 → R1`.

## 4. H1 — Fresh Locked Holdout

### 4.1 Mục tiêu

Tạo fresh holdout độc lập, source-verified, không trùng intent đã tune, đủ dùng cho final retrieval/answer gate.

### 4.2 Trạng thái hiện tại

Tính đến 2026-06-27:

- Đã có 30 candidate cases.
- Gold Owner đã approve 30/30.
- Quota đúng:
  - `single_hop`: 10
  - `multi_hop`: 6
  - `temporal`: 5
  - `adversarial`: 5
  - `refusal`: 4
- QA kỹ thuật đã pass:
  - Không thiếu chunk/citation.
  - Không còn user-facing leak `Corpus/corpus/bộ dữ liệu`.
  - `tests/test_h1_holdout.py` và `tests/test_h1_source_pack.py` pass.
- Chưa được xem là frozen cuối cùng nếu còn thiếu:
  - A3 devil review final.
  - A4 source review final.
  - novelty evidence final.
  - freeze manifest.

File hiện tại:

- `evals/gold/h1/holdout-candidates-gold-owner-approved.yaml`
- `evals/gold/h1/gold-owner-approval-final.yaml`

### 4.3 Ràng buộc

- Không benchmark C1/control trên H1 trong campaign H1.
- Không dùng C1/C2 output, rank, score, failure list để author hoặc sửa câu hỏi.
- Gold Owner là người duy nhất được approve/reject.
- Nếu case bị sửa sau approval/review:
  - bump `case_version`;
  - regenerate checksum;
  - chạy lại novelty/source/devil review cho case đó.
- H1 frozen mới được dùng cho H2.

### 4.4 Test/QA bắt buộc

- YAML parse.
- Exactly 30 cases.
- Quota đúng `10/6/5/5/4`.
- Unique `id`.
- Unique `intent_id`.
- All `split: test`.
- All `review.human_approval: approved`.
- All `expected_citations` tồn tại trong `corpus_v1_chunks.jsonl`.
- All `relevant_chunk_ids` tồn tại trong `corpus_v1_chunks.jsonl`.
- No user-facing leak:
  - `Corpus`
  - `corpus`
  - `bộ dữ liệu`
- Novelty evidence:
  - no exact normalized duplicate;
  - no hard lexical duplicate;
  - semantic evidence attached;
  - all review-band cases adjudicated.
- A3 devil review:
  - no duplicate intent;
  - no overbroad question;
  - no answerability ambiguity that breaks grading;
  - no hidden clue/leak.
- A4 source review:
  - required facts supported;
  - expected answer supported;
  - refusal cases fail closed;
  - no unsupported legal claim.

### 4.5 Exit gate H1

H1 pass khi đồng thời:

- Gold Owner approved 30/30.
- A3 final review passed.
- A4 final source review passed.
- Novelty final passed.
- Manifest SHA-256 generated.
- Holdout status set to `frozen`.

Nếu fail:

- `needs_revision`: sửa case, rerun H1 QA/reviews.
- `insufficient_holdout`: tạo replacement cases theo protocol.

## 5. H2 — Final Retrieval Gate

### 5.1 Mục tiêu

Quyết định C1 `calibrated_doc_guard` có được qua retrieval gate trên fresh holdout không.

### 5.2 Preconditions

- H1 đã frozen.
- Frozen control/BM25 được xác định.
- Candidate C1 config frozen.
- Corpus/index snapshot frozen.
- Gate protocol được pre-register trước khi mở holdout.

### 5.3 H2.1 — Pre-register gate

Technical Owner tạo decision protocol trước khi chạy:

- Candidate: `calibrated_doc_guard`.
- Control: frozen BM25/control hiện hành.
- `top_k = 10`.
- Corpus SHA-256.
- Index SHA-256.
- Candidate config SHA-256.
- Control config SHA-256.
- Threshold config SHA-256.
- Metric definitions:
  - All Recall@10.
  - Chunk Recall@10.
  - Supporting Doc Recall@10.
  - MRR@10.
  - per-case regression.
- SLA:
  - P95 ≤ 100 ms hoặc ngưỡng chính thức hiện hành.
- Zero-regression rule:
  - Không case nào được mất supporting evidence so với frozen control theo tiêu chí đã đăng ký.
- Determinism rule:
  - repeated run same input/config/hash phải ra cùng ranked IDs.
- Quy tắc xử lý data/runtime lỗi:
  - missing gold citation;
  - missing index entry;
  - runtime exception;
  - timeout;
  - corrupted config/hash mismatch.
- Holdout chỉ chạy một lần cho official decision.

### 5.4 H2.2 — Rehearsal không dùng holdout

Chạy command hoàn chỉnh trên Dev/Validation:

- Loader hoạt động.
- Candidate/control dùng cùng input.
- Same corpus/index snapshot.
- Metrics tính đúng.
- Determinism pass.
- Report/log sinh đủ:
  - summary metrics;
  - per-case metrics;
  - latency;
  - config hashes.
- Không ghi nội dung holdout vào debug output.
- Không thay đổi config sau rehearsal nếu không bump hash/protocol.

### 5.5 H2.3 — Freeze manifest

Tạo freeze manifest gồm:

- Git commit.
- Dirty worktree status.
- Corpus SHA-256.
- Index SHA-256.
- Candidate config SHA-256.
- Control config SHA-256.
- Holdout SHA-256.
- Python version.
- Dependency versions.
- OS/runtime info.
- Exact command sẽ chạy.
- Output paths.
- Gate protocol SHA-256.

### 5.6 H2.4 — Official run

Trình tự:

1. Verify all hashes.
2. Verify H1 status frozen.
3. Run frozen control.
4. Run C1.
5. Compute metrics.
6. Export per-case comparison.
7. Export latency report.
8. Export determinism report.
9. Write final decision.

Không được:

- đổi config rồi chạy lại;
- tune threshold;
- loại case sau khi thấy kết quả;
- dùng C2 reranker;
- sửa gold/holdout.

### 5.7 Test bắt buộc

- Unit tests cho metric computation.
- Golden small fixture cho Recall@10/MRR@10.
- Config hash test.
- Determinism test.
- Same input parity test cho control/candidate.
- Missing case fail-closed test.
- Log redaction test.
- CLI smoke test trên Dev/Validation.

### 5.8 Gate H2

C1 pass khi đồng thời:

- Zero regression.
- Recall/MRR đạt ngưỡng đã đăng ký.
- Supporting Doc R@10 không giảm.
- P95 latency đạt SLA.
- Determinism pass.
- Không thiếu case.
- Không runtime error.
- Không hash mismatch.

Kết luận hợp lệ chỉ có:

- `final_retrieval_pass`
- `keep_frozen_control`
- `invalid_run`

Nếu `invalid_run`, chỉ rerun khi nguyên nhân thuộc nhóm lỗi hạ tầng đã định nghĩa trước protocol.

## 6. AG1 — Answer Gate for C1

### 6.1 Mục tiêu

Chứng minh retrieval tốt hơn thực sự cải thiện hoặc ít nhất không làm suy giảm answer quality.

### 6.2 Preconditions

- H2 decision = `final_retrieval_pass`.
- Answer generator frozen.
- Prompt/context policy frozen.
- Evaluation protocol pre-registered.
- Không tune generation trên fresh holdout.

### 6.3 AG1.1 — Retriever adapter

Sửa answer harness để hỗ trợ:

- `bm25_baseline`
- `frozen_control`
- `calibrated_doc_guard`

Không đưa C2 vào danh sách.

Mỗi response phải có metadata:

- retriever name;
- retriever config/hash;
- retrieved document IDs;
- retrieved chunk IDs;
- retrieval latency;
- context builder policy;
- answer generator variant/hash;
- citation sanitizer version;
- refusal policy version.

### 6.4 AG1.2 — Test kỹ thuật

Bổ sung test:

- CLI nhận `--retriever calibrated_doc_guard`.
- Chọn đúng retriever.
- C1 trả về cùng result với cùng input/config.
- BM25 baseline không đổi.
- Citation sanitation vẫn hoạt động.
- Missing retrieval response fail closed.
- Empty context fail closed.
- Retriever metadata được ghi đầy đủ.
- No internal-term leak:
  - `Corpus`
  - internal config names;
  - debug IDs ngoài citation hợp lệ.

### 6.5 AG1.3 — Rehearsal Dev/Validation

Giữ cố định generator, chỉ thay retriever:

- Control → answer generator.
- C1 → same answer generator.

So sánh từng case:

- expected facts;
- citations;
- forbidden claims;
- refusal correctness;
- missing response;
- latency.

Dev/Validation rehearsal phải pass trước khi dùng fresh holdout.

### 6.6 AG1.4 — Official answer gate

Chỉ dùng fresh holdout nếu protocol đã quy định từ đầu.

Trình tự:

1. Verify H2 pass.
2. Verify answer protocol/hash.
3. Run control answer.
4. Run C1 answer.
5. Score per-case.
6. Compare per-case and aggregate.
7. Write final decision.

### 6.7 Test/metrics bắt buộc

- Required fact recall.
- Citation recall.
- Citation precision.
- Forbidden claim rate.
- Refusal accuracy.
- Internal-term leak rate.
- Missing responses.
- End-to-end latency.
- Per-case regression.

### 6.8 Gate AG1

AG1 pass khi đồng thời:

- Required fact recall không regression.
- Citation recall tăng hoặc không giảm.
- Citation precision không giảm.
- Forbidden claim rate = 0 cho claim pháp lý quan trọng.
- Refusal accuracy không regression.
- Internal-term leak = 0.
- Missing responses = 0.
- End-to-end latency đạt SLA.

Kết luận hợp lệ:

- `answer_gate_pass`
- `retrieval_pass_answer_fail`
- `invalid_run`

Nếu H2 pass nhưng AG1 fail:

- giữ C1 là research candidate;
- không promote runtime default;
- mở campaign riêng cho answer generation/context policy.

## 7. R1 — Runtime Integration

### 7.1 Mục tiêu

Đưa C1 vào luồng thực tế có feature flag, observability và rollback BM25.

### 7.2 Preconditions

- H2 pass.
- AG1 pass.
- Runtime contract được review.
- Rollback path BM25 khả dụng.

### 7.3 R1.1 — Runtime contract

Chuẩn hóa interface:

```text
query
  → retriever
  → ranked chunks
  → context builder
  → answer generator
  → citation sanitizer
  → API response
```

Contract tối thiểu:

- Input query schema.
- Retriever output schema.
- Chunk/document ID schema.
- Context builder limits.
- Citation sanitizer rules.
- Error/fallback schema.
- Response metadata schema.

### 7.4 R1.2 — Feature flags

Tối thiểu:

```text
RETRIEVER_VARIANT=bm25_baseline
RETRIEVER_VARIANT=calibrated_doc_guard
```

Yêu cầu:

- BM25 luôn là rollback khả dụng.
- Unknown flag fail closed về safe default hoặc explicit error theo policy.
- Config version được log.

### 7.5 R1.3 — Observability

Log bắt buộc:

- request ID;
- retriever variant;
- config version/hash;
- latency từng bước;
- retrieved document IDs;
- retrieved chunk IDs;
- citation IDs;
- refusal flag;
- error/fallback reason;
- answer generator variant;
- context policy.

Không log:

- dữ liệu nhạy cảm;
- toàn bộ prompt nếu không cần;
- raw user data ngoài policy;
- internal debug trace trong response.

### 7.6 R1.4 — Release sequence

Trình tự:

1. Integration tests.
2. Local smoke tests.
3. API smoke tests.
4. Shadow run.
5. Canary tỷ lệ nhỏ.
6. Monitor latency/error/fallback.
7. Promote default nếu release gate pass.
8. Rollback BM25 nếu vượt ngưỡng.

### 7.7 Test bắt buộc

- Unit tests cho adapter.
- Integration tests query → response.
- Feature flag tests.
- Rollback tests.
- Metadata/logging tests.
- Citation sanitizer tests.
- Refusal safety tests.
- Latency budget tests.
- Smoke tests local/API.
- Canary health checks.

### 7.8 Gate R1

R1 pass khi:

- Integration tests pass.
- API smoke pass.
- Shadow run không có regression nghiêm trọng.
- Canary pass:
  - latency trong SLA;
  - error rate trong threshold;
  - fallback rate trong threshold;
  - no internal-term leak;
  - no citation sanitizer regression.
- Rollback verified.

Kết luận hợp lệ:

- `runtime_default_promoted`
- `canary_failed_rollback_bm25`
- `integration_blocked`

## 8. P5 — Typed Legal-Edge Benchmark

### 8.1 Mục tiêu

Đánh giá graph retrieval bằng benchmark riêng cho typed legal edges, không làm nhiễu promotion của C1.

### 8.2 Preconditions

- Có corpus snapshot rõ ràng.
- Có schema edge typed.
- Có source-verified relation gold.
- P5 không dùng H2/AG1 result để tune graph.

### 8.3 P5.1 — Edge schema

Edge ban đầu:

- `amends`
- `repeals`
- `replaces`
- `implements`
- `references`
- `exception_to`
- `effective_from`
- `effective_to`

Mỗi edge cần định nghĩa:

- source node type;
- target node type;
- direction;
- temporal semantics;
- citation requirement;
- confidence scale;
- invalid/unsupported edge rule.

### 8.4 P5.2 — Gold relations

Mỗi relation cần:

- source node;
- target node;
- edge type;
- effective date;
- supporting citation;
- confidence;
- source verification;
- reviewer;
- version/checksum.

Không chấp nhận relation nếu:

- không có citation;
- chỉ suy diễn từ tên văn bản;
- thiếu direction;
- thiếu effective date khi edge có temporal semantics;
- không phân biệt repeal/replace/amend.

### 8.5 P5.3 — Benchmark

Đo riêng:

- Edge precision.
- Edge recall.
- Relation retrieval Recall@k.
- Temporal validity accuracy.
- Multi-hop path accuracy.
- Unsupported-edge rate.
- Latency.

### 8.6 Test bắt buộc

- Schema validation.
- Edge direction validation.
- Temporal validity fixtures.
- Unsupported-edge negative fixtures.
- Duplicate relation detection.
- Citation existence check.
- Graph query determinism.
- Latency smoke test.

### 8.7 Gate P5

P5 promising khi:

- typed edge precision/recall đạt threshold đã đăng ký;
- temporal validity accuracy cải thiện rõ trên validity cases;
- multi-hop path accuracy cải thiện trên multi-document cases;
- unsupported-edge rate dưới threshold;
- latency trong budget.

Kết luận hợp lệ:

- `graph_benchmark_promising`
- `graph_not_ready`
- `invalid_run`

Chỉ mở graph-runtime campaign nếu P5 = `graph_benchmark_promising`.

## 9. Global no-go rules

Các việc không được làm trong toàn bộ roadmap:

- Không tune trên fresh holdout.
- Không chạy lại official holdout để chọn kết quả đẹp hơn.
- Không dùng C2 reranker.
- Không thay threshold sau khi pre-register gate.
- Không sửa gold sau khi mở official gate, trừ khi invalid run được protocol cho phép.
- Không promote C1 runtime nếu H2 hoặc AG1 fail.
- Không log internal prompt/raw sensitive data ra report hoặc API response.
- Không dùng graph/P5 để can thiệp C1 promotion path.

## 10. Artifact checklist theo campaign

### H1 artifacts

- `campaign-protocol.yaml`
- `access-matrix.yaml`
- `contamination-registry.json`
- `coverage-plan.yaml`
- `question-briefs.yaml`
- `holdout-candidates-gold-owner-approved.yaml`
- `gold-owner-approval-final.yaml`
- `devil-review-final.yaml`
- `source-review-final.yaml`
- `novelty-report-final.json`
- `holdout-freeze-manifest.yaml`

### H2 artifacts

- `h2-gate-protocol.yaml`
- `h2-rehearsal-report-dev-validation.yaml`
- `h2-freeze-manifest.yaml`
- `h2-control-run.jsonl`
- `h2-c1-run.jsonl`
- `h2-per-case-comparison.csv`
- `h2-metrics-summary.yaml`
- `h2-determinism-report.yaml`
- `h2-final-decision.md`

### AG1 artifacts

- `ag1-answer-gate-protocol.yaml`
- `ag1-retriever-adapter-tests.log`
- `ag1-dev-validation-rehearsal-report.yaml`
- `ag1-control-answers.jsonl`
- `ag1-c1-answers.jsonl`
- `ag1-per-case-answer-comparison.csv`
- `ag1-metrics-summary.yaml`
- `ag1-final-decision.md`

### R1 artifacts

- `r1-runtime-contract.md`
- `r1-feature-flag-config.yaml`
- `r1-observability-spec.md`
- `r1-integration-test-report.yaml`
- `r1-smoke-test-report.yaml`
- `r1-shadow-run-report.yaml`
- `r1-canary-report.yaml`
- `r1-release-decision.md`

### P5 artifacts

- `p5-edge-schema.yaml`
- `p5-relation-gold.yaml`
- `p5-source-review.yaml`
- `p5-benchmark-protocol.yaml`
- `p5-benchmark-results.yaml`
- `p5-final-decision.md`

## 11. Current next actions

Immediate next steps:

1. Do not open AG1/R1 for C1 because H2 official decision is `keep_frozen_control`.
2. Keep `bm25_safe_router` / frozen control as retrieval runtime.
3. If continuing research, open a new campaign with new hypotheses on Dev/Validation only; do not reuse H1 to tune.
4. P5 Typed Legal-Edge Benchmark may proceed independently if graph research is desired.
