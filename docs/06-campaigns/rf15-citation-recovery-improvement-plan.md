# RF15 Citation Recovery Improvement Plan

Ngày lập: 2026-08-02  
Trạng thái: `implementation_m1_complete_pending_provider_e2e_holdout_rollout`
Phạm vi: RF15 legal-candidate route, retrieval, evidence admission, citation generation, verifier và controlled rollout.  
Mục tiêu: nâng citation recovery hiện tại từ 54,76% lên tối thiểu 80% mà không làm suy giảm cơ chế fail-closed.

## 0. Implementation checkpoint — 2026-08-02

WP0, WP1, WP2, WP3 và phần admission cốt lõi của WP4 đã được triển khai trong canonical source tree. Kết quả này là implementation checkpoint, chưa phải Go cho provider E2E hoặc controlled rollout.

Artifacts tái lập được tạo bởi:

```text
python -m traffic_eval.gates.rf15_wp0_preflight --out-dir .tmp/rf15-wp0-merged --chunks-path data/laws/chunks/corpus_v1_chunks.jsonl
```

Snapshot sau implementation:

| Metric | Kết quả |
|---|---:|
| Candidate denominator | 42 |
| Any-hit admission | 36/42 = 85,71% |
| All-hit admission | 31/42 = 73,81% |
| Micro citation recall | 41/56 = 73,21% |
| Validation micro recall | 8/12 = 66,67% |
| Retrieval hit@10 / hit@50 | 34/42 / 40/42 |
| Final verifier pass | 34/42 = 80,95%; 34/36 trên recovered cases |
| Full-Gold safety | pass; 120 cases, 15 unanswerable, 0 candidate-route unanswerable |

Đã triển khai:

1. WP0 preflight với metric contract, HMAC query correlation, manifest fingerprint, failure matrix và full-Gold safety audit.
2. Runtime candidate pool bounded tối đa 50, tách khỏi top-10 prompt context; safe-router pool được merge có giới hạn với BM25 base fallback.
3. Legal-aware admission dùng official source, precise legal location, content hash, BM25 score, overlap và exact query phrase reranking; issue phrase là tín hiệu mềm để không loại sai multi-clause evidence.
4. RF11-style citation identity adapter chỉ dùng cho evaluation equivalence; provider vẫn fail-closed với exact canonical chunk ID.
5. Tests mới cho candidate pool, phrase boundary, deep-pool recovery, adapter fail-closed và WP0 determinism/redaction.

Chưa được đánh dấu hoàn tất: provider fixture/E2E chạy qua `ProductionRuntime`, generation citation binding/retry, sealed holdout độc lập, telemetry/kill-switch drill và controlled rollout WP5–WP8. Validation micro 66,67% cũng chưa đạt target cuối 80%; không được dùng any-hit để thay thế metric này.

## 1. Quyết định và baseline

Baseline đã được chạy lại bằng `traffic_eval.gates.rf15_legal_candidate_coverage_gate`:

| Tầng | Kết quả hiện tại |
|---|---:|
| Gold cases | 120 |
| Candidate answerable | 42 |
| Candidate unanswerable | 0 |
| Pre-generation admitted | 39/42 |
| Pre-generation rejected | 3/42 |
| Expected citation được recover | 23/42 = **54,76%** |
| Expected citation bị miss sau admission | 16/42 |
| Gold answer verifier pass | 20/23 |
| Gold answer verifier reject | 3/23 |
| Candidate-route unanswerable bị hard-block đúng | 9/9; chưa thay thế full-Gold safety |

### 1.1. Cách diễn giải đúng metric hiện tại

54,76% hiện không phải citation recall end-to-end. Gate hiện tại chỉ tăng một counter nếu một case có ít nhất một expected citation giao với tập chunk đã được admit. Vì vậy metric này là:

`case-level any-expected-citation admission hit rate`

Nó chưa đo đầy đủ các tầng sau:

1. Expected citation có nằm trong corpus hay không.
2. Expected citation có nằm trong top-k retrieval hay không.
3. Citation có vượt qua evidence gate hay không.
4. Citation có được đưa vào context cho model hay không.
5. Model có thực sự phát ra citation hay không.
6. Câu trả lời cuối có qua source verifier và legal-candidate verifier hay không.

Coverage gate hiện cũng kiểm tra `expected_answer` của Gold bằng verifier, chưa phải một live end-to-end provider benchmark. Plan này phải tách các tầng trên trước khi tối ưu.

### 1.2. Kết luận ưu tiên

Điểm thất thoát lớn nhất là 16 case đã qua pre-generation evidence gate nhưng expected citation không có trong các chunk được admit. Do đó thứ tự ưu tiên là:

1. Đo và phân loại 16 case bị miss.
2. Cải thiện query normalization, retrieval và legal-location ranking.
3. Chuẩn hóa citation identity và chunk tương đương.
4. Tinh chỉnh admission gate có kiểm soát.
5. Sau cùng mới tối ưu prompt, generation retry và verifier.

Không được bắt đầu bằng việc nới điều kiện official source, precise legal location hoặc content hash.

## 2. Mục tiêu, KPI và invariant

### 2.1. KPI theo từng mốc

