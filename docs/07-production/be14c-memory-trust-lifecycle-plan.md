# BE-14C — Memory Trust Lifecycle, Rebuild, and Concurrency Plan

Date: 2026-06-30

Status: `planned / implementation_not_started`

Parent plan:
`docs/02-security/traffic-rag-security-risk-hardening-plan.md` (`BE-14`)

Previous slices:

- BE-14A: server-owned conversation context.
- BE-14B: deterministic encrypted memory compaction and dispute omission.

## 1. Mục tiêu hoàn thành

BE-14C hoàn tất vòng đời tin cậy của conversation memory để một memory cũ,
bị dispute, hỏng hoặc được tạo đồng thời không bao giờ trở thành context đáng
tin cậy.

BE-14C chỉ được coi là hoàn thành khi:

- chỉ memory có đúng corpus fingerprint và verifier version hiện tại được đưa
  vào model context;
- stale, disputed, failed, superseded, không giải mã được hoặc sai schema đều
  bị loại trước provider call;
- việc loại memory luôn fallback sang bounded server-owned recent history,
  không làm hỏng answer path và không quay lại client-supplied context;
- dislike atomically tạo durable invalidation và enqueue rebuild;
- rebuild tạo version mới theo thứ tự đơn điệu, không hồi sinh version cũ;
- hai compaction/rebuild đồng thời không gây mất, trùng hoặc bỏ qua sequence;
- retry, lease, quota và retention đều bounded;
- metrics, audit và lỗi vận hành không chứa nội dung hội thoại;
- migration được kiểm tra trên PostgreSQL/Supabase thật, không chỉ mock HTTP;
- rollback flag đã được diễn tập và không xóa dữ liệu.

## 2. Phạm vi

### 2.1 Trong phạm vi

1. Memory identity:
   `source_corpus_fingerprint + source_verifier_version + schema_version`.
2. Read-path eligibility và fail-closed stale detection.
3. Durable source invalidation khi dislike.
4. Rebuild queue, lease, retry, dead-letter và idempotency.
5. Atomic append/rebuild promotion với optimistic concurrency.
6. Safe checkpoint selection và deterministic replay.
7. Bounded retention cho memory checkpoints và jobs.
8. Memory metrics/audit có cardinality thấp, không chứa content.
9. Unit, repository, migration, API, concurrency, fault-injection và rollback
   tests.
10. Closeout report và generated HTML.

### 2.2 Ngoài phạm vi

- Model-assisted/Gemma compaction; nếu cần sẽ là BE-14D.
- Thay đổi frontend request contract.
- Thay đổi core retrieval, generation hoặc source-verification behavior.
- BE-15 clarification gate.
- Tự động khôi phục legal assertion khi người dùng đổi dislike thành like.
- Dùng memory thay cho encrypted source message history.

## 3. Hiện trạng và blocker đã xác nhận

BE-14B hiện có các giới hạn sau:

- `source_corpus_fingerprint` được ghi nhưng chưa được so với runtime khi đọc.
- Schema chưa lưu `source_verifier_version`.
- `get_active_memory()` chỉ lọc `status=active`.
- `_server_owned_recent_context()` nuốt mọi lỗi load/decrypt/normalize và
  fallback mà chưa phân loại stale/corrupt.
- conflict khi ghi memory chỉ tạo audit `memory_compaction_degraded`; chưa
  reload head và recompute.
- dislike đổi toàn active memory liên quan thành `disputed`, nhưng chưa tạo
  durable invalidation hoặc rebuild job.
- chưa có memory counters trong `/ops/metrics`.
- chưa có migration/RPC concurrency test trên PostgreSQL/Supabase thật.

### 3.1 Blocker versioning phải sửa đầu tiên

RPC BE-14B xác định version kế tiếp từ memory có `status=active`. Sau dislike,
active version chuyển thành `disputed`, nên rebuild không thấy head, chọn lại
`memory_version=1` và vi phạm:

