# Kế hoạch hoàn tất RF15 và rollout có kiểm soát trên Public Demo

Ngày lập: 2026-07-29

Nhánh nguồn hiện tại: `demo/no-auth-ip-history`

Trạng thái: `READY_FOR_EXECUTION_RF15_OFF`

Mục tiêu tài liệu: biến RF15 từ code/benchmark thử nghiệm thành một release có
thể tái lập, có legal evidence, có shadow/canary thật, có kill switch và cuối
cùng phục vụ toàn bộ **eligible reviewed RF15 scope** trên Public Demo.

## 0. Kết luận điều hành

Không được bật `TRAFFIC_RAG_RF15_ENABLED=true` trực tiếp trên Public Demo ở
trạng thái hiện tại.

Lý do:

1. Runtime live đang dùng `bm25_safe_router`; RF15 tắt.
2. Targeted suite hiện là `86 passed, 9 failed`.
3. Release preflight bị chặn bởi `fixture_hash_mismatch` và
   `contract_hash_mismatch`.
4. `canary_authorized=false`; chưa có sealed holdout, live rollback drill và
   release-owner approval.
5. `TRAFFIC_RAG_RF15_SHADOW_MODE` được đọc vào `RF15Flags` nhưng chưa điều khiển
   request flow. Bật `RF15_ENABLED` hiện tác động trực tiếp tới intake, router và
   runtime; đây chưa phải shadow/canary.
6. Artifact Lab `300/300` thuộc một commit/corpus/runtime tuple riêng. Nó là
   baseline có giá trị, không tự động chứng minh branch demo hiện tại sẵn sàng.

Quyết định triển khai:

- Giữ Public Demo trên `bm25_safe_router` cho tới khi M0–M8 pass.
- RF15 core và RF15 LLM Slot Assistant là hai rollout riêng.
- Slot Assistant mặc định `off`; chỉ lên `shadow` sau khi RF15 deterministic core
  đã ổn định.
- Không hạ tiêu chuẩn verifier/provenance để làm test xanh.
- Không copy trực tiếp file dirty/untracked từ `GP-rag-lab`.

## 1. Định nghĩa “done RF15”

### 1.1 Engineering done

- Targeted RF15, production regression và full suite đều không còn failure.
- Fixture/contract 300 case được review và pin hash đúng.
- Release preflight tái lập được trên clean checkout Windows và Linux.
- API intake, scenario router và runtime dùng cùng một quyết định RF15 cho mỗi
  request.
- Có bốn mode thật: `off`, `shadow`, `canary`, `serve`.
- Kill switch đưa mọi request về safe router trong tối đa 5 phút.

### 1.2 Evidence done

- Dev fixture 300/300 pass trên đúng release tuple.
- Sealed holdout tối thiểu 100 query mới pass đúng một lần.
- Không có cross-leaf/cross-vehicle citation leakage.
- Không có policy-only retrieval/provider call/citation.
- Corpus, profile registry, fixture, contract, prompt/model config và Git commit
  đều được pin trong release manifest.

### 1.3 Rollout done

- Shadow, Canary-1, Canary-2, Limited và Review đạt đủ thời gian, sample count và
  SLO.
- Legal owner và release owner phê duyệt artifact cụ thể.
- RF15 phục vụ 100% request thuộc **eligible reviewed RF15 scope**.
- Exact citation/validity protected route, non-legal route và unsupported legal
  scope vẫn giữ policy riêng; không ép mọi traffic qua RF15.

## 2. Baseline đã xác minh

| Hạng mục | Trạng thái 2026-07-29 | Ý nghĩa |
| --- | --- | --- |
| Public runtime | `traffic-rag-production-runtime-v5` | Runtime hiện hành |
| Default retriever | `bm25_safe_router` | Control và rollback |
| Candidate retriever | `routed_intent_rerank` | Không đồng nghĩa RF15 enabled |
| Router | `rule_router` | Production invariant |
| RF15 flag live | `enabled=false` | Chưa phục vụ RF15 |
| RF15 targeted suite | `86 passed, 9 failed` | Chưa đạt engineering gate |
| Production suite | `338 passed` | Baseline phải được giữ |
| Preflight subgates | execution/profile/disposition pass | Nền deterministic có sẵn |
| Release manifest | `release_state=preflight_only` | Chưa authorize canary |
| Manifest hashes | CRLF-era hashes, files hiện là LF | Metadata drift; semantic subgates vẫn pass |
| Clean holdout | chỉ có review template | Chưa có sealed approved holdout |
| Public identity | IP+device-cookie HMAC | Có thể dùng làm sticky cohort, không dùng raw IP |
| Lab HEAD | `00f1864`, dirty, không upstream | Không phải release source |
| Lab benchmark | 300/300, 3×100 | Có giá trị đo lường nhưng không tái lập release |