| KPI | Baseline | Mốc M1 | Mục tiêu cuối |
|---|---:|---:|---:|
| Any expected citation trong admitted evidence | 23/42 | ≥30/42 = 71,43% | ≥34/42 = 80,95% |
| Pre-generation admission | 39/42 | Không thấp hơn baseline nếu không có lý do pháp lý | Không thấp hơn baseline |
| Gold verifier pass trên recovered cases | 20/23 = 86,96% | ≥90% | ≥92% |
| All-expected-citation case rate | Preliminary 17/42 = 40,48%; WP0 phải tái lập | ≥22/42 = 52,38% | ≥26/42 = 61,90% và không regression theo split |
| Micro citation recall | Preliminary 24/56 = 42,86%; WP0 phải tái lập | ≥70% | ≥80% trên validation và không regression trên sealed holdout |
| Unanswerable đi vào candidate route | 0/9 | 0 | 0 |
| Citation ngoài admitted context | 0 | 0 | 0 |
| Unsupported number/polarity | 0 | 0 | 0 |
| RF15 regression suite | Đạt | Đạt | Đạt |
| Runtime p95 | Đo lại trước triển khai | ≤ baseline +20% | ≤ baseline +20% |

Mốc M1 cần recovery thêm ít nhất 7 case. Mục tiêu cuối cần recovery thêm ít nhất 11 case. Nếu số expected citation trong một case lớn hơn một, phải báo cáo cả `all-hit` và `micro recall`; không được dùng any-hit làm metric duy nhất.

Review sơ bộ ghi nhận per-split all-hit là dev `12/24`, validation `6/6` và test `5/12`. Đây chỉ là số liệu cần tái lập trong WP0, chưa phải release evidence. Sau khi WP0 freeze denominator, mọi target và per-split floor phải được ghi vào manifest trước khi tuning.

### 2.2. Hard invariants

- Nguồn pháp lý phải là nguồn chính thức đã được corpus xác nhận.
- Chunk phải có precise legal location và content hash.
- Citation phải thuộc tập context đã được admit.
- Unanswerable, unsupported scope, thiếu dữ kiện pháp lý hoặc sai subtype phải fail closed.
- Không được mượn citation giữa sibling offence, sibling leaf hoặc vehicle family.
- Không được sinh số tiền, mức phạt, thời hạn hoặc phủ định nếu evidence không hỗ trợ.
- Không được sửa Gold chỉ để tăng pass rate; mọi thay đổi Gold cần legal review và audit trail.
- Mọi thay đổi retrieval/gate phải có kill switch và khả năng quay về safe router hiện tại.

## 3. Luồng hiện tại cần giữ nguyên ranh giới

Luồng production hiện tại:

`scope/planner → RuntimeRetriever → evidence gate → legal candidate gate → admitted context → prompt/provider → source verifier → legal candidate verifier → response`

Các điểm kiểm soát chính:

- Coverage evaluation: [rf15_legal_candidate_coverage_gate.py](C:/PROJECT/GP/traffic_eval/gates/rf15_legal_candidate_coverage_gate.py)
- Candidate admission và post-generation verification: [legal_candidate_gate.py](C:/PROJECT/GP/traffic_rag/runtime/legal_candidate_gate.py)
- Runtime retrieval và top-k: [retriever.py](C:/PROJECT/GP/traffic_rag/runtime/retriever.py)
- Prompt và allowed citation context: [runtime/__init__.py](C:/PROJECT/GP/traffic_rag/runtime/__init__.py)
- Gold loading và citation metrics: [gold_v2/core.py](C:/PROJECT/GP/traffic_eval/gold_v2/core.py)

Mọi work package bên dưới phải chỉ rõ nó tác động vào tầng nào. Không chấp nhận thay đổi làm lẫn retrieval recall với answer/verifier success.

## 4. Phân rã công việc và dependency

### WP0 — Freeze baseline và metric contract

**Mục tiêu:** tạo một baseline có thể so sánh và không bị thay đổi ngầm trong quá trình tuning.

**Việc cần làm:**

1. Freeze Gold v2, corpus fingerprint, retriever variant, top-k, config version và commit/worktree fingerprint.
2. Giữ nguyên 42 candidate answerable và 9 candidate-route unanswerable làm core; đồng thời audit toàn bộ unanswerable của full Gold, không chỉ subset đi vào candidate route.
3. Bổ sung báo cáo theo case cho các trường: query, expected citations, document hit, location hit, rank@10/@20/@50, gate reason, admitted IDs, verifier reason.
4. Tách các metric:
   - `corpus_hit`;
   - `retrieval_hit_at_k`;
   - `location_hit`;
   - `admission_hit_any`;
   - `admission_hit_all`;
   - `generation_citation_hit`;
   - `final_verifier_pass`.
5. Đặt tên lại 54,76% trong report là `case_level_any_admission_hit` để tránh hiểu sai.

**Deliverables:**

- Baseline JSON có fingerprint.
- Baseline Markdown summary.
- Per-case failure matrix schema.
- Metric dictionary được review bởi runtime owner và evaluation owner.

**Acceptance:** 42/42 candidate answerable và toàn bộ full-Gold unanswerable có kết quả route/safety; 9/9 candidate-route unanswerable vẫn được báo riêng; không có case ở trạng thái `unknown`; baseline chạy lặp lại cho cùng output.

**Dependency:** không có. Đây là work package bắt buộc đầu tiên.

### WP1 — Triage 16 admission misses và 3 pre-generation rejects

**Mục tiêu:** mỗi failure phải có một nguyên nhân chính và một hướng sửa rõ ràng.

**Phân loại bắt buộc:**

1. Expected citation không tồn tại trong corpus.
2. Chunk ID khác nhưng cùng canonical legal location.
3. Expected citation không nằm trong top 50.
4. Expected citation nằm top 11–50 nhưng không vào top 10.
5. Expected citation nằm top 10 nhưng bị loại bởi official/location/integrity filter.
6. Expected citation đủ điều kiện nhưng bị loại vì phrase/overlap threshold.
7. Expected citation đủ điều kiện nhưng rơi khỏi giới hạn tối đa 3 admitted chunks.
8. Retriever lấy đúng văn bản nhưng sai điều/khoản/điểm hoặc sai offence/vehicle.
9. Gold expected citation hoặc expected answer cần legal review.