```text
unique (conversation_id, memory_version)
```

BE-14C phải:

- khóa theo conversation;
- lấy `max(memory_version) + 1`, không suy version chỉ từ active row;
- phân biệt rõ `append` và `rebuild`;
- CAS theo observed head/generation;
- atomically promote đúng một active version.

Không triển khai worker trước khi regression test cho trường hợp
`disputed v1 -> rebuilt v2` pass.

## 4. Invariants bắt buộc

Các invariant sau phải được enforce cả ở pure runtime validation và database:

1. Tối đa một active memory cho mỗi conversation.
2. `memory_version` tăng đơn điệu và không tái sử dụng.
3. Append coverage bắt đầu đúng tại `active.covered_until_sequence + 1`.
4. Rebuild có thể bắt đầu từ sequence 1 hoặc checkpoint hợp lệ được chỉ rõ.
5. Chỉ verified assistant message có citation hợp lệ mới vào
   `verified_answers`.
6. Disputed/stale/unverified source không xuất hiện trong active payload hoặc
   source links.
7. Memory identity phải khớp runtime identity trước khi context assembly skip
   các raw messages mà memory tuyên bố đã cover.
8. Nếu memory không usable, raw recent messages không được skip theo
   `covered_until_sequence` của memory đó.
9. Like sau dislike không tự reactivate memory cũ.
10. Mọi memory/job RPC phải owner-scoped và chỉ service role được execute.
11. Job payload, audit, metrics và logs không chứa plaintext chat/memory.
12. Lỗi memory không chặn answer path.

## 5. Thiết kế trạng thái

### 5.1 Memory eligibility

Tạo pure function trả về typed result:

```text
validate_memory_head(row, payload, runtime_identity)
  -> VALID
   | STALE_CORPUS
   | STALE_VERIFIER
   | INCOMPATIBLE_SCHEMA
   | DISPUTED
   | INVALID_PAYLOAD
   | DECRYPT_FAILED
   | KEY_UNAVAILABLE
```

Chỉ `VALID` được serialize thành memory context. Các trạng thái khác:

1. không inject memory;
2. không skip source messages đã được memory đó cover;
3. emit safe reason code;
4. enqueue một rebuild job idempotent khi có thể phục hồi;
5. fallback sang bounded server-loaded recent-message window.

`unknown` corpus/verifier identity trong production là fail-closed.

### 5.2 Rebuild job state machine

```text
pending
  -> running (leased)
  -> succeeded

running
  -> retry_wait -> running
  -> failed/dead_letter

running với lease hết hạn
  -> pending/running bởi worker kế tiếp
```

Quy tắc:

- một job generation chỉ được xử lý hiệu lực một lần;
- claim dùng lease có hạn và `SKIP LOCKED` hoặc semantics tương đương;
- transient DB/network/KMS error được retry bounded;
- ownership, invalid input, forged link và coverage gap không được blind retry;
- mặc định tối đa 3 attempts;
- exhaustion ghi safe failure code và giữ chat fallback hoạt động;
- duplicate trigger tạo đúng một pending/running job.

### 5.3 Feedback transition

Dislike phải chạy trong một owner-checked transaction:

1. upsert authoritative feedback;
2. ghi durable source invalidation;
3. đánh dấu affected active memory `disputed`;
4. enqueue rebuild job;
5. commit rồi mới ACK.

Nếu transaction fail, không được có trạng thái “disputed nhưng không có job”
hoặc “feedback đã ACK nhưng trusted memory vẫn active”.

Đổi dislike thành like:

- không xóa tombstone và không reactivate memory cũ;
- enqueue `feedback_changed_reverify` nếu sản phẩm cần xét lại;
- chỉ một rebuild/reverification mới được tạo active version mới.

### 5.4 Rebuild algorithm

1. Claim job và verify owner/conversation.
2. Load current runtime identity.
3. Load invalidations và immutable memory history.
4. Chọn checkpoint gần nhất không phụ thuộc invalidated source và có identity
   hợp lệ; nếu không có thì dùng empty baseline.
