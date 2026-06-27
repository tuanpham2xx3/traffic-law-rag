# Traffic-RAG — H1 Fresh Locked Holdout Campaign Plan

Ngày lập kế hoạch: 2026-06-27  
Trạng thái: `planned`  
Campaign tiếp theo: H2 Final Retrieval Gate  
Gold Owner/Final Approver: User

## 1. Bối cảnh

C1 đã đạt mức research với candidate `calibrated_doc_guard`:

| Metric | Safe router | BM25 reference | C1 |
|---|---:|---:|---:|
| All Recall@10 | 0.655 | 0.736 | 0.759 |
| Mean Chunk Recall@10 | 0.711 | 0.803 | 0.826 |
| Supporting Doc Recall@10 | 0.828 | 0.977 | 0.977 |
| MRR@10 | 0.616 | 0.666 | 0.689 |

C1 đạt zero regression, determinism và P95 92 ms, nhưng chưa được final-promote vì
split test trước đã bị sử dụng. Cần tạo fresh locked holdout độc lập trước khi chạy
final retrieval gate.

C2 đã đóng với quyết định `keep_c1_control`. Không mở C2-R3, không chỉnh threshold
và không đưa C2 reranker vào H1, H2 hoặc answer gate.

## 2. Mục tiêu H1

Tạo và khóa một fresh holdout đáp ứng các điều kiện:

- Đúng 30 gold questions và 30 intent mới theo `SEALED_TEST_POLICY`.
- Không lấy lại hoặc paraphrase intent đã dùng để tune.
- Bao phủ có chủ đích các domain và reasoning type quan trọng.
- Mỗi required fact có căn cứ chính xác trong corpus snapshot.
- Mỗi case được phản biện, xác minh nguồn và kiểm tra novelty độc lập.
- Gold Owner duyệt từng case trước khi khóa.
- Dataset, review chain và corpus dependencies được khóa bằng SHA-256.
- Holdout không được dùng để tune C1, prompt, query expansion hoặc answer runtime.

H1 kết thúc ở trạng thái `frozen`. Benchmark C1 trên holdout thuộc H2, không thuộc H1.

## 3. Nguyên tắc bắt buộc

1. Fail closed khi thiếu artifact, review, nguồn hoặc checksum.
2. Không dùng output, rank, score, failure list hoặc query-expansion rule của C1/C2
   để sinh câu hỏi.
3. Không dùng retriever để tìm các câu mà C1 đang yếu.
4. Author không được source-verify hoặc human-approve case mình viết.
5. Source Verifier không được human-approve.
6. Sub-agent chỉ được trả verdict kỹ thuật; không được tự đặt
   `human_approval: approved`.
7. Chỉ Gold Owner có quyền `approved` hoặc `rejected`.
8. Mọi revision làm thay đổi question, answer, fact hoặc source phải tăng version,
   tạo checksum mới và chạy lại toàn bộ review liên quan.
9. Sau khi xem sealed content, Gold Owner và những người đã được cấp nội dung không
   được dùng thông tin đó để chỉnh C1/config/prompt.
10. Không sửa sealed dataset in-place sau khi freeze.

## 4. Phạm vi

### 4.1. In scope

- Lập contamination registry.
- Lập coverage plan.
- Sinh 40–45 candidate briefs để chọn 30 intent cuối.
- Soạn full Gold v2 cases.
- Kiểm tra exact, normalized, lexical, semantic và structured-intent duplication.
- Adversarial review.
- Source verification.
- Gold Owner approval.
- Dataset QA.
- Freeze dataset, manifests, hashes và access log.

### 4.2. Out of scope

- Chạy C1 hoặc control trên fresh holdout.
- Xem retrieval rank/score của fresh questions.
- Tune C1, BM25, router, threshold hoặc query expansion.
- Tune answer prompt hoặc generator.
- Runtime/API integration.
- Graph retrieval.
- Tiếp tục C2.

## 5. Vai trò và separation of duties

