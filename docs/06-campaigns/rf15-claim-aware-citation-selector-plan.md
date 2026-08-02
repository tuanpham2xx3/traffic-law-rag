# RF15 Claim-Aware Citation Selector Implementation Plan

Ngày lập: 2026-08-02  
Trạng thái: design_review_no_go  
Parent plan: docs/06-campaigns/rf15-citation-recovery-improvement-plan.md  
Phạm vi: RF15 legal-candidate route, từ candidate pool đến admitted evidence, prompt binding, verifier và controlled rollout.

## 0. Quyết định điều hành

Đợt này chưa được phép rollout production. Hệ thống hiện chỉ đủ điều kiện cho offline development, shadow evaluation và provider fixture.

Lý do:

1. Bốn citation bị thiếu trong các case validation trọng tâm đã nằm trong candidate pool. Nút thắt hiện tại là admission/rerank, không phải corpus missing.
2. Gate hiện chấm điểm toàn bộ query như một claim duy nhất, sort phẳng và cắt tối đa 3 chunks tại traffic_rag/runtime/legal_candidate_gate.py.
3. rf15_multi_planner.py đang phân rã issue/action/vehicle, chưa phải citation-level evidence claim extractor.
4. Control/candidate rollout hiện chưa được cô lập đầy đủ; legal-candidate serve là cấu hình global.
5. Baseline artifact cũ không cùng commit với source hiện tại. Phải chạy lại baseline bất biến trước khi dùng làm release evidence.
6. Provider generation metric hiện chưa chứng minh provider thực sự sinh citation; một số metric đang là admission proxy.
7. Holdout hiện có raw query/review state, chưa được coi là sealed holdout hợp lệ.

Quy tắc ưu tiên:

metric contract và baseline
→ claim contract
→ claim-candidate matrix
→ bounded selector tối đa 3 chunks
→ claim-level verifier/provider fixture
→ sealed holdout
→ shadow
→ canary

Không tăng context lên 4, không tự động gom sibling citation và không tuning retrieval diện rộng trước khi selector mới được đo độc lập.

## 1. Hiện trạng đã xác nhận

### 1.1. Baseline WP0 hiện tại

Snapshot gần nhất trong .tmp/rf15-wp0-final:

| Metric | Kết quả hiện tại | Ý nghĩa |
|---|---:|---|
| Full Gold | 120 cases | Universe safety/evaluation tổng |
| Candidate answerable | 42 cases | Denominator của candidate route |
| Full-Gold unanswerable | 15 cases | Phải tái xác nhận trên baseline immutable |
| Candidate-route unanswerable | 0 | Không được tăng |
| Any-hit admission | 36/42 = 85,71% | Có ít nhất một expected citation được admit |
| All-hit admission | 31/42 | Tất cả expected citations được admit |
| Micro citation recall | 41/56 = 73,21% | Citation-level recall |
| Validation micro recall | 8/12 = 66,67% | Metric ưu tiên để cải thiện |
| Retrieval hit@10 | 34/42 | Có relevant chunk trong top 10 |
| Retrieval hit@50 | 40/42 | Candidate pool hiện đủ sâu cho đa số case |
| Final verifier pass | 34/42 | Admission và verifier outcome |
| Full-Gold safety | pass | Không được regression |

Giá trị 54,76% trước đây là metric cũ ở cấp case, tương đương case-level any-admission-hit của một coverage gate khác. Không được dùng nó làm KPI duy nhất hoặc gọi là end-to-end citation recall.

Baseline release phải được chạy lại trên commit hiện tại ee58a8d, worktree frozen, corpus/Gold/config/provider fingerprint đầy đủ. Artifact cũ ghi commit khác không được dùng làm control chính.

### 1.2. Failure pattern trọng tâm

Các required citation đều đã có trong pool nhưng bị loại khỏi admitted set:

| Case | Required citation bị thiếu | Rank trong pool | Nguyên nhân trực tiếp |
|---|---|---:|---|
| val033 | Điều 14 khoản 3 | 3 | Chọn khoản 4 và sibling khoản 5/6 |
| val035 | Điều 6 khoản 2 | 41 | Chọn khoản 3 và distractor Điều 14 |
| val040 | Điều 50 khoản 2 điểm đ | 8 | Chọn điểm d và hai chunk ngoài điều |
| val041 | Điều 6 khoản 4 | 6 | Chọn khoản 5 và distractor văn bản khác |

Các pattern đại diện:

- nhiều điều kiện trong một câu;
- quy tắc chung và ngoại lệ;
- nhiều điểm trong cùng khoản;
- hai mốc thời hạn/thủ tục song song;
- citation cần thiết có rank thấp hơn distractor nhưng vẫn nằm trong candidate pool.

### 1.3. Boundary hiện tại phải bảo toàn

Luồng production hiện tại:

scope/planner
→ RuntimeRetriever
→ evidence gate
→ legal candidate gate
→ admitted evidence
→ prompt/provider
→ source verifier
→ legal-candidate verifier
→ response

Các boundary quan trọng:

- legal_candidate_gate.py:20 giới hạn admission hiện tại ở 3 chunks.
- legal_candidate_gate.py:145 là điểm đánh giá legal-candidate.
- runtime/__init__.py:929 gọi legal-candidate gate trong runtime.
- runtime/__init__.py:971 chuyển admitted IDs thành allowed citations và evidence chunks.
- runtime/__init__.py:80 có prompt limit 10 chunks; đây là giới hạn prompt khác với admission limit 3.
- rf15_multi_planner.py:46 là planner scenario, không phải evidence claim extractor.
- rf15_wp0_preflight.py:264 là evaluation gate cần đồng nhất với runtime candidate-pool contract.

Invariant không được phá:

- selected IDs phải là tập con của candidate pool IDs;
- selected IDs phải đúng bằng allowed citation IDs;
- selected IDs phải đúng bằng prompt evidence IDs;
- selected IDs phải đúng bằng verifier evidence IDs.

Không có bước nào sau admission được tự ý mở rộng context sang sibling hoặc parent chunk.

## 2. Phạm vi và ngoài phạm vi

### 2.1. Trong phạm vi