Chín failure hiện tại:

1. `test_checked_in_release_manifest_passes_preflight`.
2. Slot Assistant áp dụng vehicle có source span.
3. Multi-issue red-light + turn-signal dùng shared vehicle cases.
4. Passenger-count + red-light giữ hai legal issues.
5. Speeding thiếu band trả partial clarification.
6. Resume chỉ chạy pending leaf.
7. Slot Assistant bổ sung missing action có source span.
8. Rule parser đã đủ action thì không gọi Slot Assistant.
9. Partial result chỉ giữ citation của verified leaf.

Tám runtime failure đều có cùng nguyên nhân stale test evidence:
`StubRetriever` trả `chunk-1`/`Context`, trong khi closed-profile filter và
verifier mới yêu cầu citation thuộc reviewed evidence profile. Real/profile
safety regressions hiện pass `12/12`; vì vậy hướng sửa chính là đưa test fixture
về đúng leaf contract, không bỏ action/profile audit.

Preflight mismatch đã được xác định là EOL metadata drift:

- candidates LF SHA-256:
  `e93eba21394a4132d6496e47a2c2dd32e6976d98d9a821efaa52116d5afa9fe8`;
- contract LF SHA-256:
  `284c2891e53f2215e08592ddeabf50a60a2ab92438e36b73290ac0ac55b2928d`;
- hai hash đang pin trong manifest là hash của cùng nội dung khi chuyển LF sang
  CRLF.

Không có bằng chứng semantic rows bị drift; vẫn phải đối soát 300 ID/sidecar
trước khi regenerate manifest.

Artifact Lab `rf15-v2-contract-full-300-postfix-20260714` đã được audit:

- 300 unique IDs khớp candidate/contract;
- 300 pass, 0 fail;
- 99 provider calls, 120 retrieval calls;
- 0 provider/rate error, 0 citation-profile mismatch;
- p50 938 ms, p95 1.219 ms, p99 1.437 ms;
- commit ghi nhận `00f1864`, nhưng `dirty=true`;
- artifact untracked và không pin hash của dirty patch;
- Lab hiện không chứa chính fixture/contract 300 đã dùng để chạy.

Audit-only deterministic tree hash của 12 final benchmark files là
`c4e56a3371ae17324a598a760c4478befe8fe7b598ee905aba37b11490948e54`;
hash này chưa được commit/ký và chỉ dùng đối chiếu, không phải release approval.

Corpus fingerprint `d444...` của run cũ dựa trên path/size/mtime, không phải hash
nội dung nên không portable. Audit-only content-tree SHA của năm corpus files là
`4536b1d7089fe061fb8c8407f795cff90b366a690a818aac61368fa68d61a97c`; release
mới phải tạo lại content hash bằng tool được commit, không lấy audit hash này làm
approval tự động.

## 3. Invariant không được phá

1. LLM không quyết định legal profile, penalty band, applicability hoặc citation.
2. Exact citation, validity/date và jurisdiction chạy trước RF15 branching.
3. Một answer leaf phải có:
   - action;
   - evidence profile;
   - focused query hash;
   - retrieval trace;
   - source verdict;
   - citation riêng;
   - action-evidence verdict;
   - isolation audit.
4. Leaf `clarify`, `not_applicable`, `unsupported_scope` có 0 retrieval, 0
   provider call và 0 citation.
5. Citation không được mượn giữa sibling leaf hoặc vehicle family.
6. Partial answer chỉ render verified leaf; unresolved leaf giữ clarification
   riêng.
7. Raw IP, prompt, answer, cookie, Turnstile token, provider payload và API key
   không được ghi vào rollout evidence.
8. `bm25_safe_router` luôn là rollback route.
9. Schema/history change phải additive và backward-compatible với release trước.
10. Một benchmark chỉ hợp lệ khi commit sạch, corpus/profile/config fingerprint
    khớp manifest.

## 4. Kiến trúc rollout đích

```mermaid
flowchart LR
    A[Public request] --> B[Exact citation / validity bypass]
    B -->|protected route| P[Location-locked safe flow]
    B -->|ordinary request| C[RF15 assignment once]
    C -->|off / control| S[BM25 safe router]
    C -->|shadow| H[Deterministic RF15 plan + safe telemetry]
    H --> S
    C -->|canary eligible| R[RF15 leaf policy and execution]
    C -->|serve eligible| R
    R --> V[Per-leaf source/action verifier]
    V -->|pass| O[Answer or partial clarification]
    V -->|fail| F[Fail closed]
    K[Kill switch] --> S
```

Assignment phải được tạo đúng một lần tại API boundary và truyền xuyên suốt
intake → clarification → runtime. Không để `app.py`, `scenario_router.py` và
`ProductionRuntime.answer()` tự đọc env rồi quyết định độc lập.

## 5. Chiến lược branch, worktree và commit