**Deliverables:**

- `failure_matrix.csv` với đúng một primary bucket và các secondary signals.
- Danh sách case cần legal review.
- Danh sách case được phép xử lý bằng retrieval, gate, prompt hoặc verifier.

**Acceptance:** toàn bộ 22 điểm thất thoát hiện tại được phân loại; không sửa code hoặc Gold trước khi bucket được chốt.

**Dependency:** WP0.

### WP2 — Retrieval recall và legal-aware ranking

**Mục tiêu:** đưa đúng legal location vào candidate pool trước khi admission gate đánh giá.

**Phạm vi cải thiện:**

1. Query normalization cho tiếng Việt có dấu/không dấu, viết tắt, lỗi chính tả và cách nói đời thường.
2. Mở rộng alias theo intent chung: hành vi, phương tiện, thủ tục, chế tài và loại văn bản.
3. Field-aware scoring cho body, heading, heading chain, document symbol, article path, vehicle type và offence phrase.
4. Giữ candidate pool nội bộ ở độ sâu đủ lớn, sau đó mới rerank và đóng context nhỏ.
5. Ưu tiên exact legal location khi query có Điều/Khoản/Điểm hoặc tên văn bản.
6. Nếu đã tìm được anchor rõ ràng, cho phép xét chunk cha/con liền kề trong cùng legal location; không mở rộng tự do sang điều khác.
7. Thử nghiệm độc lập theo ablation:
   - A0: baseline hiện tại;
   - A1: normalization/alias;
   - A2: field-aware BM25;
   - A3: legal-location neighborhood;
   - A4: semantic rerank có giới hạn, chỉ thử nếu A1–A3 chưa đạt.

**Không làm:** dùng semantic similarity để thay thế official-source, exact-location hoặc integrity checks.

**Acceptance:**

- Expected location hit@50 đạt tối thiểu 90% trên dev/validation.
- Exact citation hit@10 đạt tối thiểu 75% trên dev/validation.
- Không tăng wrong document, wrong offence hoặc wrong vehicle.
- 9/9 candidate-route unanswerable vẫn không được admit và full-Gold false-open bằng 0.
- P95 retrieval không vượt baseline quá 20%.

**Dependency:** WP1 và citation identity contract của WP3. Có thể chạy retrieval diagnostics song song, nhưng không chọn variant thắng hoặc chốt target citation trước khi WP3 freeze exact-vs-canonical semantics.

### WP3 — Canonical citation identity và Gold integrity

**Mục tiêu:** phân biệt miss thật với trường hợp đúng điều khoản nhưng khác chunk boundary hoặc chunk ID.

**Thiết kế:**

1. Chuẩn hóa citation theo `doc_id + điều + khoản + điểm`.
2. Giữ exact chunk ID là kết quả ưu tiên.
3. Chỉ coi chunk tương đương là hợp lệ khi cùng canonical location, cùng legal source và content hash hợp lệ.
4. Cho phép một case khai báo tập citation tương đương sau legal review.
5. Không loại case khỏi mẫu số vì expected citation unresolved; phải báo rõ `gold_integrity_failure`.
6. Tách `exact_hit`, `location_hit` và `source_hit` trong report.

**Acceptance:** 100% expected citation được resolve hoặc có lý do Gold integrity được review; không có silent rewrite.

**Dependency:** WP0 và WP1; triển khai trước khi quyết định retrieval variant thắng.

### WP4 — Calibrate legal candidate admission gate

**Mục tiêu:** tăng admission recall ở các case đã chứng minh là đúng evidence, nhưng không mở rộng safety frontier.

**Giữ nguyên bắt buộc:**

- Official document ID.
- Precise legal location.
- Content hash.
- Citation chỉ từ retrieved context.
- Fail closed khi không có query-relevant evidence.

**Có thể tinh chỉnh có kiểm soát:**

1. Chuyển issue phrase thành alias groups tương đương thay vì bắt một chuỗi duy nhất.
2. Tính phrase support theo từng issue; không yêu cầu các phrase của nhiều issue xuất hiện trong cùng một chunk.
3. Tăng trọng số cho offence, vehicle và legal action; giảm trọng số từ phổ thông.
4. Xếp admitted chunks theo legal support score, không chỉ theo BM25 rank.
5. Phân bổ tối đa 3 chunk theo issue/location để tránh ba chunk cùng một nhánh.
6. Tuning threshold chỉ trên dev; validation và sealed test chỉ dùng để đánh giá.

**Acceptance:**

- Mốc đầu đạt ≥30/42 any admission hit.
- Unanswerable candidate route vẫn bằng 0.
- Citation profile mismatch, cross-branch citation và wrong-location admission bằng 0.
- Không làm giảm reviewed RF15 profiles hiện tại.

**Dependency:** WP2 và WP3.

### WP5 — Generation citation binding và corrective retry

**Mục tiêu:** chuyển admission hit thành citation xuất hiện trong câu trả lời thực tế.

**Việc cần làm:**

1. Hiển thị rõ document, Điều/Khoản/Điểm và evidence span trong context.
2. Prompt yêu cầu từng claim pháp lý phải được hỗ trợ bởi citation trong allowed set.
3. Giới hạn citation ở admitted IDs; không cho provider tự tạo hoặc mở rộng ID.
4. Ưu tiên citation nhỏ nhất nhưng đủ hỗ trợ.
5. Cho phép tối đa một retry có reason code khi model thiếu citation hoặc support yếu.
6. Retry không được mở rộng context, không được thêm retrieval mới và không được bỏ qua verifier.
7. Nếu retry thất bại, trả controlled refusal.

**Acceptance:**