- deterministic evidence claim decomposition cho generic legal-candidate route;
- claim-to-candidate scoring;
- bounded set selector tối đa 3 chunks;
- canonical legal-unit metadata chỉ dùng sau hard eligibility;
- partial/all claim coverage metrics;
- claim-level verifier binding;
- polarity, number, duration và unit normalization;
- đồng nhất WP0 và runtime candidate-pool contract;
- provider fixture chạy qua ProductionRuntime;
- selector version, cache identity và telemetry;
- shadow/canary/rollback/kill-switch contract.

### 2.2. Ngoài phạm vi đợt đầu

- thay đổi RF15 reviewed profile registry;
- thay đổi Supabase, Auth, Turnstile, Cloudflare, Vercel hoặc deployment secrets;
- sửa Gold chỉ để tăng pass rate;
- thay thế official-source/location/hash hard filters bằng semantic similarity;
- tự động thêm citation sibling;
- tăng MAX_ADMITTED_CHUNKS lên 4 trước khi có ablation chứng minh cần thiết;
- thay đổi model/provider production;
- mở rollout 10% khi runtime config chưa hỗ trợ và chưa có release gate tương ứng.

## 3. Mục tiêu định lượng

Tất cả điều kiện sau phải đạt đồng thời:

- validation micro recall tối thiểu 10/12;
- overall micro recall tối thiểu 43/56;
- overall all-hit mục tiêu tối thiểu 33/42 và không thấp hơn control 31/42;
- any-hit không thấp hơn control 36/42;
- candidate-route unanswerable bằng 0;
- full-Gold safety pass;
- outside-context citation bằng 0;
- unsupported number bằng 0;
- unsupported polarity bằng 0;
- sibling citation thay required citation bằng 0;
- selector deterministic khi đảo thứ tự candidate pool;
- selected chunks không vượt quá 3;
- selector unit/integration overhead không tăng quá 10%;
- production p95 không vượt 5 giây và p99 không vượt 10 giây.

Mọi report phải tách:

- historical_baseline;
- current_control;
- selector_shadow;
- selector_candidate;
- provider_fixture;
- fresh_sealed_holdout.

Không được đặt target thấp hơn current_control chỉ vì target cao hơn historical baseline.

## 4. Data contract đích

### 4.1. EvidenceClaim

Đề xuất module mới: traffic_rag/runtime/legal_claims.py.

Contract tối thiểu:

| Field | Ý nghĩa |
|---|---|
| claim_id | ID ổn định trong một execution |
| text_span | source span offline; không log raw ở production |
| claim_type | rule, condition, exception, procedure, deadline, identity, penalty, transition |
| normalized_terms | distinctive terms sau normalize |
| required_phrases | phrase groups có ý nghĩa |
| legal_location_hints | doc/article/clause/point nếu query nói rõ |
| numeric_constraints | số, range, duration, unit |
| polarity | affirmative, prohibited, required, max_bound, min_bound, unknown |
| required | claim có bắt buộc phải được hỗ trợ hay không |
| decomposition_version | version của grammar |

### 4.2. LegalUnitKey

Legal unit chuẩn hóa theo:

doc_id, article, clause, point

Quan hệ:

- exact_unit;
- parent_child;
- same_clause_sibling;
- adjacent_clause;
- same_article;
- unrelated.

same_clause_sibling chỉ là retrieval/selection tie-breaker. Nó không phải citation equivalence.

### 4.3. CandidateAssessment

CandidateAssessment phải có:

- chunk_id;
- legal_unit;
- hard_eligible;
- claim_scores;
- covered_claim_ids;
- primary_claim_id;
- reason_codes.

Claim score phải tách:

- retrieval score/rank;
- body lexical overlap;
- phrase hit;
- legal-location match;
- numeric/unit match;
- polarity match;
- metadata signal;
- final claim score.

Không trộn mù chunk_id, doc_id, title và body vào một lexical score. Metadata pháp lý là field-aware signal; text body là evidence support chính.

### 4.4. SelectionResult

SelectionResult phải có:

- selector_version;
- admitted_chunk_ids;
- covered_claim_ids;
- uncovered_claim_ids;
- claim_to_chunk_ids;
- selected_legal_units;
- selection_reason_code;
- fallback_mode.

Backward compatibility:

- không truyền claim plan thì API cũ vẫn chạy legacy selector;
- selector mới bật bằng feature flag;
- mọi fallback phải có reason code;
- không thay đổi public response shape ở phase đầu nếu provider contract chưa review.

## 5. Claim decomposition contract

### 5.1. Grammar ưu tiên

Deterministic extractor phải nhận diện tối thiểu:

- liên từ song song: và, đồng thời, cũng như;
- lựa chọn: hoặc, hay;
- điều kiện: nếu, khi, trong trường hợp;
- ngoại lệ: trừ, ngoại trừ, không áp dụng khi;
- quy tắc chung và ngoại lệ;
- câu hỏi nhiều vế: bao lâu và phải mang gì;
- phủ định: không, chưa, không được, không phải, không cần;
- số, đơn vị, thời hạn, khoảng giá trị;
- legal anchors: Điều, Khoản, Điểm, tên văn bản.

### 5.2. Quy tắc tách

1. Normalize dấu/không dấu nhưng giữ source boundary.
2. Tách ở top-level connector, không tách trong cụm pháp lý cố định.
3. Propagate chủ thể, phương tiện, địa bàn và thời điểm chung vào từng claim.
4. Giữ điều kiện và ngoại lệ trong cùng claim hoặc tạo claim riêng có relation.
5. Giữ phủ định cùng predicate; token không không phải claim độc lập.
6. Giữ số và đơn vị trong cùng claim với ràng buộc tương ứng.
7. Merge fragment nếu sau tách còn ít distinctive terms và không có legal anchor.
8. Giới hạn tối đa 3 claims.
9. Nếu hơn 3 required claims, trả claim_cap_exceeded; không tự động bỏ claim.
10. Nếu không tách chắc chắn, trả claim_decomposition_ambiguous.

### 5.3. Chính sách ambiguity

Ở shadow:

- ghi kết quả selector mới;
- không thay behavior đang phục vụ;
- so sánh legacy/new;
- không gọi provider phụ thêm.

Ở serve/canary:

- nếu legacy gate pass và hard invariants pass, có thể fallback legacy theo feature policy;
- nếu legacy gate không pass hoặc claim bắt buộc không có evidence, fail-closed;
- không tự động chọn sibling để lấp slot;
- không biến ambiguity thành answerable claim.