5. Load/decrypt source-of-truth messages theo sequence tăng dần.
6. Loại disliked, failed, refused, unverified assistant messages.
7. Revalidate citation IDs thuộc source message và corpus hiện tại.
8. Deterministically replay vào bounded schema.
9. Ngay trước promote, kiểm tra lại invalidation generation và observed head.
10. Ghi immutable candidate bằng CAS và version `max(version)+1`.
11. Atomically giữ đúng một active head.
12. Complete job, emit safe metrics, rồi chạy retention độc lập.

Nếu CAS conflict:

- reload latest head, invalidations và messages;
- recompute candidate từ state mới;
- tạo memory ID và ciphertext mới;
- retry tối đa 3 lần;
- nếu không còn sequence mới thì kết thúc clean no-op.

## 6. Thay đổi dữ liệu và migration

Migration dự kiến:

`supabase/migrations/20260630xxxx_be14c_memory_trust_lifecycle.sql`

### 6.1 `conversation_memories`

Thêm:

```text
source_verifier_version text not null
stale_reason text null
invalidated_at timestamptz null
```

Yêu cầu migration:

- backfill row cũ bằng `legacy-unknown`, khiến chúng stale/fail-closed;
- sau backfill mới đặt `NOT NULL`;
- thêm `stale` vào status check;
- giữ memory payload/ciphertext immutable; chỉ lifecycle metadata được đổi;
- explicit drop các overload RPC cũ để tránh gọi nhầm signature.

### 6.2 Durable invalidations

Tạo:

```text
conversation_memory_invalidations
  invalidation_id uuid primary key
  user_id uuid not null
  conversation_id uuid not null
  source_message_id uuid not null
  reason text not null
  active boolean not null default true
  generation bigint not null
  created_at timestamptz not null
  resolved_at timestamptz null
```

Yêu cầu:

- composite owner/conversation/message foreign keys;
- unique/idempotency theo source + active generation;
- RLS + force RLS;
- không lưu feedback comment hoặc chat text.

### 6.3 Rebuild jobs

Tạo:

```text
conversation_memory_rebuild_jobs
  job_id uuid primary key
  user_id uuid not null
  conversation_id uuid not null
  trigger_kind text not null
  trigger_identity text not null
  target_corpus_fingerprint text not null
  target_verifier_version text not null
  base_memory_id uuid null
  base_memory_version integer null
  invalidation_generation bigint not null
  status text not null
  attempts integer not null default 0
  next_attempt_at timestamptz not null
  lease_owner text null
  lease_until timestamptz null
  last_error_code text null
  created_at timestamptz not null
  updated_at timestamptz not null
  completed_at timestamptz null
```

Indexes/constraints:

- due-job index trên `(status, next_attempt_at)`;
- owner/conversation index;
- partial unique chống hai pending/running job cùng generation;
- bounded lengths và enum-like checks cho kind/status/error code;
- service-role-only claim/complete/fail RPC.

### 6.4 RPC bắt buộc

- `write_owned_conversation_memory_v2`
  - modes: `append | rebuild`;
  - expected head ID/version và invalidation generation;
  - advisory lock theo conversation;
  - next version từ `max(memory_version)+1`;
  - stable typed conflict/error codes.
- `invalidate_memory_source_and_enqueue_rebuild`
  - atomic feedback-linked invalidation, dispute và enqueue.
- `enqueue_stale_memory_rebuild`
  - compare-and-set theo memory ID/version và idempotency key.
- `claim_memory_rebuild_jobs`
  - lease/`SKIP LOCKED`.
- `complete_memory_rebuild_job`.
- `fail_memory_rebuild_job`
  - retry_wait hoặc dead-letter theo attempts.
- `purge_expired_memory_checkpoints`
  - không xóa active hoặc checkpoint/job base đang cần.