| Vai trò | Người thực hiện | Trách nhiệm |
|---|---|---|
| A0 Gold Coordinator | Main agent | ID, assignment, state, version, checksum và handoff |
| A1 Coverage Curator | Sub-agent | Gap analysis và question briefs |
| A2 Gold Question Author | Sub-agent | Soạn full case theo schema |
| A3 Devil's Advocate | Sub-agent độc lập | Tìm ambiguity, leakage, missing condition/exception |
| A4 Source Verifier | Sub-agent độc lập | Kiểm từng claim với nguồn và corpus |
| A5a Dedup Auditor | Tool/sub-agent | Exact, normalized và near-lexical duplicate |
| A5b Intent Auditor | Sub-agent độc lập | Semantic duplicate và intent leakage |
| Dataset QA | Main agent/tool | Schema, integrity, quota, review và manifest checks |
| Gold Owner | User | Approve, revise, reject hoặc yêu cầu source check |
| Sealed Test Custodian | Người được chỉ định | Giữ sealed content, access control, hash và freeze |
| A6 Benchmark Evaluator | Chỉ dùng ở H2 | Chạy frozen control và C1 sau khi H1 freeze |

Một agent không được đồng thời làm A2 và A4 trên cùng case. A3 và A4 không được
phê duyệt thay Gold Owner.

## 6. Coverage plan

Sinh 40–45 briefs ban đầu. Sau novelty check và review, chọn đúng 30 intent cuối.

### 6.1. Quota theo reasoning type

| Reasoning type | Số intent cuối |
|---|---:|
| `single_hop` | 10 |
| `multi_hop` | 6 |
| `temporal` | 5 |
| `adversarial` | 5 |
| `refusal` | 4 |
| **Tổng** | **30** |

### 6.2. Domain cần bao phủ

- `vehicle_registration`
- `license_points_recovery`
- `driver_license`
- `sanctions`
- `inspection`
- `traffic_rules`
- `road_infrastructure`
- `validity_effective_date`
- `validity_repeal`
- `validity_replacement`
- `validity_transition`
- `validity_license`
- `validity_action_required`

Coverage Curator phải tránh để một điều luật, một văn bản hoặc một answer template
chiếm tỷ trọng quá lớn. Báo cáo coverage phải đếm unique intent cluster, không chỉ
đếm số hàng.

## 7. State machine

Workflow chính:

```text
backlog
  -> brief_ready
  -> drafted
  -> novelty_checked
  -> adversarial_reviewed
  -> source_verified
  -> human_approved
  -> qa_passed
  -> frozen
```

Luồng trả lại:

- Brief không đạt coverage: `brief_ready -> backlog`.
- Draft có lỗi: quay lại `drafted`.
- Novelty không đạt: `rejected` hoặc soạn intent mới.
- A3/A4 yêu cầu sửa: quay lại `drafted`, tăng version/checksum.
- Gold Owner yêu cầu sửa: quay lại `drafted`, chạy lại novelty, A3 và A4.
- QA fail: quay lại bước tạo ra lỗi; không được sửa silent.

Mọi handoff phải có:

- `case_id`
- `case_version`
- `checksum`
- `sender`
- `receiver`
- `verdict`
- `issues`
- `timestamp`
- `next_action`

## 8. Work breakdown

### H1-00 — Freeze protocol trước khi authoring

#### Công việc

- Chốt mục tiêu đúng 30 final intents.
- Chốt coverage quota.
- Chốt corpus snapshot và `as_of_date` policy.
- Chốt novelty thresholds và override rules.
- Chỉ định Sealed Test Custodian.
- Chốt danh sách người/agent được xem từng loại artifact.
- Tạo campaign ID và directory.

#### Acceptance

- Protocol được Gold Owner đồng ý.
- Không còn threshold nào được để mở để chỉnh theo kết quả.
- Có role assignment và access matrix.

### H1-01 — Lập contamination registry

Registry phải bao phủ mọi query/intent đã có khả năng được dùng để tune hoặc ra
quyết định:

- `evals/gold/dev.yaml`
- `evals/gold/validation.yaml`
- `evals/gold/test.yaml` đã consumed
- fixtures và legacy gold sets
- intake, backlog và pilot questions
- C1/C2 actionable cases
- answer-evaluation questions
- failure reports
- campaign CSV/JSON/log chứa query
- query logs hoặc tài liệu đã được dùng để tune

Mỗi artifact lưu:

- path;
- SHA-256;
- record/case ID;
- raw question nếu quyền truy cập cho phép;
- normalized question;
- structured intent fingerprint;
- exposure status;
- lý do đưa vào registry.

#### Fail-closed conditions

- Thiếu artifact đã biết.
- Artifact hash mismatch.
- Không xác định được exposure status.
- Tool đọc hoặc index registry lỗi.

#### Acceptance

- Registry có version và SHA-256.
- Có inventory report theo artifact và số intent.
- Gold Coordinator xác nhận registry đủ để chạy novelty checks.

### H1-02 — Tạo coverage briefs

A1 tạo 40–45 question briefs, chưa viết expected answer.

Mỗi brief gồm:

- brief ID;
- domain;
- reasoning type;
- difficulty;
- user goal;
- actor;
- legal issue;
- action/object;
- conditions/exceptions;
- temporal dimension;
- requested outcome;
- expected authority type;
- answerable/refusal rationale;
- novelty rationale;
- known collision risks.

#### Hard rules

- Không xem C1/C2 retrieval results.
- Không chọn intent vì biết candidate đang fail.
- Không copy rồi thay đổi chủ thể, số tiền, ngày hoặc cách diễn đạt.
- Không đưa đáp án hay citation vào question.

#### Acceptance

- 40–45 briefs đủ coverage.
- Mỗi brief có novelty rationale.
- Không có brief phụ thuộc C1/C2 failure information.

### H1-03 — Pre-screen briefs

A5a/A5b kiểm novelty ở mức brief trước khi A2 tốn công viết full case.

Kết quả:

- `distinct_candidate`
- `review_required`
- `duplicate_intent`
- `insufficient_evidence`

Brief `duplicate_intent` bị loại. Brief `review_required` phải được hai reviewer
đánh giá độc lập trước khi chuyển sang authoring.

#### Acceptance

- Có ít nhất 30 brief đủ mạnh và một lượng dự phòng.
- Không còn collision chưa xử lý ở nhóm được giao cho A2.

### H1-04 — Author full Gold v2 cases

A2 tạo full case theo `evals/gold/schema-v2.yaml`.

Trường bắt buộc:

- `id`
- `intent_id`
- `split`
- `status`
- `question`
- `answerable`
- `domain`
- `reasoning_type`
- `difficulty`
- `as_of_date`
- `expected_doc_ids`
- `relevant_chunk_ids`
- `expected_answer`
- `required_facts`
- `forbidden_claims`
- `expected_citations`
- `source_provenance`
- `review`

Metadata campaign bổ sung trong envelope/review log:

- `case_version`
- `draft_checksum`
- `brief_id`
- `author`
- `created_at`
- `novelty_evidence_ref`

#### Quality rules

- Question phản ánh cách người dùng thực tế hỏi.
- Question tự chứa đủ ngữ cảnh.
- Xác định answerable/unanswerable trước khi viết expected answer.
- Mỗi required fact có exact `supported_by`.
- Expected answer không vượt quá căn cứ.
- Ghi đủ chủ thể, phạm vi, điều kiện, ngoại lệ và thời điểm.
- Question không chứa chunk ID, evaluator term hoặc answer leakage.

### H1-05 — Novelty and leakage gate

Mỗi full case phải qua bốn tầng.

#### L0 — Exact identity

Hard reject nếu:

- trùng `id`;
- trùng `intent_id`;
- trùng canonical question hash;
- cùng intent xuất hiện ở split khác.

#### L1 — Normalized exact

Normalization phải gồm:

- Unicode NFC/NFKC;
- casefold;
- chuẩn hóa ký tự `đ/d`;
- chuẩn hóa khoảng trắng và dấu câu;
- chuẩn hóa cách viết số, đơn vị và citation aliases.