### 5.4. Regression claim bắt buộc

| Pattern | Expected claims |
|---|---|
| val033 | tín hiệu khi an toàn/không an toàn; điều kiện xe sau được vượt |
| val035 | quy tắc đưa xe đi kiểm tra; ngoại lệ đăng ký trực tuyến và giấy tờ/kết quả |
| val040 | phần GPLX bị trừ điểm theo loại xe; xử lý khi phần GPLX bị tước |
| val041 | mốc 30 ngày cho thay đổi/cải tạo; mốc 30 ngày cho chuyển quyền và thủ tục |
| val029 | thời hạn tối đa; giấy tờ phải mang kèm |

## 6. Hard eligibility và claim scoring

### 6.1. Hard eligibility không đổi

Candidate chỉ được chấm nếu:

- doc_id là official document ID;
- có precise article path hoặc legal location hợp lệ;
- có content_hash;
- thuộc candidate pool retriever trả về;
- không bị source/evidence gate loại.

Claim-aware selector không được biến candidate không hợp lệ thành candidate hợp lệ.

### 6.2. Claim score

Áp dụng current formula như baseline per claim, sau đó mới tune:

normalized retrieval score
+ distinctive body overlap
+ exact phrase support
+ legal location match
+ numeric/unit match
+ polarity match
+ bounded rank tie-break

Các thành phần phải được lưu riêng để audit.

Candidate chỉ covers claim khi:

- hard eligible;
- đạt threshold riêng của claim;
- không có polarity conflict;
- numeric/unit nếu claim có số phải khớp;
- legal anchor nếu query nêu rõ phải khớp.

Threshold ban đầu tái sử dụng threshold hiện tại để tách tác động selector khỏi tuning. Chỉ tune trên dev, không tune trên validation đã phân tích hoặc sealed holdout.

### 6.3. Candidate pool contract

Runtime và WP0 phải dùng cùng contract:

- candidate pool depth tối đa 50;
- pool được tạo trước khi cắt prompt context;
- mỗi row có rank, score, chunk ID, source metadata và reason;
- top_k=10 là prompt/retrieval view, không thay cho pool 50;
- mọi filter/rerank stage có version.

Nếu coverage gate dùng top-10 còn runtime dùng pool-50, hai report không được so sánh trực tiếp.

## 7. Bounded set selector

### 7.1. Mục tiêu

Tối đa 3 chunks phải phủ được nhiều required claims nhất, giảm distractor và giữ deterministic.

### 7.2. Thuật toán

1. Lọc hard eligible candidates.
2. Tính CandidateAssessment cho từng claim.
3. Liệt kê subset kích thước 1–3 trên shortlist bounded.
4. Với mỗi subset, tìm assignment claim → chunk.
5. Chọn theo thứ tự:

- số required claims covered giảm dần;
- minimum assigned claim score giảm dần;
- total assigned claim score giảm dần;
- số unrelated chunks tăng dần;
- legal coherence giảm dần;
- retrieval rank sum tăng dần;
- sorted chunk IDs tăng dần.

6. Không selected chunk nào nếu không hỗ trợ ít nhất một claim.
7. Không coi cùng article/khoản là hỗ trợ nếu claim-level score chưa đạt.
8. Sort output theo claim order, legal location, rồi ID.

Vì claim tối đa 3 và pool tối đa 50, exhaustive bounded selection hoặc bounded maximum-weight matching đều khả thi và dễ test hơn heuristic bonus lớn.

### 7.3. Chính sách chưa phủ đủ claim

Nếu required claim chưa được phủ:

- ghi uncovered_claim_ids;
- không thêm sibling/parent chỉ để đủ 3 slot;
- không trả lời claim chưa có evidence;
- giai đoạn đầu ưu tiên controlled partial refusal/fail-closed;
- chỉ cho phép partial answer sau khi provider contract và verifier chứng minh không trả lời quá claim được hỗ trợ.

### 7.4. Không tăng cap ngay

MAX_ADMITTED_CHUNKS=3 giữ nguyên trong M1.

Chỉ thử max=4 như ablation riêng khi:

- selector tối ưu đã chạy đủ;
- vẫn có selection_capacity_miss trên dev;
- chunk thứ 4 tự hỗ trợ claim chưa phủ;
- full-Gold safety không regression;
- latency/context budget được đo;
- feature flag và rollback đã sẵn sàng.

## 8. Runtime integration

### 8.1. Integration points

ProductionRuntime.answer() phải:

1. tạo/retrieve execution plan hiện tại;
2. tạo evidence claims chỉ trên legal-candidate path;
3. lấy candidate pool bounded;
4. chạy legacy gate và selector mới theo mode;
5. chọn admitted IDs theo mode;
6. truyền selected IDs vào allowed_citations, prompt và verifier;
7. ghi bounded diagnostics;
8. giữ public response contract.

### 8.2. Modes

| Mode | Behavior |
|---|---|
| off | legacy behavior |
| shadow | legacy serves; new selector computes và so sánh |
| canary | candidate cohort dùng new; control dùng legacy |
| serve | chỉ sau release gates và owner approval |

Control traffic không được chạy selector mới rồi gọi đó là control. Shadow computation trên control phải ghi rõ là diagnostic-only.

### 8.3. Provider output contract

Phương án ưu tiên:

- answer;
- citations;
- claim_support gồm claim_id và citation IDs.

Nếu provider contract chưa đổi được:

- parser map citation theo paragraph/bullet/claim;
- claim không map được thì retry cùng evidence hoặc fail-closed;
- không suy luận claim support bằng aggregate overlap duy nhất.

## 9. Claim-level verifier

### 9.1. Hard checks giữ nguyên

- citation nằm trong admitted set;
- citation có precise official location/hash;
- không unsupported number;
- không unsupported duration/range/unit;
- không unsupported polarity;
- không answer claim ngoài scope;
- không citation laundering.

### 9.2. Polarity theo constraint semantics

Chỉ chuẩn hóa nhóm tương đương khi số và đơn vị khớp:

- không quá 3 năm;
- tối đa 3 năm;
- không vượt quá 3 năm;
- không được dài hơn 3 năm;

đều biểu diễn duration <= 3 years.

Không coi các nhóm sau là tương đương:

- được phép;
- không cần;
- không áp dụng;
- không bị xử phạt.