Mọi function phải `SECURITY DEFINER`, fixed `search_path`, explicit
`REVOKE`/`GRANT`, owner validation và không trả plaintext.

## 7. Thay đổi code dự kiến

### 7.1 Runtime

`traffic_rag/runtime/conversation_memory.py`

- thêm runtime identity và typed eligibility result;
- validation corpus/verifier/schema/status/key;
- deterministic invalidation-aware replay;
- checkpoint selection;
- token-boundary enforcement;
- retention calculation;
- không đặt transport/DB logic vào module pure này.

### 7.2 Repository

`traffic_rag/repositories/conversation_memory.py`

- thêm DTO cho identity, invalidation, rebuild job và CAS write;
- map stable RPC conflict thành typed exception;
- không map ownership/input error thành retryable;
- owner-scoped job claim/complete/fail APIs;
- serialize only bounded safe codes.

### 7.3 API/state/worker

`traffic_rag/api/app.py`

- thay broad `suppress(Exception)` bằng typed degraded paths có reason;
- validate memory identity trước context assembly;
- enqueue stale rebuild idempotently;
- retry compaction conflict bằng reload/recompute;
- transaction dislike/invalidation/rebuild;
- worker lease loop có lifecycle start/stop rõ;
- stop leasing khi rollback flag tắt;
- answer request không chờ rebuild hoàn tất.

### 7.4 Config

Thêm và validate:

```text
TRAFFIC_RAG_MEMORY_CONTEXT_ENABLED=true
TRAFFIC_RAG_MEMORY_REBUILD_ENABLED=true
TRAFFIC_RAG_MEMORY_CONFLICT_MAX_ATTEMPTS=3
TRAFFIC_RAG_MEMORY_REBUILD_MAX_ATTEMPTS=3
TRAFFIC_RAG_MEMORY_REBUILD_LEASE_SECONDS=60
TRAFFIC_RAG_MEMORY_REBUILD_JOB_LIMIT_PER_USER=<bounded>
TRAFFIC_RAG_MEMORY_CHECKPOINT_KEEP_COUNT=5
TRAFFIC_RAG_MEMORY_CHECKPOINT_MAX_AGE_DAYS=30
```

Các giá trị phải có min/max an toàn và xuất hiện trong cả hai production env
examples cùng preflight.

## 8. Observability và yêu cầu bảo mật

Safe event codes:

- `memory_selected`
- `memory_stale_detected`
- `memory_invalid_omitted`
- `memory_rebuild_enqueued`
- `memory_rebuild_succeeded`
- `memory_rebuild_failed`
- `memory_conflict_retried`
- `memory_conflict_retry_exhausted`
- `memory_checkpoint_purged`

Aggregate counters:

- selected/stale/disputed/invalid memory;
- compaction success/degraded/conflict/retry;
- rebuild queue depth, success, retry, dead-letter;
- token bucket/histogram cho memory/recent/evidence/total input;
- retention purged count.

Per-request safe trace có thể ghi version/covered sequence/token counts. Public
ops metrics không được gắn user, conversation, message, citation hoặc memory
UUID làm label.

Forbidden in logs/audit/metrics/job error:

- query, prompt, answer hoặc memory plaintext;
- feedback comment;
- ciphertext;
- citation text;
- raw UUID/user/session/IP;
- cookie, CSRF, Turnstile, Access JWT, provider key hoặc encryption key.

## 9. Checklist triển khai

### Gate 0 — Freeze và regression trước thay đổi

- [ ] Ghi commit baseline và working-tree status.
- [ ] Chạy 13 focused BE-14 tests hiện tại.
- [ ] Chạy full suite và ghi pass count/duration.
- [ ] Tạo regression test đỏ cho `disputed v1 -> rebuilt v2`.
- [ ] Tạo regression test đỏ cho corpus/verifier mismatch không được inject.
- [ ] Chốt dislike→like policy và retention policy.

### Gate 1 — Migration và transaction semantics