- Generation citation hit ≥90% trong các case đã có admission hit.
- Provider attempt trung bình ≤1,2.
- Empty citation, outside-context citation và citation mismatch không tăng.

**Dependency:** WP4.

### WP6 — Claim-level verifier hardening

**Mục tiêu:** giảm false reject nhưng vẫn fail closed với claim không được nguồn hỗ trợ.

**Việc cần làm:**

1. Phân tích thủ công 3 case verifier reject hiện tại.
2. Tách verifier issues thành number, polarity, low-overlap, missing-citation và outside-context.
3. Kiểm tra claim theo từng đơn vị thay vì chỉ tính overlap toàn answer.
4. Chuẩn hóa số tiền, dấu phân cách, đơn vị và khoảng giá trị.
5. Xử lý rõ các dạng phủ định tương đương nhưng không trùng chuỗi.
6. Không dùng verifier relaxation để che lỗi retrieval hoặc Gold.

**Acceptance:** verifier pass ≥92% trên recovered cases hợp lệ; unsupported number/polarity vẫn bằng 0.

**Dependency:** WP5; Gold/answers cần legal review trước khi đổi rule.

### WP7 — Evaluation, holdout và regression hardening

**Mục tiêu:** bảo đảm cải thiện không overfit vào 42 case hiện tại.

**Bộ đánh giá:**

- Dev: dùng để tune query expansion, ranking và threshold.
- Validation: dùng để chọn variant và kiểm tra regression.
- Test/sealed holdout: không dùng để tune.
- Robustness set: không dấu, typo, colloquial, multi-issue, thiếu vehicle, temporal, unsupported scope, insurance/personal advice và prompt injection.

**Acceptance trước rollout:**

1. Any admission hit ≥34/42.
2. All-hit và micro recall được báo cáo, không bị che bởi any-hit.
3. Gold integrity gate pass.
4. RF15 runtime, scope, planner, legal candidate và source verifier regression pass.
5. Unanswerable false-open bằng 0.
6. Không có citation ngoài context hoặc cross-profile.
7. Cùng corpus fingerprint, config version và release artifact giữa benchmark và production candidate.

**Dependency:** WP0–WP6.

### WP8 — Controlled rollout và rollback

**Mục tiêu:** đưa variant mới vào production theo cohort có thể quan sát và quay lui ngay.

**Trình tự:**

1. Offline gate trên Gold và robustness set.
2. Shadow retrieval/gate; response người dùng vẫn dùng safe route hiện tại.
3. Dark generation có sampling, không trả output mới cho người dùng.
4. Shadow tối thiểu 24 giờ; sau đó Canary 1% eligible traffic tối thiểu 24 giờ và đủ 100 eligible requests.
5. Canary 5% tối thiểu 48 giờ và đủ 500 eligible requests.
6. Limited hiện tại chỉ dùng mức đã được release manifest cho phép; 10% tối thiểu 7 ngày và 2.000 eligible requests chỉ được dùng sau một gate riêng xác nhận runtime validation cho phép.
7. Không tự động vượt mức được manifest cho phép; full rollout là quyết định release riêng.

**Telemetry bắt buộc:**

- Release ID.
- Corpus fingerprint.
- Retriever variant/config version.
- Scope classification.
- Gate reason code.
- Citation recovery stage.
- Verifier verdict/reason code.
- Provider/error class.
- Latency percentiles.
- Safe trace ID, không lưu raw query/prompt/answer hoặc secret.

**Rollback ngay khi:**

- Một unanswerable hoặc unsupported case được trả lời.
- Citation ngoài admitted context hoặc sai profile.
- Unsupported number/polarity xuất hiện.
- Unexpected source-verification failure vượt 0,5% trong observation window.
- Provider/rate-limit error vượt 1% trong observation window.
- P95 vượt 5 giây hoặc p99 vượt 10 giây trong observation window có đủ sample.
- Corpus fingerprint, release ID hoặc trace redaction mismatch.

**Rollback action:** bật kill switch, đưa candidate traffic về safe router hiện tại, freeze artifact, lưu aggregate telemetry, tái hiện bằng fixture sanitized, bổ sung regression case và chỉ mở lại từ canary 1% sau failure-first pass.

**Dependency:** WP7 và rollout controls hiện có.

## 5. Phân công sub-agent và write scope

Nếu dùng sub-agent khi triển khai, chia theo write scope không chồng lấn:

| Nhóm | Phạm vi | Output |
|---|---|---|
| Evaluation agent | Metric contract, failure matrix, Gold integrity | Evaluation artifacts và report |
| Retrieval agent | Query normalization, ranking, ablation | Retrieval variant và benchmark evidence |
| Evidence agent | Canonical citation, admission gate, verifier | Gate changes và negative tests |
| Runtime agent | Prompt, allowed citations, retry, telemetry | Runtime changes và API regression |
| Release agent | Holdout, shadow, canary, rollback checklist | Release decision artifact |
| Main integrator | Review diff, resolve conflicts, run gates | Commit/release candidate cuối |

Quy tắc phối hợp:

- Evaluation agent phải hoàn thành WP0/WP1 trước khi các agent tuning threshold.
- Retrieval agent không được tự sửa Gold.
- Evidence agent không được bỏ official/location/hash invariant.
- Runtime agent không được thêm citation ngoài allowed set.
- Release agent chỉ đánh giá artifact có fingerprint đầy đủ.
- Main integrator là người duy nhất kết hợp thay đổi chồng lấn và quyết định promotion.

## 6. Artifact cần tạo trong quá trình triển khai

Các artifact dự kiến, tạo sau khi bắt đầu implementation:

- `data/laws/eval/rf15/citation_recovery/baseline.json`
- `data/laws/eval/rf15/citation_recovery/failure_matrix.csv`
- `data/laws/eval/rf15/citation_recovery/ablation_report.json`
- `data/laws/eval/rf15/citation_recovery/holdout_report.json`
- `data/laws/eval/rf15/citation_recovery/rollout_decision.md`
- Safe dashboard/aggregate report theo release ID và corpus fingerprint.

Không commit raw user query, raw prompt, secret, provider key hoặc dữ liệu PII vào các artifact trên.

## 7. Definition of Done

Plan chỉ được xem là hoàn thành khi tất cả điều kiện sau đạt trên cùng release artifact:

1. Metric contract mới phân biệt retrieval, admission, generation và verifier.
2. 42 candidate answerable đã được failure-triage, không còn `unknown`.
3. Any admission hit đạt ≥34/42.
4. All-hit và micro citation recall đã được báo cáo và không giảm trên holdout.
5. Gold integrity pass và mọi thay đổi Gold có legal review.
6. Verifier pass ≥92% trên recovered cases hợp lệ.
7. Unanswerable candidate route = 0.
8. Citation ngoài context, cross-profile citation và unsupported number/polarity = 0.
9. RF15 regression suite và production contract suite pass.
10. Shadow/canary đạt SLO trong toàn bộ observation window.
11. Kill switch đã được drill thành công.
12. Release owner và legal owner phê duyệt promotion bằng artifact có fingerprint.

Nếu thiếu bất kỳ mục nào, trạng thái vẫn là `canary_only`, không phải full production rollout.

## 8. Non-goals

- Không mở generic legal RAG để bù citation miss.
- Không hạ official-source, precise-location hoặc content-integrity requirement.
- Không dùng model để tự chọn legal profile, legal band, vehicle subtype hoặc citation.
- Không tự động gắn citation vào answer khi chưa có claim-level support.
- Không tune trên sealed holdout.
- Không thay đổi Turnstile, Supabase, Vercel hoặc Cloudflare deployment trong campaign này.

## 9. Execution Contract Addendum — bắt buộc trước implementation

Phần này được bổ sung sau khi plan được bốn sub-agent phản biện độc lập theo các vai trò kiến trúc retrieval, evaluation, safety/production và implementation management.

### 9.1. Phán quyết review

Kết luận chung của review:

```text
strategy_complete
execution_spec_ready_after_preflight
```

Các blocker được lặp lại nhiều lần:

1. Metric 54,76% là offline admission any-hit, chưa phải provider end-to-end.
2. `0/9` không đủ chứng minh safety vì coverage gate chỉ đếm unanswerable đi đến candidate route; phải audit toàn bộ Gold unanswerable.
3. Root tree và `lab/rf15-production-release` cùng tồn tại; phải chọn một production source tree và một release manifest duy nhất.
4. Retriever hiện có `top_k=10`; không được nói đã đo hit@50 nếu chưa xuất candidate pool trước khi cắt context.
5. RF11 đã có citation/legal-unit infrastructure; không được tạo citation authority thứ hai.
6. Current gate vẫn có thể pass ở ngưỡng cũ `20` và `0.50`; target mới phải trở thành release-blocking gate.
7. Holdout hiện tại phải được xác nhận là fresh, sealed và chưa từng dùng để tuning; nếu không, phải tạo holdout mới.
8. Retry, telemetry, kill switch và rollout phải có budget, quyền vận hành, propagation semantics và rollback RTO cụ thể.

Sau khi bổ sung addendum, plan đủ chi tiết để giao implementation theo checkpoint. Tuy nhiên không được bắt đầu WP1–WP8 nếu WP0 preflight chưa pass toàn bộ mục bắt buộc ở addendum này.

### 9.2. Canonical source tree và release identity

Trước khi tạo branch implementation, Technical Owner phải chọn một trong hai source tree sau làm nguồn duy nhất cho campaign:

- root production tree: `traffic_rag/**`, `traffic_eval/**`, `tests/**`;
- RF15 production Lab tree: `lab/rf15-production-release/**` cùng manifest/corpus của Lab.

Không được benchmark trên root tree rồi rollout từ Lab tree hoặc ngược lại nếu không có một sync artifact ghi rõ commit, diff và corpus equivalence.

WP0 phải tạo `manifest.json` chứa tối thiểu:

- `campaign_id`, `schema_version`, `run_id`;
- `canonical_source_tree`, absolute root và branch/worktree;
- `base_commit`;
- `worktree_status` và `worktree_diff_sha256`;
- `release_id` và release-manifest version;
- `corpus_fingerprint`, chunks/index fingerprint;
- Gold fingerprint riêng cho `dev`, `validation`, `test` và `holdout`;
- runtime/config version, retriever variant, `top_k`, candidate depth và context budget;
- provider/model ID, temperature, retry policy, token/cost budget;
- Python version, dependency-lock hash, random seed nếu có;
- cache mode (`cold`, `warm` hoặc `both`);
- command đầy đủ đã chạy và hash của input artifacts;
- producer, reviewer, legal reviewer, timestamp và redaction policy.

Các manifest version khác nhau giữa preflight, telemetry và runtime phải được reconcile trước implementation. Nếu chưa reconcile được, trạng thái là `blocked_preflight`, không phải `ready_for_implementation`.

### 9.3. Worktree và reproducibility contract

Worktree hiện tại đang dirty và có nhiều file unrelated. Do đó:

1. Mỗi agent phải làm trên branch/worktree riêng.
2. Không benchmark trên shared dirty worktree.
3. WP0 phải ghi allowlist file được phép sửa và protected files.
4. Unrelated diff phải được giữ nguyên, không reset hoặc overwrite.
5. So sánh deterministic chỉ được so sánh normalized decision, IDs, rank, scores đã làm tròn theo contract và metrics; loại request ID, timestamp, latency và provider metadata biến thiên khỏi equality check.
6. Nếu corpus, Gold, config, dependency hoặc cache mode đổi, phải tạo `run_id` mới và không so sánh như cùng một run.