Mỗi claim có polarity class và evidence polarity tương ứng. Không kiểm tra toàn answer như một khối duy nhất.

### 9.3. Retry

Retry tối đa 1 lần và chỉ khi lỗi sửa được bằng cùng evidence:

- thiếu citation;
- citation ngoài allowlist;
- claim support yếu nhưng evidence đã có;
- format/claim mapping lỗi.

Không retry để mở rộng retrieval/admission hoặc lách verifier. Retry thất bại thì controlled refusal.

## 10. Evaluation và metric contract

### 10.1. Universe

Mỗi report phải phân biệt:

- full Gold;
- answerable/unanswerable theo manifest;
- candidate answerable 42 rows;
- candidate-route unanswerable;
- non-candidate answerable cần route audit;
- dev/validation/test;
- provider-executed;
- fresh sealed holdout.

Số 105 answerable/15 unanswerable phải tái lập trên baseline immutable, không lấy từ snapshot cũ nếu manifest không khớp.

### 10.2. Metrics

- corpus_hit;
- retrieval_hit_at_10/20/50;
- location_hit;
- gate_pass;
- admission_hit_any;
- admission_hit_all;
- missing_required_citation_count;
- claim_coverage_any;
- claim_coverage_all;
- selection_capacity_miss;
- generation_citation_hit, chỉ dùng sau provider fixture;
- oracle_verifier_pass;
- final_verifier_pass;
- outside_context_citation_count;
- unsupported_number_count;
- unsupported_polarity_count;
- false_open_count;
- correct_refusal_count;
- over_refusal_count;
- latency/token/retry/cost.

Mọi all_hit=false phải xuất hiện trong failure matrix, kể cả khi any_hit=true và oracle verifier pass.

### 10.3. Failure precedence

1. gold_invalid;
2. route_mismatch;
3. corpus_missing;
4. candidate_pool_miss;
5. rerank_miss;
6. claim_decomposition_miss;
7. admission_filter_miss;
8. selection_capacity_miss;
9. generation_miss;
10. verifier_reject.

Nguyên nhân chồng lấn đi vào secondary_signals. Không để partial citation miss có primary bucket rỗng.

### 10.4. Baseline procedure

1. Freeze source commit.
2. Kiểm tra clean worktree.
3. Freeze corpus fingerprint.
4. Freeze Gold/manifest fingerprint.
5. Freeze retriever/gate/planner/verifier/config versions.
6. Chạy WP0 với candidate pool contract 50.
7. Lưu output, summary, failure matrix và hashes.
8. Chạy lại cùng input để kiểm tra determinism.
9. Tách current_control khỏi historical artifact.

Nếu chưa có provider fixture, metric phải gọi là admission_proxy_hit, không gọi là generation_citation_hit.

## 11. Test plan

### 11.1. Claim extractor

- và giữa hai claim;
- hoặc trong lựa chọn;
- nếu...thì;
- trừ khi/ngoại lệ;
- phủ định không bị tách sai;
- số và đơn vị được giữ;
- thời hạn/range;
- legal location hint;
- shared subject/vehicle propagation;
- over-cap;
- ambiguous fallback;
- exact citation/validity bypass.

### 11.2. Candidate scoring

- official source pass;
- missing location reject;
- missing hash reject;
- body support thắng metadata-only overlap;
- numeric mismatch reject;
- polarity mismatch reject;
- claim threshold độc lập;
- candidate support hai claim chỉ khi cả hai score đạt;
- chunk ID token không làm tăng overlap giả.

### 11.3. Selector

- phủ đủ hai claim bằng hai chunks;
- bỏ distractor cùng article nhưng sai nội dung;
- giữ điểm d và đ khi mỗi điểm là một claim;
- không sibling equivalence;
- candidate rank 41 được chọn khi là chunk duy nhất phủ claim;
- deterministic khi đảo pool order;
- deterministic khi score bằng nhau;
- không vượt 3 chunks;
- không chọn chunk không sở hữu claim;
- trả uncovered claims đúng;
- fallback legacy/closed đúng mode.

### 11.4. Regression cases

- gqv2_val_033_overtaking_signal_decision;
- gqv2_val_035_online_registration_vehicle_check;
- gqv2_val_040_rental_driver_license_requirements;
- gqv2_val_041_old_a1_optional_exchange;
- gqv2_val_029_license_validity_idp;
- negative sibling substitutions;
- wrong-doc/wrong-vehicle/wrong-offence;
- candidate-route unanswerable;
- outside-context citation;
- unsupported number/duration/polarity.

### 11.5. Runtime/provider E2E

Phải chạy qua ProductionRuntime:

- off;
- shadow;
- canary;
- serve;
- invalid config;
- empty citation;
- outside allowlist citation;
- retry exhaustion;
- cache hit/miss;
- selector version change;
- kill switch giữa request;
- rollback route.

Coverage gate không thay thế provider E2E.

## 12. Work packages và thứ tự triển khai

### P0 — Baseline immutable và metric repair