- [ ] Thêm verifier identity và backfill legacy rows fail-closed.
- [ ] Tạo invalidation table.
- [ ] Tạo rebuild jobs table, constraints và indexes.
- [ ] Thay RPC write bằng append/rebuild CAS semantics.
- [ ] Thêm atomic invalidate+enqueue RPC.
- [ ] Thêm claim/complete/fail/purge RPC.
- [ ] Rà RLS, grants, fixed search path và cross-owner denial.
- [ ] Test clean install, upgrade từ migrations 003/004 và idempotency.
- [ ] Test DB thật xác nhận exactly one active head.

### Gate 2 — Pure runtime trust validation

- [ ] Thêm identity/eligibility types.
- [ ] Implement exact-match corpus/verifier validation.
- [ ] Fail closed cho missing/unknown production identity.
- [ ] Implement invalidation-aware deterministic replay.
- [ ] Validate source links/citations và verified-only invariant.
- [ ] Implement safe checkpoint selection.
- [ ] Implement retention selection pure function.
- [ ] Test malformed payload, ciphertext, AAD và key version.
- [ ] Test injection text vẫn là bounded inert data.

### Gate 3 — Repository và typed errors

- [ ] Thêm v2 DTOs và job APIs.
- [ ] Map version/generation conflict thành typed retryable exception.
- [ ] Map ownership/coverage/input errors thành non-retryable.
- [ ] Test request payload không chứa raw content.
- [ ] Test duplicate enqueue idempotency.
- [ ] Test claim lease, complete, retry và dead-letter contracts.

### Gate 4 — Read path và conflict recovery

- [ ] Validate head trước khi skip covered messages.
- [ ] Omit stale/disputed/corrupt memory trước provider call.
- [ ] Enqueue stale rebuild đúng một lần.
- [ ] Fallback bounded recent context khi mọi memory operation fail.
- [ ] Recompute từ latest head sau conflict.
- [ ] Bounded retry tối đa 3 lần.
- [ ] Exhaustion chỉ degrade memory, không fail answer.
- [ ] Thay broad exception suppression bằng typed audit reasons.

### Gate 5 — Feedback và rebuild worker

- [ ] Dùng atomic dislike→invalidate→dispute→enqueue transaction.
- [ ] Đảm bảo omission có hiệu lực trước feedback ACK.
- [ ] Implement lease worker và graceful stop.
- [ ] Rebuild từ safe checkpoint hoặc empty baseline.
- [ ] Revalidate source/citations/current identity.
- [ ] CAS promote immutable rebuilt version.
- [ ] Handle no-op, duplicate delivery và crash recovery.
- [ ] Like sau dislike không reactivate old memory.
- [ ] Quota exhaustion defer job và giữ chat hoạt động.

### Gate 6 — Retention và observability

- [ ] Keep active + ít nhất 5 safe checkpoints theo policy đã chốt.
- [ ] Không purge pending-job base hoặc forensic evidence cần thiết.
- [ ] Cascade links đúng khi purge.
- [ ] Thêm safe counters, histograms và audits.
- [ ] Forbidden-payload recursive scan bằng test.
- [ ] Verify low-cardinality metrics labels.

### Gate 7 — Regression, rollback và closeout

- [ ] Focused unit/repository tests pass.
- [ ] API/history/feedback regression pass.
- [ ] PostgreSQL/Supabase migration/concurrency lane pass.
- [ ] Production suite pass.
- [ ] Full suite pass.
- [ ] Fault-injection matrix pass.
- [ ] Rollback flags stop injection, writes và leasing đúng thứ tự.
- [ ] Re-enable worker resume idempotently.
- [ ] Build docs HTML.
- [ ] Viết closeout report tiếng Việt có commands, counts, durations và evidence.

## 10. Ma trận test bắt buộc