Normalized question giống nhau là hard reject.

#### L2 — Near lexical

Dùng tối thiểu:

- token Jaccard;
- character n-gram cosine;
- sequence similarity.

Pre-registered thresholds:

| Kết quả | Xử lý |
|---|---|
| Bất kỳ score `>= 0.92` hoặc Jaccard `>= 0.85` | Block, phải viết intent khác |
| Score trong khoảng `0.75–0.92` | Bắt buộc manual intent review |
| Dưới review band | Vẫn phải qua L3 |

Không tự động pass chỉ vì lexical score thấp.

#### L3 — Semantic and structured intent

So sánh embedding và fingerprint:

```text
user_goal
+ legal_issue
+ actor
+ action/object
+ conditions/exceptions
+ time
+ requested_outcome
+ gold_source
```

| Semantic score | Xử lý |
|---|---|
| `>= 0.90` | Hard block |
| `0.82–0.90` | Hai reviewer độc lập phải xác nhận distinct |
| `< 0.82` | Vẫn kiểm structured intent |

Trùng `user_goal + legal_issue + conditions`, hoặc chỉ đổi tên, số, ngày hay cách
diễn đạt, vẫn là duplicate intent.

Embedding chỉ dùng để tìm collision candidate; không phải bằng chứng duy nhất để
pass. Reviewer bất đồng thì case bị quarantine và chuyển Gold Owner phân xử.

#### Novelty evidence bắt buộc

- nearest historical case ID;
- lexical scores;
- semantic score;
- fingerprint comparison;
- A5a verdict;
- A5b verdict;
- unresolved disagreement;
- Gold Owner override và lý do, nếu có.

#### Acceptance

- Không có hard duplicate.
- Không còn review-band pair chưa xử lý.
- Không có split leakage.
- Không có candidate-shaped intent lấy từ C1/C2 failures.

### H1-06 — A3 adversarial review

A3 kiểm:

- ambiguity;
- nhiều cách hiểu hợp lý;
- thiếu chủ thể hoặc ngữ cảnh;
- thiếu điều kiện hoặc ngoại lệ;
- temporal ambiguity;
- answer leakage;
- giả định nguy hiểm;
- false refusal;
- paraphrase hoặc disguised duplicate intent;
- câu hỏi bị viết để ép khớp corpus.

Verdict:

- `passed`
- `changes_requested`
- `rejected`

A3 chỉ pass khi không còn critical/high issue. A3 không sửa trực tiếp case và không
xác nhận căn cứ pháp lý thay A4.

### H1-07 — A4 source verification

A4 tách expected answer thành claim nguyên tử và kiểm:

1. Mỗi claim có exact chunk support.
2. Đọc chunk lân cận để tìm điều kiện, phạm vi và ngoại lệ.
3. Đối chiếu văn bản có thẩm quyền với corpus transcription.
4. Kiểm hiệu lực tại `as_of_date`.
5. Multi-hop có đủ supporting docs/chunks.
6. Citation đúng văn bản, điều, khoản và điểm.
7. Expected answer không chứa forbidden claim.
8. Không có corpus ingestion gap làm sai answerability.

A4 chỉ pass khi 100% required facts được support.

Với refusal, A4 phải phân loại:

- `out_of_scope`
- `missing_evidence`
- `ambiguous_unanswerable`

Retrieval failure không phải lý do hợp lệ để gán `answerable: false`.

### H1-08 — Gold Owner approval

Gold Owner nhận workbook chỉ sau khi case đã qua novelty gate, A3 và A4.
Workbook không chứa rank, score hoặc output của C1/control.

Gold Owner chọn:

- `approved`
- `revise`
- `rejected`
- `needs_source_check`

Checklist duyệt:

- [ ] Câu hỏi tự nhiên và tự chứa đủ ngữ cảnh.
- [ ] Chỉ có một cách hiểu dự kiến, hoặc ambiguity được xử lý rõ.
- [ ] Answerability đúng với corpus/phạm vi.
- [ ] Expected answer đúng, đủ và không vượt nguồn.
- [ ] Chủ thể, điều kiện, ngoại lệ và thời gian chính xác.
- [ ] Mỗi required fact có exact source.
- [ ] Citation đúng văn bản, điều, khoản và điểm.
- [ ] Forbidden claims bao phủ các suy diễn nguy hiểm chính.
- [ ] Novelty evidence đủ thuyết phục.
- [ ] A3 không còn critical/high issue.
- [ ] A4 đã pass 100% claims.
- [ ] Reviewer không phải author của case.

Approval record:

- reviewer identity;
- timestamp;
- case version;
- checksum;
- verdict;
- notes;
- chữ ký hoặc tài khoản truy vết được.

Chỉ `approved` mới được chuyển sang authoritative QA.

### H1-09 — Revision loop

Bất kỳ thay đổi nào đối với question, expected answer, required facts, forbidden
claims, expected citations hoặc sources đều phải:

1. Tăng `case_version`.
2. Tạo `draft_checksum` mới.
3. Ghi diff vào append-only review log.
4. Reset novelty verdict.
5. Reset A3 verdict.
6. Reset A4 verdict.
7. Reset human approval.
8. Chạy lại novelty gate.
9. Chạy lại A3.
10. Chạy lại A4.
11. Gold Owner duyệt lại.
12. Chạy lại QA.

Không reuse approval hoặc review từ version cũ.

### H1-10 — Dataset QA

Authoritative QA chạy sau human approval. Có thể chạy preflight QA sớm để tiết kiệm
vòng, nhưng preflight không thay thế final QA.

QA kiểm:

- schema validation;
- unique ID và intent;
- exact/near/semantic duplicate evidence;
- split leakage;
- chunk/doc existence;
- review completeness;
- case version/checksum integrity;
- coverage quota;
- answerable/refusal counts;
- manifest completeness;
- entry, intent và evaluator-eligible counts;
- old RC1 test được đánh dấu `retired/consumed`.

Hard fail:

- exact duplicate;
- duplicate intent;
- unresolved similarity review;
- missing chunk/doc;
- missing review;
- pending approval;
- unverified claim;
- critical/high open issue;
- checksum mismatch;
- tool failure;
- quota shortfall.

### H1-11 — Freeze

Sealed Test Custodian chỉ freeze khi final QA pass.

Manifest phải hash:

- sealed dataset;
- contamination registry;
- corpus snapshot;
- chunks/index dependencies;
- schema;
- taxonomy;
- coverage plan;
- question briefs;
- novelty report;
- A3 review;
- A4 source check;
- human approval workbook;
- review log;
- QA report;
- freeze record.

Manifest metadata:

- campaign ID;
- dataset version;
- 30 entries;
- 30 unique intents;
- taxonomy counts;
- corpus version/hash;
- Git commit;
- custodian;
- approved by/time;
- frozen at;
- artifact hashes;
- prior test retirement reference;
- `max_runs: 1`;
- `status: frozen`.

Sau freeze:

- Không sửa in-place.
- Tuning-facing artifact chỉ chứa IDs, counts, status và hashes.
- Sealed content nằm trong restricted storage.
- Mọi access được ghi append-only.
- H1 không chạy benchmark.

## 9. Artifact layout

```text
evals/gold/h1/
  campaign-protocol.yaml
  access-matrix.yaml
  coverage-plan.yaml
  question-briefs.yaml
  contamination-registry.json
  drafts.yaml
  novelty-report.json
  reviews/
    adversarial-review.yaml
    source-check.yaml
    intent-review.yaml
  human-approval-workbook.csv
  human-approval-workbook.html
  review-log.yaml
  qa-report.json
  sealed/
    holdout.yaml
    manifest.json
    freeze-record.md
    access-log.jsonl
```

Tên và vị trí cuối có thể thay đổi để phù hợp với access control, nhưng manifest
phải ghi path và hash chính xác của từng artifact.

## 10. Tracking board