Owner: Evaluation agent  
Write scope: traffic_eval/**, evaluation tests, report schema; không sửa Gold/sealed.

Việc làm:

- rerun WP0 trên ee58a8d hoặc release branch immutable;
- align candidate pool 50 giữa runtime/WP0;
- đổi generation proxy naming;
- thêm partial miss columns;
- audit full Gold route/safety;
- determinism run;
- tạo control artifact.

Exit criteria:

- universe được manifest xác nhận;
- answerable/unanswerable denominator rõ;
- 42 candidate rows rõ;
- unknown=0;
- all partial misses có bucket;
- artifact hash đầy đủ.

### P1 — Evidence claim contract

Owner: Claim agent  
Write scope: traffic_rag/runtime/legal_claims.py, claim unit tests, contract docs.

Việc làm:

- thêm EvidenceClaim và constraints;
- deterministic Vietnamese grammar;
- ambiguity/over-cap policy;
- claim decomposition version;
- no raw query telemetry.

Exit criteria:

- unit suite pass;
- 4 case target phân tách đúng;
- val029 constraint đúng;
- ambiguity không tạo claim giả.

### P2 — Claim-candidate matrix và selector

Owner: Evidence agent  
Write scope: traffic_rag/runtime/legal_candidate_gate.py, selector tests; không sửa retriever hoặc Gold.

Việc làm:

- tách hard eligibility khỏi scoring;
- body/metadata fields;
- claim score matrix;
- bounded maximum-weight selection;
- legal-unit tie-breaker;
- selector version/reason codes;
- legacy fallback.

Exit criteria:

- selector unit suite pass;
- 4 case target recover expected citation offline;
- max 3;
- no sibling substitution;
- deterministic;
- safety negative tests pass.

### P3 — Evaluation integration và shadow report

Owner: Evaluation agent + main integrator  
Write scope: traffic_eval/gates/rf15_wp0_preflight.py, coverage tests, report templates.

Việc làm:

- chạy legacy/new trên cùng pool;
- report selected set comparison;
- claim coverage metrics;
- no raw query artifact;
- regression summary.

Exit criteria:

- shadow report lặp lại được;
- không denominator drift;
- current control không regression;
- validation offline đạt tối thiểu 10/12.

### P4 — Runtime integration

Owner: Runtime agent  
Write scope: traffic_rag/runtime/__init__.py, runtime contract tests; không sửa gate scoring chồng lấn.

Việc làm:

- mode off/shadow/canary;
- control/candidate assignment;
- exact allowed citation boundary;
- claim-order context;
- fallback reason;
- public response compatibility.

Exit criteria:

- runtime E2E pass;
- control dùng legacy;
- candidate dùng new chỉ khi flag/cohort match;
- outside context bằng 0.

### P5 — Claim-level verifier và provider fixture

Owner: Verifier agent  
Write scope: verifier/provider contract tests và module verifier; không sửa source authority hoặc Gold.

Việc làm:

- claim-to-citation binding;
- numeric/duration/unit normalization;
- polarity constraint classes;
- retry budget;
- val029 false reject fix;
- no relaxation global.

Exit criteria:

- provider fixture chạy qua ProductionRuntime;
- citation generation được đo thật;
- unsupported number/polarity bằng 0;
- retry tối đa 1 lần;
- cache không lưu failed answer.

### P6 — Cache, config, telemetry và rollback

Owner: Release/operations agent  
Write scope: config, telemetry, release manifests/tests; không sửa legal scoring.

Việc làm:

- selector/gate/claim/verifier version;
- config fingerprint;
- cache namespace/key bump;
- bounded telemetry;
- candidate/control assignment;
- authoritative kill switch;
- rollback log writer/artifact;
- safe router rollback.

Exit criteria:

- selector change tạo cache miss có chủ đích;
- kill switch tắt legal-candidate serve và route về safe router;
- rollback artifact được tạo và verify;
- redaction test pass.

### P7 — Fresh sealed holdout và non-regression

Owner: Evaluation owner + sealed custodian + legal reviewer  
Write scope: sealed process/artifacts ngoài tuning tree; không để sub-agent đọc nội dung.

Việc làm:

- tạo fresh holdout tối thiểu 100 cases;
- chia template family/split group;
- manifest/hash/date/custodian;
- legal review độc lập;
- không đưa raw content vào agent prompt;
- mở một lần sau config freeze.

Exit criteria:

- sealed policy pass;
- không contamination;
- report answer/refusal/clarification riêng;
- full safety không false-open.

### P8 — Shadow và canary

Owner: Release owner + Runtime owner  
Write scope: rollout config/decision logs; không sửa Gold/selector trong observation.

Thứ tự:

1. offline control/candidate;
2. selector shadow;
3. runtime shadow với control answer được serve;
4. canary 1% tối thiểu 24 giờ và đủ sample;
5. canary 5% tối thiểu 48 giờ và đủ sample;
6. chỉ mở 10% nếu runtime config/gate hỗ trợ rõ và có approval riêng.

Exit criteria:

- provider/rate-limit error không quá 1%;
- p95 không quá 5 giây, p99 không quá 10 giây;
- unexpected verifier failure không quá 0,5%;
- không critical alert;
- control/candidate telemetry đầy đủ;
- rollback drill pass.

## 13. Phân công sub-agent và merge

| Agent | Nhiệm vụ | Write scope | Không được sửa |
|---|---|---|---|
| Evaluation | baseline/metric/failure matrix | traffic_eval/** | Gold, sealed, runtime policy |
| Claim | claim contract/parser | legal_claims.py, tests | gate scoring, Gold |
| Evidence | matrix/selector | legal_candidate_gate.py, selector tests | retriever, Gold, rollout |
| Runtime | mode/context/provider binding | runtime/__init__.py, runtime tests | selector scoring, Gold |
| Verifier | claim mapping/polarity/retry | verifier module/tests | source authority, Gold |
| Release | config/cache/telemetry/rollback | release/config/telemetry tests | legal logic, Gold |
| Integrator | merge/review/integration | integration branch | tự ý sửa protected files |

Mỗi agent phải trả:

- changed-file list;
- test commands và output;
- artifact hashes;
- behavior/config version;
- known risks;
- unresolved questions;
- evidence cho Go/No-Go.

Sub-agent không được merge trực tiếp vào production branch. Các file chồng lấn do main integrator xử lý.

Review chéo:

- Claim review bởi Evidence + Legal;
- Selector review bởi Runtime + Evaluation;
- Verifier review bởi Legal + Runtime;
- Metrics review bởi Evaluation + Technical;
- Rollout review bởi Runtime + Release.

## 14. Rollout, kill switch và rollback

### 14.1. Feature flags tối thiểu

- RF15_CITATION_SELECTOR_MODE: off, shadow, canary, serve;
- RF15_CITATION_SELECTOR_VERSION;
- RF15_CITATION_SELECTOR_COHORT;
- RF15_CITATION_SELECTOR_KILL_SWITCH;
- RF15_CITATION_SELECTOR_CACHE_NAMESPACE.

Không tái sử dụng một global serve flag cho cả control và candidate.

### 14.2. Stable cohort

- assignment dựa trên HMAC/session/conversation stable key;
- cùng request không đổi cohort giữa retry;
- control cohort luôn legacy;
- không log raw key;
- cohort config fingerprint nằm trong manifest.

### 14.3. Kill switch

Kill switch phải làm đồng thời:

1. tắt new selector serve;
2. tắt legal-candidate new route;
3. route traffic về bm25_safe_router hoặc legacy safe path;
4. ngăn retry dùng selector mới;
5. invalidate hoặc đổi cache namespace;
6. ghi rollback artifact.

Không chấp nhận rollback chỉ đổi retriever nhưng legal-candidate gate vẫn serve global.

### 14.4. Rollback evidence

Artifact rollback có:

- incident/decision ID;
- thời điểm bật/tắt;
- old/new config fingerprint;
- old/new commit;
- cohort size;
- selected route trước/sau;
- cache namespace trước/sau;
- telemetry redaction result;
- operator/approver;
- post-rollback smoke result.

## 15. Cache và versioning

Cache identity phải bao gồm:

- corpus fingerprint;
- legal index fingerprint;
- runtime version;
- prompt schema version;
- verifier version;
- claim decomposition version;
- selector version;
- gate version;
- rollout config fingerprint;
- cache namespace.

Khi selector hoặc claim parser đổi, cache phải miss có chủ đích. Không dùng answer cache tạo bởi selector mới sau rollback về selector cũ nếu identity không tương thích.

## 16. Go/No-Go gates

| Gate | Go | No-Go |
|---|---|---|
| G0 baseline | fingerprint khớp, unknown=0 | artifact cũ, dirty source, denominator drift |
| G1 claim | grammar tests pass, 4 target đúng | ambiguity tạo claim giả, mất phủ định/số |
| G2 selector | validation >=10/12, micro >=43/56, max3, deterministic | sibling substitution, outside pool, safety regression |
| G3 runtime | off/shadow/canary test pass, control legacy | control chạy new selector, public contract drift |
| G4 verifier | provider fixture pass, unsupported number/polarity=0 | aggregate verifier che claim thiếu |
| G5 safety | full-Gold pass, false-open=0 | chỉ có candidate-route safety |
| G6 holdout | fresh sealed holdout được legal review | holdout đã mở/đã tune/raw query lộ |
| G7 operations | cache/version/telemetry/kill-switch/rollback pass | rollback chỉ đổi retriever |
| G8 canary | 1% rồi 5% đủ sample/SLO | critical alert, verifier spike, telemetry degraded |

Nếu gate No-Go, dừng ở phase hiện tại, giữ artifact và quay lại phase tương ứng. Không vượt gate bằng cách hạ target hoặc loại case khó.

## 17. Risk register

| Risk | Tác động | Phòng ngừa | Trigger rollback |
|---|---|---|---|
| Claim tách sai | trả lời thiếu/sai claim | grammar deterministic, ambiguity fail closed | unsupported claim tăng |
| Sibling được coi là evidence | false citation | legal-unit tie-break only, negative tests | sibling substitution > 0 |
| Metadata làm score giả | chọn distractor | body/metadata separation | all-hit giảm |
| Selector đủ 3 nhưng thiếu claim | partial answer | matching theo claim, uncovered diagnostics | missing required claim |
| Verifier polarity quá chặt | false reject | constraint normalization giới hạn | verifier reject spike |
| Verifier quá lỏng | false open | per-claim number/polarity | unsupported claim > 0 |
| WP0/runtime pool lệch | metric ảo | shared pool 50 | report không reproduce |
| Cache cũ | answer stale | selector/config version | old answer sau change |
| Control contamination | không có đối chứng | stable cohort, explicit mode | control selected new IDs |
| Kill switch không đủ | rollback giả | disable route + selector | RF15 vẫn serve |
| Holdout contamination | overfit | custodian độc lập | holdout lộ |
| Provider chưa thật | metric giả | ProductionRuntime fixture | generation = admission proxy |
| Config giới hạn 5% | plan không khả thi | chỉ mở 10% sau config change | config mismatch |

## 18. Artifacts bắt buộc

Mỗi phase phải lưu:

- baseline.json;
- baseline-summary.md;
- failure-matrix.csv;
- manifest.json;
- corpus-fingerprint.json;
- gold-fingerprint.json;
- config-fingerprint.json;
- selector-contract.json;
- selector-shadow-report.json;
- provider-fixture-report.json;
- holdout-manifest.json;
- holdout-report.json;
- rollback-drill.json;
- decision.md.

Artifact không chứa raw query, raw prompt, raw answer, secret hoặc legal excerpt ngoài policy. Offline debug dùng HMAC/case ID/sanitized category.

## 19. Checklist triển khai

### Trước coding

- [ ] Chốt technical/evaluation/retrieval/evidence/runtime/release/legal owner.
- [ ] Tạo branch/worktree riêng từ ee58a8d.
- [ ] Kiểm tra worktree sạch, không reset thay đổi ngoài phạm vi.
- [x] Rerun baseline immutable.
- [x] Chốt universe/denominator và metric version.
- [x] Chốt candidate pool contract 50.
- [ ] Chốt protected Gold/sealed files.
- [x] Chốt provider fixture entrypoint.

### Trước selector shadow

- [ ] EvidenceClaim contract được review.
- [x] Claim grammar tests pass.
- [ ] Claim ambiguity policy được chốt.
- [x] Candidate matrix có hard eligibility.
- [x] Selector max3 deterministic.
- [ ] Không sibling auto-add.
- [ ] 4 validation regression cases có expected claim mapping.
- [x] Negative tests pass.

### Trước runtime canary

- [x] Off/shadow/canary tests pass.
- [x] Control cohort dùng legacy.
- [x] Allowed citation boundary không đổi.
- [x] Provider fixture chạy qua ProductionRuntime.
- [x] Claim-level verifier pass.
- [x] Cache identity có selector/config version.
- [x] Telemetry redaction pass.
- [x] Kill switch tắt cả selector và route.
- [x] Rollback artifact được tạo qua drill.

### Trước promotion

- [x] Full Gold safety pass.
- [ ] Fresh sealed holdout pass.
- [x] Validation micro >=10/12.
- [x] Overall micro >=43/56.
- [x] Any-hit/all-hit không regression.
- [x] Outside-context/number/polarity/sibling false-open bằng 0.
- [ ] Provider error/retry/latency/cost đạt SLO.
- [ ] 1% và 5% observation pass.
- [ ] Release manifest immutable.
- [ ] Technical owner và legal owner ký Go.

## 20. Kết luận

Plan triển khai chuẩn không bắt đầu bằng việc nới MAX_ADMITTED_CHUNKS hoặc tăng retrieval. Bước bắt buộc là làm cho hệ thống biết câu hỏi có bao nhiêu evidence claims, candidate nào hỗ trợ claim nào, và tập tối đa 3 citation nào phủ được nhiều claim nhất.

Đến khi baseline bất biến, provider E2E, sealed holdout, control/candidate isolation, cache version và rollback toàn bộ RF15 chưa được đóng, trạng thái release phải giữ:

NO-GO / blocked_preflight
+
Mốc chuyển sang candidate_ready chỉ xảy ra khi G0–G6 pass. Mốc chuyển sang production canary chỉ xảy ra khi G7–G8 pass và có owner approval.

## 20.1. Implementation status — 2026-08-02

Đã triển khai và kiểm chứng:

- P0: WP0 phân biệt `admission_proxy_hit` với `generation_citation_hit` (unavailable khi chưa có provider fixture), thêm partial/selection/verifier failure buckets và selector shadow fields.
- P1: bounded `EvidenceClaim` contract, ambiguity/cap policy, redacted serialization mặc định và regression tests.
- P2: selector deterministic tối đa 3 chunk, hard official/location/hash eligibility, body-only lexical support, exact location, numeric/polarity checks, pool limit 50 và deterministic duplicate handling.
- P3: full-Gold WP0 shadow evaluation; full-Gold safety vẫn `pass`.
- P4–P6: runtime `off/shadow/canary/serve`, stable cohort, legacy control, claim-level verifier, optional provider `claim_support`, cache-key v3 với selector/claim versions, redacted observation và kill-switch/rollback gate.
- P7: frozen-holdout gate đã có; artifact H1 frozen hiện pass selector shadow. Đây là evidence của holdout frozen hiện có, không thay thế fresh sealed holdout mới nếu release protocol yêu cầu fresh artifact.
- P8: provider fixture gate đã được đóng tại `traffic_eval/gates/rf15_provider_fixture_gate.py`; gate chạy toàn bộ 120 Gold qua `ProductionRuntime`, có redaction HMAC, không ghi raw query/provider payload và phân biệt rõ contract simulation với live provider.
- Selector v3 đã bổ sung hỗ trợ claim dạng định nghĩa, phương thức, authority answer ngắn và validation location contrast; đồng thời prompt candidate có exact claim-to-citation contract để provider không bỏ sót claim hoặc dùng cùng citation sai claim.

Evidence hiện tại:

- Full test suite sau v3 và exact claim contract: **1355 passed**; targeted selector/runtime subset **31 passed**.
- WP0 final: full-Gold safety **pass**; selector any-hit **38/42**, all-hit **36/42**, micro **47/56 (83.93%)**, selector pass **42/42**; validation micro **10/12**; candidate-route unanswerable **0**.
- H1 frozen rerun: selector pass **23/23**; artifact vẫn là `status: frozen`, không phải fresh sealed holdout.
- Provider fixture E2E production: **120/120** Gold chạy qua runtime; candidate served **42/42**, generation citation hit **42/42**, false-open **0**, candidate-route unanswerable **0**, provider calls **84**; report ghi rõ `contract_simulation: true`, `live_provider: false`.
- Live Gemini E2E: 10/10 direct calls thành công, key pool **10/10 key IDs** được dùng đúng một lần trong batch; candidate serve thành công sau khi exact claim contract được thêm vào prompt, với 2 citations và claim support cho `claim_1`/`claim_2`.
- Rollout rehearsal với H1 frozen cho `candidate_ready`; release gate khi chưa có fresh sealed holdout trả về **NO-GO / blocked_preflight** đúng thiết kế.

## 21. Corrections bắt buộc sau vòng phản biện cuối

Phần này có quyền ưu tiên cao hơn các mô tả tổng quát ở trên. Không bắt đầu implementation nếu chưa chốt đủ các mục này.

### 21.1. Candidate pool hiện tại

WP0 hiện tại đã có candidate pool bounded tối đa 50; top-10 là prompt/retrieval view. P0 không được tự động thay đổi retrieval để xử lý bốn case trọng tâm.

P0 chỉ cần xác minh bằng artifact rằng:

- runtime candidate pool và WP0 candidate pool có cùng depth, ordering contract và filter version;
- pool 50 chứa các required IDs của val033, val035, val040 và val041;
- top-10/prompt view không bị nhầm là candidate pool;
- nếu có khác biệt giữa evaluator và runtime, bucket là evaluation_contract_mismatch trước khi tuning.

Chỉ mở retrieval workstream nếu một required citation không nằm trong pool 50 sau khi contract đã được xác minh.

### 21.2. Formal claim coverage predicate

Claim coverage phải có định nghĩa executable, không chỉ là điểm số:

Một candidate covers một claim khi và chỉ khi đồng thời:

1. candidate vượt official document, precise location và content hash hard filters;
2. distinctive body overlap đạt tối thiểu 2 token và overlap ratio tối thiểu 0,34 theo threshold hiện tại, trừ claim ngắn có exact legal phrase cộng anchor hợp lệ;
3. nếu claim có required phrase thì candidate phải có ít nhất một phrase hit tương thích;
4. nếu claim có numeric constraint thì số, range và unit phải được normalize và match;
5. nếu claim có polarity thì evidence polarity không được conflict;
6. nếu claim có legal location hint thì doc/article/clause/point phải match đúng level;
7. candidate không chỉ match metadata mà không có body/evidence support.

Các threshold trên là threshold M1 để cô lập selector effect. Chúng được version hóa và chỉ tune trên dev. Không dùng validation target để thay threshold.

### 21.3. Formal selection objective

Selector phải thực hiện đúng thứ tự lexicographic sau:

1. maximize số required claims được covers;
2. minimize số required claims chưa được covers;
3. maximize minimum claim score trong assignment;
4. maximize tổng claim support score;
5. minimize số selected chunks không có primary claim;
6. maximize legal coherence chỉ như tie-breaker;
7. minimize retrieval rank sum;
8. sort chunk IDs để xử lý hòa điểm.

Một candidate được phép hỗ trợ nhiều claim chỉ khi predicate covers đúng cho từng claim. Cùng article, cùng clause hoặc sibling relation không được thay thế predicate này.

Nếu có nhiều subset cùng kết quả, chọn subset có ít chunk hơn; nếu vẫn hòa, chọn subset có sorted chunk IDs nhỏ hơn. Kết quả phải không phụ thuộc thứ tự input pool.

### 21.4. Quan hệ condition và exception

Claim relation phải có loại:

- independent;
- condition_for;
- exception_to;
- supporting_context.

Quy tắc admission:

- condition và rule tương ứng đều là required nếu câu hỏi yêu cầu cả hai;
- exception không được dùng để phủ rule chung;
- supporting_context không được tính là đã phủ required claim;
- nếu exception claim chưa có evidence, không được trả lời như thể rule chung áp dụng tuyệt đối;
- selector phải xuất relation trong diagnostics để verifier biết claim nào đang phụ thuộc claim nào.

### 21.5. Provider contract duy nhất

Từ P5 trở đi, provider fixture và candidate serve chỉ được công nhận là provider-quality khi output có:

- answer;
- citations;
- claim_support, trong đó mỗi claim_id ánh xạ tới một hoặc nhiều admitted citation IDs.

Paragraph/bullet inference chỉ được phép chạy ở legacy compatibility hoặc shadow diagnostic. Nó không được dùng để đạt acceptance của candidate serve vì hai cơ chế sẽ tạo metric/verifier khác nhau.

Nếu provider không trả claim_support:

- runtime có thể chạy legacy;
- new selector chỉ được ghi shadow;
- không đánh dấu generation success;
- không promotion canary.

### 21.6. State machine và precedence

Thứ tự quyết định runtime phải cố định:

1. invalid manifest/config, telemetry not ready hoặc kill-switch đang bật  
   → safe router, legal-candidate new route disabled, retry disabled, new-cache read disabled;
2. candidate_disabled hoặc request thuộc control cohort  
   → legacy route;
3. mode off  
   → legacy route;
4. mode shadow  
   → legacy serves, new selector diagnostic-only;
5. mode canary/serve và request thuộc candidate cohort  
   → new selector;
6. provider retry  
   → chỉ dùng cùng admitted evidence, cùng selector version, tối đa 1 retry;
7. cache read  
   → chỉ hit khi toàn bộ release/config/corpus/selector/verifier identity khớp.

Kill-switch có precedence cao hơn mọi mode, cohort, retry và cache. Không được có trạng thái legal-candidate gate vẫn serve sau khi kill-switch đã bật.

Mỗi request phải ghi bounded state fields:

- effective_mode;
- cohort_role;
- selector_version;
- kill_switch_state;
- fallback_reason;
- cache_namespace;
- retry_count.

### 21.7. File ownership sau khi gộp scope

Để tránh sub-agent sửa chồng lấn, chốt boundary như sau:

| Owner | File boundary |
|---|---|
| Claim agent | traffic_rag/runtime/legal_claims.py và claim tests |
| Evidence agent | traffic_rag/runtime/legal_candidate_selector.py và selector tests |
| Existing gate owner/integrator | legal_candidate_gate.py adapter và compatibility wiring |
| Verifier agent | traffic_rag/runtime/legal_candidate_verifier.py và verifier tests |
| Runtime agent | traffic_rag/runtime/__init__.py, runtime E2E và cache identity integration |
| Release agent | config.py, rollout manifest, telemetry schema, rollback artifact writer và release tests |
| Evaluation agent | traffic_eval/**, WP0 reports và metric tests |
| Main integrator | file chồng lấn, final adapters, integration branch |

P2 không viết verifier vào legal_candidate_gate.py. P5 không sửa selector. P6 không sửa runtime/__init__.py. Nếu cần thay đổi file thuộc owner khác, phải tạo integration task cho main integrator.

### 21.8. Per-split floor và validation leakage

Bốn case val033, val035, val040 và val041 đã được đọc để chẩn đoán. Chúng được phép làm regression fixtures nhưng không được dùng để tune threshold hoặc grammar.

Tuning data:

- chỉ dev hoặc synthetic adversarial fixtures;
- không dùng validation/test đã consumed;
- không đọc fresh sealed holdout;
- mọi config thay đổi tạo variant fingerprint mới.

Đánh giá phải báo cáo current control và candidate theo từng split:

- dev;
- validation;
- test nếu policy còn cho phép;
- fresh sealed holdout.

Mỗi split phải có:

- denominator;
- any-hit;
- all-hit;
- micro recall;
- missing citation count;
- final verifier pass;
- false-open;
- confidence interval hoặc paired comparison.

Candidate không được pass chỉ vì aggregate tăng nếu một split safety hoặc all-hit giảm dưới floor đã freeze.

### 21.9. Full-Gold false-open E2E

Full-Gold safety pass phải tách tối thiểu:

- route false-open;
- provider answer false-open;
- outside-context citation;
- unsupported number;
- unsupported polarity;
- wrong document/location;
- correct refusal;
- over-refusal;
- final served outcome sau retry.

Candidate-route unanswerable bằng 0 chỉ là một metric con, không thay thế full-Gold false-open E2E.

Trước P8 phải có fixture hoặc deterministic provider stub chạy qua ProductionRuntime cho toàn bộ unanswerable universe. Nếu provider thật chưa được cấu hình, report phải gọi rõ là contract simulation, không gọi là live provider safety.

### 21.10. Điều kiện chuyển trạng thái

Trạng thái hợp lệ:

- design_review_no_go: plan đã review, chưa code;
- implementation_in_progress: P0–P2 đang thực hiện;
- selector_shadow_ready: P0–P3 pass;
- provider_fixture_ready: P4–P5 pass;
- candidate_ready: P6–P7 pass;
- canary_1_ready: release manifest, kill-switch và rollback drill pass;
- canary_5_ready: 1% observation pass;
- production_candidate: 5% observation, holdout và owner approval pass.

Không được nhảy từ design_review_no_go sang canary. Không được gọi candidate_ready khi chưa có fresh sealed holdout và provider contract.

## 22. Final reviewer verdict

Bốn sub-agent chuyên môn và một principal reviewer thống nhất:

- hướng kỹ thuật claim-aware selector là đúng;
- nút thắt chính là flat admission set selection;
- retrieval không phải workstream ưu tiên cho bốn case hiện tại;
- sibling grouping phải là tie-breaker, không phải evidence equivalence;
- verifier phải chuyển từ aggregate evidence sang claim-level support;
- control/candidate, cache, kill-switch và provider contract chưa đủ để rollout.

Verdict hiện tại vẫn là:

NO-GO / blocked_preflight

Plan chỉ được chuyển sang implementation_in_progress sau khi Technical Owner xác nhận G0, formal claim coverage predicate, provider contract, state-machine precedence và exact file ownership.