| Nhóm | Case trọng yếu | Kết quả bắt buộc |
|---|---|---|
| Eligibility | exact corpus + verifier | Memory được chọn |
| Eligibility | corpus mismatch | Omit, raw fallback, một rebuild job |
| Eligibility | verifier mismatch | Omit, raw fallback, một rebuild job |
| Eligibility | disputed/failed/superseded | Không inject |
| Corruption | bad ciphertext/AAD/key/JSON/schema | Không 500, không leak, safe reason |
| Versioning | disputed v1 rebuild | Tạo v2 active, v1 giữ disputed |
| Append | append từ active vN | vN+1, coverage liền nhau |
| Rebuild | invalidated answer | Answer bị loại; safe facts còn lại |
| Feedback | duplicate dislike | Một invalidation generation/job |
| Feedback | dislike→like | Old memory không hồi sinh |
| Concurrency | hai writers cùng đọc vN | Một thắng; loser reload/recompute |
| Concurrency | compaction race dislike | Disliked answer không thể active |
| Concurrency | rebuild race new answer | Không skip/duplicate sequence |
| Worker | crash sau claim | Lease expiry cho phép reclaim |
| Worker | crash sau write trước ACK | Replay idempotent, một active result |
| Retry | conflict lần đầu rồi success | Fresh candidate và ciphertext được tạo |
| Retry | luôn conflict | Tối đa 3 attempts, chat vẫn success |
| Queue | transient DB/KMS failure | Backoff bounded |
| Queue | poison job | Dead-letter sau max attempts |
| Retention | active + N checkpoints | Không xóa recovery base |
| Ownership | forged cross-user IDs | RPC từ chối, không leak existence |
| Security | prompt injection trong message | Chỉ là JSON data bị bound |
| Metrics | recursive forbidden scan | 0 forbidden content/identifier leak |
| Rollback | context/rebuild flags off | Raw server history; không client context |

### 10.1 Concurrency stress gate

- dùng barrier để hai task cùng đọc một observed head;
- chạy tối thiểu 50 iterations với 3+ contenders;
- seed và iteration count phải ghi vào closeout;
- mọi lần chạy phải có:
  - đúng một active memory;
  - version tăng đơn điệu;
  - không coverage gap/overlap ngoài rebuild semantics;
  - không duplicate source links;
  - không mất verified safe message.

MockTransport không đủ chứng minh advisory lock, partial unique index hoặc
`SKIP LOCKED`; gate này phải chạy trên PostgreSQL/Supabase thật.

## 11. Debug và fault-injection playbook

### 11.1 Conflict

1. Force RPC trả `memory_version_conflict` ở lần đầu.
2. Xác nhận repository map typed conflict.
3. Xác nhận app reload active head và messages.
4. Xác nhận candidate, memory ID và ciphertext được tạo lại.
5. Xác nhận lần hai success và coverage đúng.
6. Lặp với always-conflict; xác nhận dừng ở max attempts và answer vẫn success.

### 11.2 Stale/corruption

1. Flip corpus fingerprint giữa read và promote.
2. Flip verifier version.
3. Corrupt ciphertext, AAD, JSON và schema version từng case.
4. Xác nhận memory không tới provider prompt.
5. Xác nhận raw recent context vẫn bounded.
6. Xác nhận audit chỉ có safe reason code.
7. Xác nhận enqueue dedupe.

### 11.3 Feedback/rebuild race

1. Pause compactor sau head read.
2. Gửi dislike và commit invalidation generation.
3. Resume compactor.
4. CAS phải fail hoặc final validation phải loại disputed source.
5. Worker rebuild tạo version mới không chứa answer đó.

### 11.4 Worker crash recovery

Inject crash tại:

- trước claim;
- sau claim;
- sau decrypt/replay;
- sau memory commit;
- trước job complete ACK.

Sau lease expiry/restart, xác nhận job resume idempotently và chỉ có một active
result.

### 11.5 Operational inspection

Khi debug production-like run:

- truy vấn counts/status/version/coverage, không select ciphertext ra log;
- đối chiếu active head với pending/running job;
- kiểm tra stale/dispute reason code;
- kiểm tra lease expiry và attempt count;
- kiểm tra audit/metrics bằng forbidden-value scanner;
- không copy plaintext source messages vào debug artifacts.