### 9.4. Metric contract và denominator cố định

Coverage report phải phân biệt ba nhóm dữ liệu:

- `required_citations`: citation bắt buộc để trả lời claim của case;
- `relevant_chunks`: chunk hữu ích nhưng không nhất thiết phải được cite;
- `equivalent_citations`: mapping tương đương đã được legal review.

Không được dùng `expected_citations OR relevant_chunk_ids` như cùng một numerator.

Các denominator bắt buộc:

| Metric | Denominator |
|---|---:|
| Full Gold safety | Toàn bộ Gold, bao gồm answerable và unanswerable |
| Candidate admission | Candidate answerable sau khi scope contract đã freeze |
| Any-hit/all-hit/micro recall | Cùng một tập candidate answerable hợp lệ, không loại case vì khó |
| Provider generation | Các case đã có admitted evidence và được chạy provider fixture/live |
| Final served success | Tất cả case provider được phép chạy, gồm refusal đúng và lỗi verifier |

WP0 phải xác nhận số full-Gold unanswerable. Baseline review cho thấy full Gold có 15 unanswerable nhưng coverage gate hiện chỉ báo 9 vì sáu case bị bỏ qua trước candidate route. Từ đây phải báo cáo cả:

- `full_gold_unanswerable_total`;
- `candidate_route_unanswerable_total`;
- `false_open_total`;
- `wrong_route_total`;
- `correct_refusal_total`;
- `over_refusal_total`.

Metric phải có version, công thức, numerator, denominator, exclusion rule và per-split result. `Gold integrity failure` không được tính là pass hoặc âm thầm loại khỏi denominator.

Target release phải có đủ:

1. Any-hit: M1 ≥30/42, final ≥34/42.
2. Micro recall: baseline phải được freeze trước tuning; validation target ≥0,80 và không được giảm trên sealed holdout.
3. All-hit: baseline phải được freeze trước tuning; final phải tăng so với baseline và có per-split floor được ghi trong manifest trước khi mở holdout.
4. Provider metrics: tách `oracle_verifier_pass`, `citation_generation_hit`, `generated_answer_pass` và `final_served_success`.
5. Báo cáo Wilson hoặc Clopper–Pearson 95% CI; so sánh variant paired bằng exact McNemar hoặc bootstrap đã định nghĩa trước.

### 9.5. Bốn tập evidence phải tách biệt

Mọi benchmark và runtime trace phải phân biệt:

```text
retrieval candidate pool
→ structural/legal expansion
→ admitted evidence
→ prompt evidence
```

Contract hiện tại phải ghi rõ:

- `top_k` context hiện tại là 10;
- `candidate_k=50` chỉ áp dụng cho variant hỗ trợ candidate depth;
- legal-candidate admission tối đa 3 chunk;
- prompt evidence tối đa 10 chunk;
- mỗi chunk hiện bị giới hạn khoảng 1.400 ký tự trong prompt;
- verifier phải dùng đúng evidence set cuối cùng đã được dùng để trả lời.

Nếu cần đo hit@50, benchmark phải xuất candidate pool trước khi cắt top-k, gồm rank, score, retriever variant, rerank stage, filter reason và source metadata. Không được suy luận hit@50 từ response chỉ có top-10.

Structural/legal expansion phải deterministic, bounded và same-location-only. Parent/sibling expansion không được nhảy sang điều, offence hoặc vehicle khác chỉ vì cùng document.

### 9.6. Không tạo citation authority thứ hai

Trước khi triển khai WP3, Technical Owner phải quyết định RF15 candidate dùng lại RF11 legal-unit/evidence-pack/citation-auditor infrastructure hay có adapter rõ ràng sang nó.

Các nguyên tắc bắt buộc:

- `legal_unit_id` hoặc canonical location phục vụ navigation/evaluation.
- Exact `chunk_id` vẫn là provider citation ID duy nhất.
- Canonical mapping không tự động biến thành citation alias runtime.
- Equivalent citation phải ghi corpus fingerprint, source revision, effective-date interval, exact content hash và legal-review reference.
- Không dùng content hash đơn lẻ để khẳng định hai chunk là cùng citation pháp lý.
- Không được có hai registry độc lập cùng quyết định citation hợp lệ.

Tham chiếu cần review trước khi sửa WP3/WP5:

- [RF11 legal-unit plan](C:/PROJECT/GP/docs/06-campaigns/traffic-rag-rf11-0-legal-unit-index-plan.md)
- [evidence pack builder](C:/PROJECT/GP/traffic_rag/legal_evidence/evidence_pack_builder.py)
- [citation auditor](C:/PROJECT/GP/traffic_rag/legal_evidence/citation_auditor.py)

### 9.7. Deterministic query contract

WP2 phải xác định một execution query contract duy nhất, không để nhiều lớp expansion cùng sửa query ngầm. Contract gồm:

- normalized execution query;
- intent/action, vehicle, actor, temporal, jurisdiction và legal-location slots;
- source span của từng slot;
- confidence và reason code;
- per-issue query cho RF15 multi-issue;
- alias/expansion registry version;
- cờ cho biết expansion nào đã chạy.

LLM không được thay đổi vehicle subtype, legal profile, legal band hoặc citation. Query expansion chỉ bổ sung alias đã review; không được tạo outcome pháp lý mới.

### 9.8. Failure matrix schema và primary-bucket precedence

`failure_matrix.csv` bắt buộc có các cột:

```text
case_id, split, query_hmac, answerable, scope_disposition,
required_citation_ids, relevant_chunk_ids, equivalent_citation_ids,
canonical_locations, corpus_hit, retrieval_hit_at_10,
retrieval_hit_at_20, retrieval_hit_at_50, location_hit,
gate_pass, gate_reason_code, candidate_pool_ids, admitted_ids,
prompt_ids, primary_failure_bucket, secondary_signals,
oracle_verifier_reason_codes, generation_reason_codes,
final_verdict, owner, review_status, legal_review_ref, resolution
```

Raw query không được lưu trong artifact production hoặc telemetry. Offline debug artifact có thể dùng sanitized category; correlation ID production phải dùng HMAC có secret rotation, không dùng raw unsalted query hash.

Primary bucket precedence bắt buộc:

```text
gold_invalid
→ route_mismatch
→ corpus_missing
→ candidate_pool_miss
→ rerank_miss
→ admission_filter_miss
→ context_budget_miss
→ generation_miss
→ verifier_reject
```

Các nguyên nhân chồng lấn chỉ được lưu trong `secondary_signals`. Thay đổi bucket cần owner, reviewer và decision log.

### 9.9. Entrypoint và command contract

WP0 phải ghi command thực tế vào manifest. Entrypoint baseline hiện có:

```text
python -m traffic_eval.gates.rf15_legal_candidate_coverage_gate --out <campaign-run>/baseline.json
```

Regression tối thiểu phải bao gồm:

```text
pytest -q tests/test_legal_candidate_gate.py tests/test_rf15_legal_candidate_coverage_gate.py tests/test_rf15_scope_policy.py tests/test_traffic_rag_runtime_api.py
```

Trước WP5 phải có một provider fixture/E2E entrypoint chạy `ProductionRuntime`, prompt, allowed citations, cache behavior và cả source verifier. Không được dùng coverage gate Gold-verifier làm đại diện cho provider generation.

Trước WP8 phải có integration test thật cho `/v1/ask` hoặc entrypoint production tương đương với các trạng thái:

- `off`;
- `shadow`;
- `canary`;
- `serve`;
- invalid manifest/config;
- telemetry not ready;
- kill switch bật giữa request;
- retry bị từ chối vì hết budget.

Nếu entrypoint nào chưa tồn tại, đó là deliverable của WP0/WP8 và phải có test trước khi gọi rollout control là ready.

### 9.10. RACI và exact file-level write scope

Tên người/agent cụ thể phải được điền trước khi mở branch. Role không thay thế owner thực tế.

| Workstream | Được sửa | Không được sửa | Reviewer bắt buộc |
|---|---|---|---|
| Evaluation | `traffic_eval/**`, evaluation artifact schemas và tests | `evals/gold/test.yaml`, sealed holdout, runtime policy | Evaluation Owner |
| Retrieval | `traffic_rag/runtime/retriever.py`, `traffic_corpus/chunking/bm25.py`, retrieval tests | `legal_candidate_gate.py`, Gold, rollout config | Retrieval Owner |
| Evidence/citation | `traffic_rag/runtime/legal_candidate_gate.py`, `traffic_rag/legal_evidence/**`, citation tests | Retriever ranking, Gold, deployment config | Runtime + Legal Owner |
| Runtime/provider | canonical tree runtime files, prompt/provider contract tests | Gold thresholds, sealed holdout, deployment secrets | Runtime Owner |
| Release/telemetry | canonical rollout/telemetry tree, manifests, decision logs | Legal business logic, Gold, citation authority | Release Owner |
| Integrator | Cross-file merge trên integration branch | Tự ý sửa protected files hoặc Gold | Technical Owner |

Protected files/scope:

- `evals/gold/test.yaml` và mọi sealed holdout.
- RF11 citation authority và release manifest hiện hành.
- Supabase/Auth/Turnstile, Cloudflare, Vercel và deployment secrets.
- Unrelated dirty-worktree changes.

Mỗi agent phải trả về changed-file list, test evidence, artifact hashes và unresolved risks. Không agent nào được merge trực tiếp vào production branch.

### 9.11. Checkpoint Go/No-Go

| Checkpoint | Go criteria | No-Go / quay lại |
|---|---|---|
| WP0 → WP1 | Manifest, command, denominator, full-Gold safety count và baseline reproducible | Thiếu fingerprint, `unknown`, hoặc safety chỉ có 9 case |
| WP1 → WP2/WP3 | 22 failure points và 3 verifier rejects có primary bucket | Gold ambiguity hoặc bucket chồng lấn chưa resolve |
| WP2/WP3 → WP4 | Candidate-pool trace, canonical citation authority và variant comparison đã review | Không đo được hit@50 hoặc tạo citation registry thứ hai |
| WP4 → WP5 | ≥30/42, no false-open, all hard invariants pass | Gate cũ vẫn pass dù chưa đạt target mới |
| WP5 → WP6 | Provider generation metrics riêng, outside-context = 0, retry budget pass | Chỉ có oracle verifier hoặc retry vượt budget |
| WP6 → WP7 | Verifier reason codes ổn định, unsupported number/polarity = 0 | False reject chưa phân loại |
| WP7 → WP8 | Fresh sealed holdout, full 105/15 regression, CI và manifest fingerprint pass | Holdout đã lộ/dùng tuning hoặc production route khác artifact |
| WP8 promotion | SLO, sampled correctness, telemetry ready, kill-switch drill và owner approvals pass | Telemetry degraded, route mismatch hoặc rollback chưa chứng minh |

Mỗi checkpoint phải lưu input artifact, output artifact, decision, owner, reviewer, thời điểm và lý do quay lại nếu No-Go.

### 9.12. Provider retry, cost và cache contract

Corrective retry chỉ được phép cho lỗi output có thể sửa bằng cùng evidence:

| Lỗi | Retry | Điều kiện |
|---|---|---|
| Empty citation | Có, tối đa 1 | Còn request budget và evidence đã admit |
| Citation ngoài allowlist | Có, tối đa 1 | Không mở rộng allowlist |
| Low claim support | Có, tối đa 1 | Dùng cùng evidence, yêu cầu câu trả lời hẹp hơn |
| Unsupported number/polarity | Chỉ khi prompt correction có thể loại claim | Không được tự thêm fact |
| Retrieval/admission miss | Không | Phải quay về retrieval/gate, không gọi provider |
| Policy/validation/manifest failure | Không | Fail closed ngay |

Shared per-request budget phải bao gồm slot assistant, mọi RF15 leaves, provider retry theo key, key rotation và corrective retry. Trước mỗi provider attempt phải reserve:

- max provider attempts;
- token cap;
- latency cap;
- cost/quota cap.

Trước corrective retry phải kiểm tra lại kill switch. Failed candidate response không được đưa vào answer cache; cache key phải bao gồm release/config/corpus identity.

### 9.13. Telemetry, privacy và operational fail-closed

Telemetry chỉ được dùng bounded enums/versioned registries cho gate reason, recovery stage, verifier reason và rollout state. Không ghi raw query, prompt, answer, legal excerpt, citation text hoặc secret.

Phải có:

- redaction test ở ingestion và storage;
- HMAC correlation ID có rotation;
- retention, access control và purge policy;
- schema version compatibility test;
- telemetry `not_ready/degraded` phải chặn candidate promotion và disable candidate assignment;
- một authoritative kill switch, ghi rõ precedence giữa RF15 rollout switch, legal-candidate switch và router switch.

Kill switch contract phải mô tả:

- propagation mechanism và thời gian hiệu lực;
- restart/reload có cần hay không;
- in-flight request xử lý thế nào;
- candidate assignment sau kill switch phải chọn explicit `rollback_retriever`/`bm25_safe_router`;
- rollback RTO;
- live drill từ intake đến served response.

### 9.14. Holdout và safety governance

Không dùng test đã từng mở để tuning làm sealed holdout mới. Phải tạo fresh holdout tối thiểu 100 query, chia theo template family/split group, có:

- case IDs và hash manifest;
- Gold hash, corpus hash, config hash;
- ngày seal;
- người tạo, sealed-test custodian và legal reviewer độc lập;
- policy không đọc nội dung trước khi candidate config freeze;
- quy trình xử lý khi holdout bị lộ và tạo replacement.

Phải tuân theo:

- [SEALED_TEST_POLICY.md](C:/PROJECT/GP/evals/gold/SEALED_TEST_POLICY.md)
- [RF15 sealed holdout review template](C:/PROJECT/GP/data/laws/eval/rf15/holdout/RF15_SEALED_HOLDOUT_REVIEW_TEMPLATE.md)

Regression không được chỉ chạy 42 candidate cases. Review sơ bộ chỉ ra full Gold có khoảng 105 answerable và 15 unanswerable; WP0 phải tái lập số lượng thực tế, chốt route expectation của từng case và chạy non-regression trên toàn bộ tập đó trước rollout.

### 9.15. Rollout SLO và control-cohort contract

Các ngưỡng stricter trong production rollout policy là mặc định ưu tiên:

- shadow tối thiểu 24 giờ;
- 1% tối thiểu 24 giờ và đủ sample;
- 5% tối thiểu 48 giờ và đủ sample;
- 10% tối thiểu 7 ngày chỉ khi manifest/runtime validation cho phép rõ ràng;
- p95 ≤5 giây, p99 ≤10 giây;
- unexpected verifier failure ≤0,5%;
- provider/rate-limit error ≤1%;
- theo dõi quota utilization, token usage và cost/request.

Nếu current production manifest chỉ cho phép tối đa 5%, không được tự nâng lên 10%; phải có một release gate riêng để thay đổi giới hạn.

Live traffic không có Gold oracle. Vì vậy:

- correctness phải đo trên reviewed sampled requests hoặc sentinel cases có oracle;
- traffic còn lại chỉ dùng operational proxies: empty citation, outside-context citation, verifier rejection, refusal rate, safe-answer rate, latency, provider error và cost;
- phải có control cohort chạy rollback route cùng thời gian;
- không gọi online citation recovery là ground-truth recall nếu không có expected citation review.

### 9.16. Preflight checklist trước khi giao implementation

- [ ] Điền tên Technical, Evaluation, Retrieval, Evidence, Runtime, Release và Legal Owner.
- [ ] Chọn canonical source tree và branch/worktree riêng.
- [ ] Ghi base commit, dirty diff hash, corpus/Gold/config/dependency fingerprints.
- [ ] Reconcile release manifest versions.
- [ ] Xác nhận full Gold answerable/unanswerable denominator.
- [ ] Freeze metric contract version và target all-hit/micro recall.
- [ ] Xác nhận fresh sealed holdout ≥100 query và custodian độc lập.
- [ ] Xác nhận candidate-pool trace đo được trước top-k context.
- [ ] Quyết định RF11 reuse/adapter và giữ exact chunk ID làm provider citation.
- [ ] Chốt exact file write scope và protected files.
- [ ] Chạy baseline command chuẩn và lưu manifest/artifact hash.
- [ ] Có ProductionRuntime provider fixture/E2E entrypoint.
- [ ] Có `/v1/ask` off/shadow/canary/serve/invalid/kill-switch integration tests.
- [ ] Có retry/cost/cache budget contract.
- [ ] Có telemetry bounded-enum/redaction/retention tests.
- [ ] Có kill-switch drill và explicit rollback retriever.
- [ ] Technical Owner và Legal Owner ký Go cho WP1.