| ID | Work item | Owner | Dependency | Status |
|---|---|---|---|---|
| H1-00 | Freeze campaign protocol | A0 + Gold Owner | None | Todo |
| H1-01 | Build contamination registry | A0/A5a | H1-00 | Todo |
| H1-02 | Create coverage plan and briefs | A1 | H1-00 | Todo |
| H1-03 | Pre-screen brief novelty | A5a/A5b | H1-01, H1-02 | Todo |
| H1-04 | Author full cases | A2 | H1-03 | Todo |
| H1-05 | Run full novelty/leakage gate | A5a/A5b | H1-04 | Todo |
| H1-06 | Adversarial review | A3 | H1-05 | Todo |
| H1-07 | Source verification | A4 | H1-06 | Todo |
| H1-08 | Human approval | Gold Owner | H1-07 | Todo |
| H1-09 | Resolve revisions | A0/A2/A3/A4/A5 | H1-08 | Todo |
| H1-10 | Final dataset QA | Dataset QA | H1-08/H1-09 | Todo |
| H1-11 | Freeze and sign manifest | Custodian | H1-10 | Todo |
| H1-12 | H1 decision note and H2 handoff | A0 + Gold Owner | H1-11 | Todo |

Status values:

- `Todo`
- `In progress`
- `Blocked`
- `Done`
- `Rejected`

## 11. Exit gate

H1 chỉ được đánh dấu hoàn tất khi:

```text
30/30 entries
30/30 unique intents
30/30 novelty checks resolved
30/30 adversarial reviews passed
30/30 source verifications passed
30/30 Gold Owner approved
100% schema valid
0 duplicate/leakage unresolved
0 critical/high issue
0 pending/unverified claim
coverage quota satisfied
all hashes reproducible
sealed access verified
old test retired/consumed
```

Kết quả cuối:

- Pass: `fresh_holdout_frozen_ready_for_h2`
- Fail: `h1_not_frozen`

Không có trạng thái partial pass.

## 12. Handoff sang H2

Handoff chỉ cung cấp cho Benchmark Evaluator:

- sealed dataset access theo quy trình;
- manifest và expected hashes;
- corpus/index hashes;
- pre-registered H2 command;
- control/candidate config hashes;
- one-run policy;
- invalid-run rules.

Không cung cấp C1/control output cho Gold Author, Source Verifier hoặc Gold Owner
trong thời gian duyệt H1. H2 chỉ được mở sau khi candidate, control, metric
definitions, SLA và decision rules đã được freeze.

## 13. Rủi ro và biện pháp kiểm soát

| Rủi ro | Kiểm soát |
|---|---|
| Paraphrase được coi là intent mới | Kiểm tra lexical, semantic và structured intent |
| Holdout bị thiết kế theo lỗi C1 | Blind authoring; cấm dùng C1/C2 outputs |
| LLM đồng thuận nhưng nguồn sai | A4 kiểm authoritative source và corpus |
| Refusal do ingestion/retrieval fail | Kiểm exhaustive scope và corpus gap |
| Revision giữ lại approval cũ | Version/checksum mới và reset toàn bộ review |
| Gold Owner vô tình tune sau khi xem holdout | Tách vai trò và cấm dùng sealed content để chỉnh runtime |
| Hash chỉ bao phủ main YAML | Manifest hash toàn bộ artifact chain |
| Tool failure bị bỏ qua | Fail closed |
| Một legal provision chi phối dataset | Coverage cap và unique intent cluster report |
| Hạ tầng lỗi dẫn đến mở test nhiều lần | Pre-register invalid-run rule và access log |

## 14. Quyết định cần Gold Owner xác nhận trước khi bắt đầu

- Chấp nhận đúng 30 final intents theo policy hiện tại.
- Chấp nhận quota reasoning trong mục 6 hoặc yêu cầu điều chỉnh trước H1-00.
- Xác nhận Gold Owner là người duy nhất có quyền `approved`.
- Chỉ định hoặc ủy quyền Sealed Test Custodian.
- Cam kết không dùng nội dung holdout để chỉnh C1/config/prompt sau khi duyệt.
- Phê duyệt novelty thresholds trước khi chạy.