## 12. Lệnh kiểm thử và evidence

Fast loop:

```powershell
py -3 -m pytest tests/production/test_conversation_memory.py tests/production/test_conversation_memory_repository.py -q
```

API/history flow:

```powershell
py -3 -m pytest tests/production/test_be11_chat_history.py -q
```

Các file test mới dự kiến:

```text
tests/production/test_conversation_memory_staleness.py
tests/production/test_conversation_memory_rebuild.py
tests/production/test_conversation_memory_concurrency.py
tests/production/test_conversation_memory_observability.py
tests/production/test_conversation_memory_migration.py
```

Regression:

```powershell
py -3 -m pytest tests/production -q
py -3 -m pytest -q
py -3 -m tools.docs.build_docs_html
```

DB integration lane phải ghi lại exact command và versions của
PostgreSQL/Supabase CLI trong closeout. Skip DB integration không được tính là
pass.

Evidence closeout tối thiểu:

- commit/base SHA;
- migration clean-install và upgrade evidence;
- exact commands, pass count và duration;
- concurrency seed, contenders và iterations;
- fault-injection result table;
- sample redacted metrics/audit;
- rollback drill;
- residual risks;
- quyết định default/feature flags;
- generated HTML.

## 13. Acceptance gates định lượng

- `0` stale/disputed/failed/unverified answer xuất hiện trong provider context.
- `0` raw content hoặc forbidden identifier trong logs/audit/metrics.
- `1` active memory tối đa cho mỗi conversation sau mọi race.
- `3` conflict attempts tối đa mặc định.
- `>=50` concurrency stress iterations không gap, duplicate hoặc lost update.
- Duplicate trigger/delivery tạo `1` effective rebuild result.
- Focused, production, full pytest và real-DB lane đều pass.
- Rollback không xóa memory/jobs và không chấp nhận client context.

## 14. Rollback

Thứ tự rollback:

1. `TRAFFIC_RAG_MEMORY_REBUILD_ENABLED=false`
   - dừng claim job mới; leased jobs được phép hết lease;
2. `TRAFFIC_RAG_MEMORY_COMPACTION_ENABLED=false`
   - dừng write memory mới;
3. `TRAFFIC_RAG_MEMORY_CONTEXT_ENABLED=false`
   - dừng inject memory.

Backend tiếp tục dùng bounded server-owned recent history. Không rollback về
client context. Memory, invalidations và jobs được giữ read-only để điều tra và
resume.

Migration là forward-only. Không drop table/column trong incident rollback.

## 15. Rủi ro còn lại và quyết định cần chốt

1. Source messages có thể hết TTL trước rebuild:
   - nếu không có safe checkpoint phù hợp, job chuyển
     `failed/source_unavailable`;
   - context tiếp tục raw recent fallback.
2. Retention có thể xóa forensic evidence:
   - cần chốt giữ 5 checkpoints/30 ngày hoặc policy khác trước implementation.
3. Compactor version thay đổi:
   - schema incompatibility làm stale;
   - algorithm-only change không mặc định invalidate legal facts.
4. Rebuild toàn history có thể tốn tài nguyên:
   - cần cap messages, tokens, runtime, jobs/user và global concurrency.
5. Read-path stale marking có thể race:
   - mọi transition dùng compare-and-set theo memory ID/version.

## 16. Definition of Done

BE-14C hoàn thành khi toàn bộ checklist Gate 0–7 được đánh dấu, acceptance
gates định lượng đều pass, blocker `disputed v1 -> rebuilt v2` được chứng minh
trên DB thật, rollback drill thành công và closeout report được build thành
HTML.

Sau BE-14C, BE-14 mới đủ trust-lifecycle foundation để quyết định:

- làm BE-14D model-assisted compaction; hoặc
- đóng BE-14 và chuyển sang BE-15 clarification gate.