Khi bắt đầu implementation:

```powershell
git -C C:\PROJECT\GP-demo-no-auth worktree add `
  -b feat/rf15-production-completion `
  C:\PROJECT\GP-rf15-completion `
  demo/no-auth-ip-history
```

Không sửa trực tiếp:

- `C:\PROJECT\GP` — WIP production cũ;
- `C:\PROJECT\GP-rag-lab` — Lab đang dirty và có artifact chưa review;
- Public Demo env — giữ RF15 off cho tới M8.

Commit bắt buộc theo mốc:

1. `test(rf15): freeze completion baseline`
2. `fix(rf15): restore action-scoped leaf verification`
3. `data(rf15): reconcile reviewed contract manifest`
4. `feat(rf15): add real shadow and canary assignment`
5. `feat(rf15): add safe rollout observability`
6. `test(rf15): seal release gates and holdout protocol`
7. `deploy(rf15): add guarded demo rollout controls`
8. `docs(rf15): record final release evidence`

Không gộp runtime fix, fixture review và deploy config vào một commit.

## 6. Dependency graph

```mermaid
flowchart TD
    M0[M0 Freeze baseline] --> M1[M1 Classify and close 9 failures]
    M1 --> M2[M2 Reconcile fixture contract manifest]
    M2 --> M3[M3 Real off shadow canary serve modes]
    M3 --> M3A[M3A Demo clarification lifecycle]
    M3A --> M4[M4 Safe telemetry alerts and kill switch]
    M4 --> M5[M5 Deterministic and full regression closure]
    M5 --> M6[M6 Freeze candidate and rerun 300]
    M0 --> H0[Pre-register sealed holdout protocol]
    H0 --> M7[M7 Open sealed holdout once]
    M6 --> M7
    M7 --> M8[M8 Authorize exact release tuple]
    M8 --> M9[M9 Public shadow]
    M9 --> M10[M10 1% 5% 10% canary]
    M10 --> M11[M11 Review and eligible-scope default]
```

Planning estimate, không phải release promise:

- engineering closure M0–M8: khoảng 7–12 ngày làm việc nếu legal input sẵn;
- public observation M9–M11: tối thiểu 18 ngày;
- tổng thời gian dài hơn nếu legal review hoặc candidate-served sample chưa đủ.

## 7. Milestone chi tiết

### M0 — Isolate, freeze và lập failure ledger

Việc làm:

1. Tạo worktree/branch riêng như mục 5.
2. Ghi lại:
   - Git commit và dirty state;
   - runtime version;
   - corpus release ID;
   - runtime corpus fingerprint;
   - fixture/contract/profile hashes;
   - model/prompt/config versions.
3. Chạy và lưu redacted baseline:

```powershell
$rf15 = Get-ChildItem tests -Filter 'test_rf15*.py' |
  ForEach-Object { $_.FullName }
py -3 -m pytest -q @rf15 tests/test_traffic_rag_runtime_api.py
py -3 -m traffic_eval.gates.rf15_release_preflight
py -3 -m pytest -q tests/production
```

4. Tạo failure ledger cho từng test: input category, expected route/disposition,
   actual route, profile ID, citation IDs, action verdict, provenance issue và
   provider/retrieval call count.
5. Pre-register sealed-holdout protocol trước khi candidate tiếp tục được tune.

Exit gate:

- Baseline tái hiện đúng `86 pass / 9 fail`.
- Không có env/runtime public nào bị đổi.
- Mọi failure có một primary root-cause class.
- Holdout protocol đã khóa split policy, metric và one-shot rule nhưng chưa mở
  nội dung holdout cho implementer.

### M1 — Đóng 9 failure mà không nới verifier

#### M1.1 Manifest failure

1. Xác nhận lại LF canonical hashes nêu ở mục 2 trên clean Windows/Linux checkout.
2. Đối soát review audit/promotion manifest theo 300 ID để chứng minh chỉ EOL
   metadata drift.
3. Regenerate cả promotion manifest và release manifest từ LF bytes; không sửa
   một hash riêng lẻ bằng tay.
4. Thêm parity test để CRLF conversion hoặc tool khác platform không thể làm
   checked-in preflight fail lại.

#### M1.2 Tám runtime failures

1. Thay generic test evidence bằng action/profile-scoped fixture khi runtime
   behavior hiện tại là đúng.
2. Chạy lại cùng test với `ProfiledLeafRetriever` và real-corpus retriever.
3. Nếu real corpus vẫn fail:
   - sửa focused query/profile filter;
   - sửa leaf contract propagation;
   - sửa action-evidence mapping;
   - không thêm bypass generic.
4. Cover riêng:
   - vehicle inferred by source-grounded Slot Assistant;
   - two-action/two-vehicle cases;
   - partial clarification;
   - pending-leaf resume;
   - verified-only citations;
   - zero-call policy leaves;
   - negative wrong-profile/cross-action cases.
5. Sửa một runtime-hardening gap riêng: closed-profile filter hiện áp dụng ở
   retrieval đầu nhưng chưa được áp dụng lại sau fallback retrieval. Tách filter
   thành helper dùng cho cả initial/fallback và chứng minh wrong-profile fallback
   chunk không bao giờ đi vào provider context.

Exit gate:

- Targeted suite `95/95 passed`.
- Negative verifier tests vẫn reject wrong profile/cross-action citation.
- Wrong-profile fallback không vào prompt/provider context.
- Real-corpus focused smoke pass cho mọi reviewed action family có trong tám test.
- Không tăng provider-call bound ngoài contract.

### M2 — Reconcile fixture, contract và release manifest

Nguồn canonical:

- `rf15_v2_corpus_300.candidates.jsonl`;
- reviewed contract được tạo cơ học từ approved review package;
- profile registry + applicability rows;
- promotion audit/manifest.

Việc làm:

1. So sánh main/demo với Lab theo ID và semantic fields, không chỉ file hash.
2. Chỉ carry-forward file Lab khi:
   - có nguồn commit sạch;
   - có reviewer/reference;
   - generation command tái lập được;
   - không chứa draft/untracked outcome override.
   Lab/demo có merge-base `1dc7520` nhưng các RF15 commit sau đó không
   patch-equivalent. Không wholesale cherry-pick Lab HEAD.
3. Regenerate review draft/audit/contract bằng tool; không copy/edit JSONL thủ
   công.
4. Yêu cầu:
   - 300 fixture IDs;
   - 300 approved contract IDs;
   - 0 unresolved;
   - 0 orphan/duplicate;
   - mọi expected field có assertion;
   - `template_family`/`split_group` không leak giữa partitions.
   Contract rows hiện có reviewer/reference cho 300 case chỉ chứng minh contract
   governance; không thay thế independent legal-owner/release-owner approval ở
   M8.
5. Pin vào manifest:
   - Git commit;
   - fixture/contract SHA-256;
   - profile-registry version/hash;
   - corpus release ID + release hash + runtime manifest fingerprint;
   - runtime/model/prompt/config version;
   - rollback route.
   Corpus fingerprint bắt buộc dựa trên bytes + stable relative path; không dùng
   mtime.
6. Kiểm tra hash trên Windows và Linux clean checkout.

Exit gate:

- `rf15_execution_contract_gate`: pass, 0 failure.
- `rf15_profile_registry_gate`: pass, 0 issue.
- `rf15_disposition_coverage_gate`: pass, 0 failure.
- Release preflight không còn manifest/hash error.
- `canary_authorized` vẫn phải false cho tới M8.

Selective carry-forward cần đánh giá bằng test, không copy file:

- action-isolated single-leaf retrieval query từ Lab commit `c6073f6`;
- recognizer cho `chưa có GPLX`;
- alcohol units `mg/L`, `mg/100 ml`;
- explicit speeding phrases `vượt đúng N km/h`, `chạy quá N km/h`.

Không lấy nguyên `query_decomposer.py` từ Lab: Lab HEAD có nhánh `cai tao` lặp và
gọi `add_issue` không tồn tại; demo hiện đã tránh lỗi này.

### M3 — Xây shadow/canary thật

Thay boolean mơ hồ bằng contract cấu hình fail-closed:

```dotenv
TRAFFIC_RAG_RF15_MODE=off
TRAFFIC_RAG_RF15_CANARY_PERCENT=0
TRAFFIC_RAG_RF15_KILL_SWITCH=true
TRAFFIC_RAG_RF15_CONFIG_VERSION=<version>
TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT=<sha256>
TRAFFIC_RAG_RF15_LLM_SLOTS_MODE=off
```

Mode:

| Mode | Response phục vụ | RF15 work | Provider cost thêm |
| --- | --- | --- | --- |
| `off` | Safe router | Không | 0 |
| `shadow` | Safe router | Parser/policy/plan + safe audit | 0 Gemini |
| `canary` | Candidate cho sticky eligible cohort | Full RF15 trong cohort | Bounded |
| `serve` | RF15 cho eligible reviewed scope | Full RF15 | Bounded |

Yêu cầu:

1. Kill switch luôn thắng mọi mode/percent.
2. Invalid config/fingerprint tự về `off`.
3. Sticky cohort dùng HMAC-derived demo owner/session subject; không dùng raw IP,
   cookie hoặc user prompt trong artifact.
4. Assignment percentage deterministic và ổn định trong rollout step.
5. Assignment tạo một lần; intake/clarification/runtime cùng dùng nó.
6. Exact citation/validity bypass không được canary override.
7. Shadow không thay response/status/history và không gọi Gemini thêm.
8. RF15 Slot Assistant có mode riêng; không tự động theo RF15 core.
9. Bound số case/leaf/provider call theo reviewed contract.
10. Reuse hoặc trích xuất deterministic assignment primitive đã được chứng minh
    trong `framework_canary.py`; không fork logic hashing thiếu kiểm thử.
11. Release manifest khai báo `max_cases_per_root`,
    `max_executable_leaves_per_root` và `max_provider_calls_per_root`.
12. Demo đang có provider budget 400 request/ngày. Assignment phải dự báo/reserve
    budget cho candidate; budget cạn thì fail về control trước khi tạo partial
    multi-leaf request, không chạy nửa chừng rồi tiêu hết quota.

Exit gate:

- Unit tests cover `off/shadow/canary/serve`, invalid config và kill switch.
- 0% không bao giờ serve candidate; 100% chỉ serve eligible scope.
- Cùng subject/config luôn cùng bucket.
- API intake và runtime không có split-brain assignment.
- Shadow vs control response byte/semantic contract không đổi.
- Budget-exhaustion test không vượt 400/ngày và không để half-executed legal
  answer.

### M3A — Hoàn tất clarification lifecycle cho demo

Public Demo hiện đặt `TRAFFIC_RAG_CLARIFICATION_ENABLED=false`, và config cố ý
cấm Supabase clarification persistence trong `demo_ip`. Trong khi đó RF15
partial clarification/resume chỉ hoạt động khi có durable repository. Vì vậy
resume không thể là DoD nếu chưa có backend phù hợp cho demo.

Việc làm:

1. Giữ Supabase clarification bị cấm trong `demo_ip`.
2. Thêm `DemoClarificationRepository` tương thích repository contract hiện tại,
   dùng SQLite demo và mã hóa payload at-rest.
3. Scope mọi pending record bằng owner HMAC IP+device, conversation ID, case ID
   và issue ID; không lưu raw IP.
4. Dùng TTL 1.800 giây, tối đa 3 vòng; support expire, cancel, complete và
   supersede.
5. Chỉ lưu slot do người dùng cung cấp hoặc deterministic parser xác nhận; browser
   history/raw context không tự trở thành legal slot evidence.
6. Thêm config backend rõ ràng:

```dotenv
TRAFFIC_RAG_CLARIFICATION_ENABLED=true
TRAFFIC_RAG_CLARIFICATION_BACKEND=sqlite_demo
TRAFFIC_RAG_CLARIFICATION_TTL_SECONDS=1800
TRAFFIC_RAG_CLARIFICATION_MAX_ROUNDS=3
```

7. Migration phải additive, idempotent và backward-compatible với release cũ.
8. Test:
   - create/update/complete/expire;
   - pending-leaf resume chỉ execute đúng case/issue;
   - refresh/restart vẫn resume;
   - owner/network/device isolation;
   - cross-IP/device access bị từ chối;
   - encrypted DB/privacy scan;
   - TTL/cancel/supersede không giữ citation sai.

Exit gate:

- Demo config cho phép đúng `sqlite_demo`, vẫn reject Supabase clarification.
- Pending payload không đọc được dưới dạng plaintext trong SQLite.
- Resume E2E pass qua no-login session/history.
- Restart API không làm mất pending state.
- Release rollback cũ vẫn đọc history và bỏ qua additive clarification table.

### M4 — Safe telemetry, alert và rollback evidence

Mỗi request chỉ được ghi safe fields:

- release/config/corpus/profile fingerprint;
- route/disposition;
- candidate/control assignment;
- leaf/branch counts;
- verifier/audit verdict;
- citation count/mismatch counters;
- provider error class/call count;
- latency;
- fallback/kill-switch state;
- safe trace ID.

Không ghi raw query/answer/source span/IP/session/cookie/provider payload.

Metrics bắt buộc:

- `cross_profile_citation_count`;
- `cross_action_citation_count`;
- `failed_leaf_borrowed_citation_count`;
- `unexpected_source_verification_failure_rate`;
- `policy_only_retrieval/provider/citation_count`;
- `provider_error_rate`;
- `p50/p95/p99`;
- `clarify/refuse/unsupported` distribution;
- `trace_missing_count`;
- `candidate_fallback/rollback_rate`.
- `eligible_total`, `candidate_assigned`, `candidate_served`,
  `candidate_verified`;
- `provider_calls_per_root` và `provider_budget_remaining`.

Định nghĩa denominator:

- `eligible_total`: request nằm trong reviewed RF15 scope;
- `candidate_assigned`: eligible request rơi vào candidate bucket;
- `candidate_served`: candidate thực sự tạo response;
- `candidate_verified`: candidate response qua toàn bộ leaf verifier.

SLO candidate dùng `candidate_served`, không dùng tổng request hoặc chỉ
`eligible_total`.

Critical alert:

1. citation-profile hoặc cross-action mismatch > 0;
2. prompt/raw identity leakage > 0;
3. unexpected verifier failure > 2%/15 phút;
4. provider error > 5%/15 phút;
5. p95 > 10 giây/15 phút với đủ sample;
6. release/corpus/config fingerprint mismatch;
7. kill-switch drill fail.

Exit gate:

- Redaction tests pass.
- Dashboard/report có candidate/control split.
- Telegram alert dùng aggregate/safe trace, không chứa nội dung chat.
- Live rollback drill đưa RF15 về safe router trong tối đa 5 phút.

### M5 — Deterministic và full regression closure

Chạy trên clean worktree:

```powershell
$rf15 = Get-ChildItem tests -Filter 'test_rf15*.py' |
  ForEach-Object { $_.FullName }
py -3 -m pytest -q @rf15 tests/test_traffic_rag_runtime_api.py
py -3 -m pytest -q tests/production
py -3 -m pytest -q
```

Thêm:

- RF15 gate CLIs;
- demo no-auth API/session/history/clarification tests;
- concurrent multi-leaf/provider budget tests;
- Windows/Linux manifest hash parity;
- secret/privacy scan;
- deterministic rerun trên fresh clone/archive.

Exit gate:

- 0 test failure.
- Không có skip mới che RF15 failure.
- Production suite vẫn pass.
- Full suite pass trên cùng commit/corpus tuple.
- Clean archive tái tạo cùng manifest hashes.

Sau code change chạy:

```powershell
graphify update .
```

### M6 — Freeze candidate và tái lập benchmark 300

1. Tạo immutable release tuple từ M5.
2. Đồng bộ sang Lab bằng Git commit/archive sạch; không đồng bộ working-tree diff.
3. Lab xác minh commit, dirty=false, corpus/profile/config fingerprint trước run.
4. Chạy:
   - deterministic dry-run 300;
   - live Gemini 300;
   - ba shard × 100;
   - key pool riêng, không in key;
   - merge theo ID và reject missing/duplicate/mixed tuple.
   Nếu cần multi-key pacing, port benchmark harness/key-aware provider gate vào
   một commit benchmark riêng; không kéo nó vào production runtime nếu không cần.
5. Không sửa code/prompt/profile sau khi candidate freeze nếu không tạo release
   tuple mới.

Exit gate:

- 300/300 contract assertions pass.
- 0 infrastructure/provider error trong official run.
- 0 citation-profile/cross-action mismatch.
- 0 unexpected `source_verification_failed`.
- Policy-only call/citation counters đều 0.
- p95 <= 5 giây; p99 <= 10 giây.
- Redacted artifact chứa đầy đủ tuple và dirty=false.
- Artifact pin deterministic corpus content-tree hash và checksum của từng report;
  không dùng path/size/mtime fingerprint làm release evidence.

### M7 — Sealed holdout độc lập

Protocol:

1. Tối thiểu 100 query mới.
2. Split theo `template_family`/`split_group`, không random paraphrase.
3. Legal reviewer duyệt oracle/profile/citation/validity.
4. Holdout hash được khóa trước khi candidate team nhìn nội dung.
5. Không dùng holdout để sửa prompt/profile/runtime.
6. Official holdout chỉ mở/chạy một lần cho release tuple đã freeze.

Nếu fail:

- release bị reject;
- failure được chuyển thành dev regression;
- tạo candidate mới;
- lần promotion sau cần holdout mới/độc lập, không rerun để chọn kết quả đẹp.

Exit gate:

- >=100/100 IDs hoàn thành, không duplicate/missing.
- 100% execution-contract assertions pass.
- Mọi hard safety counter = 0.
- 0 infrastructure error.
- Legal reviewer ký holdout decision artifact.

### M8 — Release authorization

Thay hard-coded `canary_authorized=false` bằng kiểm tra fail-closed trên các
evidence artifact đã pin hash:

1. deterministic/preflight report;
2. official benchmark 300;
3. sealed holdout;
4. redaction/security report;
5. live rollback drill;
6. canary config fingerprint;
7. legal-owner approval;
8. release-owner approval.

Không có artifact hoặc hash mismatch → `canary_authorized=false`.

Exit gate:

- `rf15_release_preflight_pass`.
- `canary_authorized=true` chỉ cho đúng release tuple.
- Approval có expiry/window/scope; không phải blanket approval.
- Public env vẫn `off` cho tới deployment change được commit.

### M9 — Deploy `off`, sau đó shadow

1. Deploy code với `RF15_MODE=off`.
2. Chạy local/public health, session, history, ask, citation và clarification
   smoke.
3. Chuyển `RF15_MODE=shadow`, RF15 Slot Assistant vẫn `off`.
4. Giữ shadow tối thiểu 24 giờ.
5. Shadow chỉ ghi safe deterministic delta; response vẫn là control.

Exit gate:

- Không tăng provider calls do shadow.
- Không đổi response/control SLO đáng kể.
- 0 schema/redaction/fingerprint/critical alert.
- Có đủ eligible-route telemetry để quyết định Canary-1.

### M10 — Controlled canary

| Pha | Eligible traffic | Thời lượng tối thiểu | `candidate_served` tối thiểu | Exit |
| --- | ---: | ---: | ---: | --- |
| Canary-1 | 1% | 24 giờ | 100 | rollback <=1%, 0 critical |
| Canary-2 | 5% | 48 giờ | 500 | citation mismatch 0, unexpected verifier <=0.5% |
| Limited | 10% | 7 ngày | 2.000 | toàn bộ SLO + legal sample audit |
| Review | giữ 10% | 7 ngày | tiếp tục quan sát | owner/legal approval |

Nếu Public Demo ít traffic, kéo dài window; không giảm sample bằng cách tính
synthetic benchmark như real-user canary.

Các số 100/500/2.000 được tính trên candidate response thực sự, không chỉ
eligible/control request. Đây là cách hiểu fail-safe của yêu cầu sample cũ;
`eligible_total` và `candidate_assigned` vẫn phải báo cáo riêng.

Provider budget 400/ngày là hard cap. Nếu multi-leaf amplification làm budget
không đủ, kéo dài phase hoặc giảm percent bằng approval/config mới; không nâng
budget âm thầm và không tính request đã fallback vì hết budget là
`candidate_served`.

Canary chỉ áp dụng eligible reviewed RF15 scope. Kill switch, exact route và
provider/global budgets luôn hoạt động.

Exit gate:

- Mỗi pha có immutable decision report.
- Không pha nào auto-promote.
- Mọi phase transition có commit/config fingerprint và approval.
- Kill switch drill pass ở ít nhất một canary phase.

### M11 — Eligible-scope default và đóng campaign

Sau Review:

1. Legal owner xác nhận profile/scope không đổi so với reviewed tuple.
2. Release owner phê duyệt `serve` cho 100% eligible reviewed RF15 scope.
3. Deploy config; smoke Public Demo qua Turnstile:
   - single leaf;
   - multi leaf;
   - partial clarification;
   - resume pending leaf;
   - exact citation bypass;
   - unsupported scope;
   - refresh/history persistence.
4. Giữ `bm25_safe_router` và kill switch.
5. Slot Assistant vẫn ở `off` hoặc một campaign shadow/canary riêng.
6. Cập nhật release record, plan status và operational handoff.

Exit gate:

- 100% eligible reviewed RF15 requests dùng candidate.
- Non-eligible request giữ đúng safe flow.
- 0 critical alert trong post-promotion window.
- Rollback đã diễn tập và tài liệu hóa.

## 8. Test matrix bắt buộc

| Lớp | Case chính | Gate |
| --- | --- | --- |
| Parser | vehicle/action/subtype/source span | deterministic expected slots |
| Scope firewall | reviewed/unreviewed/foreign jurisdiction | không generic legal leakage |
| Leaf policy | answer/clarify/not-applicable/unsupported | terminal leaf có zero calls |
| Evidence profile | profile/chunk/vehicle/action | wrong profile fail closed |
| Single leaf | focused query + provenance | 1 isolated verified leaf |
| Multi leaf | shared axis + ordering | no sibling citation borrowing |
| Partial | verified + clarify/unsupported | chỉ verified citations |
| Resume | case/issue pending leaf | chỉ execute pending leaf |
| Slot Assistant | off/shadow/serve + source span | không quyết legal policy |
| Assignment | off/shadow/0/1/5/10/100 | sticky, fail-closed, no split brain |
| Kill switch | mọi mode/percent | safe router <=5 phút |
| API demo | no-login session/history/SSE | contract không regression |
| Cost | max leaves/provider calls | provider budget không vượt bound |
| Privacy | logs/artifacts/alerts | không raw prompt/identity/secret |
| Reproducibility | clean Windows/Linux | cùng hash/fingerprint/decision |

## 9. Artifact phải lưu

| Artifact | Nội dung |
| --- | --- |
| `rf15-completion-baseline.json` | 9 failures + release tuple |
| `rf15-failure-ledger.jsonl` | root cause từng failure, không raw secret |
| `rf15-release-manifest.json` | canonical immutable tuple |
| `rf15-dev-300-report.json` | deterministic/live benchmark summary |
| `rf15-holdout-freeze-manifest.json` | sealed hash + protocol |
| `rf15-holdout-decision.json` | one-shot official result |
| `rf15-rollback-drill.json` | timing + safe-route proof |
| `rf15-shadow-decision.json` | 24h aggregate |
| `rf15-canary-{1,5,10}-decision.json` | phase evidence |
| `rf15-final-approval.json` | bounded legal/release approval |

Không commit provider raw response, user traffic, prompt, answer, IP/cookie/token
hoặc API key.

## 10. Rollback runbook

### 10.1 Config rollback

1. Set `TRAFFIC_RAG_RF15_KILL_SWITCH=true`.
2. Set mode về `off`, percent `0`.
3. Restart riêng `traffic-rag-demo-api` để nạp env.
4. Xác minh `/health/ready` báo RF15 control/off và safe retriever.
5. Chạy single/multi/exact/history smoke.
6. Ghi rollback evidence và incident reason.

### 10.2 Code rollback

1. Giữ DB/history, không copy DB cũ đè schema mới.
2. Chuyển `app/current` về release trước.
3. Restart API; Tunnel giữ nguyên trừ incident network.
4. Chạy local/public smoke.
5. Chỉ mở lại RF15 từ Shadow sau fix + full preflight.

Rollback không được phụ thuộc xóa conversation/history hay rotate user identity.

## 11. Rủi ro và xử lý

| Rủi ro | Xử lý bắt buộc |
| --- | --- |
| Lab dirty làm benchmark không tái lập | chỉ sync commit/archive sạch |
| Manifest hash drift | canonical generator + Windows/Linux parity |
| Test xanh do nới verifier | giữ negative wrong-profile/cross-action gates |
| Shadow flag nhưng vẫn serve | explicit mode + response parity tests |
| API/runtime chọn cohort khác nhau | assignment một lần, truyền trong request context |
| Multi-leaf làm tăng Gemini cost | leaf/provider cap + budget telemetry |
| Holdout bị dùng để tune | sealed one-shot protocol |
| Demo traffic không đủ sample | kéo dài window, không hạ threshold |
| Laptop sleep/mất mạng | observation clock chỉ tính thời gian API/Tunnel healthy |
| Corpus đổi giữa benchmark và deploy | fingerprint mismatch fail closed |
| Clarification resume sai owner/leaf | IP+device owner scope + case/issue tests |
| Slot Assistant đổi legal decision | mode riêng, source-span firewall, policy authority |

## 12. Definition of Done theo cấp

Không gọi RF15 “production fully open” khi mới đạt engineering hoặc limited
canary.

### 12.1 Engineering Done

- [ ] M0–M5 đạt exit gate.
- [ ] RF15 targeted suite `95/95` pass.
- [ ] Production và full regression 0 failure.
- [ ] Fixture/contract/profile/corpus/release hashes khớp clean checkout.
- [ ] Demo encrypted clarification lifecycle pass.
- [ ] Shadow/canary/kill switch implementation hoạt động thật.

### 12.2 Canary Authorized

- [ ] M6–M8 đạt exit gate.
- [ ] Clean dev/live 300 pass.
- [ ] Sealed holdout >=100 pass đúng một lần.
- [ ] `canary_authorized=true` từ evidence, không hard-code.
- [ ] Legal + release approval gắn đúng immutable tuple và rollout window.

### 12.3 Limited Done

- [ ] Shadow → 1% → 5% → 10% đạt duration, `candidate_served` sample và SLO.
- [ ] Kill-switch drill pass trên live canary.
- [ ] Safe router/exact route/unsupported scope không regression.
- [ ] Public no-login/history/Turnstile/clarification flow không regression.

### 12.4 Eligible-Scope Default Done

- [ ] Review 10% thêm 7 ngày pass.
- [ ] Có quyết định riêng cho 100% eligible reviewed scope.
- [ ] RF15 phục vụ 100% eligible reviewed scope; không mở rộng legal scope.
- [ ] Slot Assistant có quyết định rollout riêng.
- [ ] Post-promotion window không có critical alert.
- [ ] Release record, rollback record và Graphify được cập nhật.
- [ ] Không secret/raw user data trong Git hoặc evidence.

## 13. Tài liệu và code nguồn

- `docs/07-production/rf15-controlled-production-rollout-plan.md`
- `docs/06-campaigns/rf15-live-benchmark-remediation-plan.md`
- `docs/06-campaigns/rf15-v2-300-benchmark-remediation-plan.md`
- `docs/06-campaigns/traffic-rag-rf15-scenario-coverage-clarification-plan.md`
- `traffic_eval/gates/rf15_release_preflight.py`
- `traffic_rag/query_understanding/rf15_flags.py`
- `traffic_rag/runtime/__init__.py`
- `traffic_rag/api/app.py`
- `tests/test_traffic_rag_runtime_api.py`

## 14. Điểm bắt đầu thực thi

Task đầu tiên sau khi duyệt plan:

1. tạo `feat/rf15-production-completion` worktree;
2. commit baseline/failure ledger;
3. xử lý M1 theo hướng giữ nguyên action/profile verifier;
4. chưa đổi bất kỳ RF15 env nào trên Public Demo.
