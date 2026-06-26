# Traffic-RAG - Kế hoạch xây dựng Gold Question v2

Ngày lập kế hoạch: 2026-06-24.

## 1. Mục tiêu

Xây dựng một bộ Gold Question đủ tin cậy để:

- đo retrieval, chất lượng câu trả lời, citation và hành vi từ chối;
- kiểm tra riêng câu hỏi hiệu lực/chuyển tiếp và câu hỏi multi-hop;
- hạn chế tối ưu quá sát bộ 40 case hiện tại;
- làm căn cứ quyết định có đưa candidate Phase 4 vào pipeline mặc định hay không;
- tái chạy được trong CI và giữ được lịch sử phiên bản.

Gold Question v2 không chỉ là danh sách câu hỏi. Mỗi case phải là một hồ sơ kiểm thử có câu trả lời chuẩn, căn cứ pháp lý, chunk nguồn, các fact bắt buộc, claim bị cấm, thời điểm áp dụng và dấu vết review.

## 2. Hiện trạng

Repo đang có bốn fixture:

| Dataset | Tổng entry | Được benchmark retrieval hiện tại dùng | Vai trò |
|---|---:|---:|---|
| `retrieval-gold-set.yaml` | 16 | 16 | Exact chunk retrieval |
| `rag-answer-gold-set.yaml` | 11 | 8 | Answer facts và refusal |
| `validity-gold-set.yaml` | 8 | 8 | Hiệu lực, thay thế, chuyển tiếp |
| `multihop-gold-set.yaml` | 8 | 8 | Tổng hợp nhiều căn cứ |
| **Tổng** | **43** | **40** | |

Ba case unanswerable trong `rag-answer-gold-set.yaml` không có `relevant_chunk_ids`, nên `research/retrieval_ablation.py` chủ động bỏ qua. Chúng hiện được kiểm tra schema nhưng chưa tham gia benchmark retrieval/answer tự động.

Các rủi ro chính của bộ hiện tại:

- số mẫu nhỏ và một số intent lặp giữa retrieval và answer set;
- coverage theo category không cân bằng;
- chưa có tập test kín, nên dễ vô tình tối ưu candidate theo chính gold set;
- evaluator chính mới đo retrieval, chưa chấm `required_facts`, `forbidden_claims`, citation và refusal;
- chưa có trường provenance/reviewer để chứng minh ai đã kiểm chứng căn cứ;
- failure còn tập trung ở `multi-hop`, `validity_transition` và `validity_action_required`.

## 3. Nguyên tắc xây dựng

1. **Question-first, source-verified:** thu thập câu hỏi từ nhu cầu người dùng thực tế trước; chỉ sau đó mới xác định answerability, căn cứ và đáp án. Case chỉ trở thành gold khi đã kiểm chứng nguồn đầy đủ.
2. **Không dùng LLM làm người phê duyệt cuối:** LLM được phép draft, phản biện và kiểm tra; con người chịu trách nhiệm duyệt gold.
3. **Một fact phải truy được về nguồn:** mọi `required_fact` phải gắn với ít nhất một chunk cụ thể.
4. **Không sửa gold để làm đẹp metric:** nếu gold sai thì sửa bằng review record; nếu retriever fail thì giữ failure.
5. **Tách dữ liệu tuning khỏi dữ liệu quyết định:** test set kín không được dùng để sửa query expansion, router hoặc reranker.
6. **Thời gian là dữ liệu bắt buộc:** câu hỏi pháp luật phụ thuộc thời điểm phải có `query_time`/`as_of_date`.
7. **Paraphrase không được tính như nhiều kiến thức độc lập:** biến thể ngôn ngữ được nhóm theo cùng `intent_id` để tránh thổi phồng cỡ mẫu.

## 4. Quy mô và ma trận coverage đề xuất

### 4.1. Mốc triển khai

- Pilot: 20 case mới để kiểm tra schema và quy trình review.
- Gold v2.0: 120 intent độc lập, tính cả case hiện có sau khi audit và loại trùng.
- Mở rộng sau v2.0: 150 case nếu coverage corpus hoặc khoảng tin cậy vẫn chưa đủ.

Không mặc định coi 43 entry hiện tại là 43 intent độc lập; bước audit phải gom các câu cùng mục đích pháp lý.

### 4.2. Phân bổ theo kiểu suy luận

| Kiểu case | Mục tiêu ở v2.0 |
|---|---:|
| Single-hop factual/procedural | 50 |
| Multi-hop, nhiều văn bản hoặc nhiều chunk | 25 |
| Hiệu lực, thay thế, bãi bỏ, chuyển tiếp | 20 |
| Unanswerable/out-of-scope/thiếu căn cứ | 15 |
| Ambiguous, adversarial hoặc dễ nhầm điều kiện | 10 |
| **Tổng** | **120** |

Đây là trục reasoning. Mỗi case đồng thời phải được gắn một domain như đăng ký xe, GPLX/điểm GPLX, xử phạt, kiểm định/khí thải, quy tắc giao thông, hạ tầng và hiệu lực văn bản.

### 4.3. Phân bổ theo độ khó

- Easy: khoảng 25%.
- Medium: khoảng 45%.
- Hard: khoảng 30%.

Mỗi domain quan trọng phải có cả câu dễ, trung bình và khó; không dùng toàn câu “đọc đúng một dòng luật”.

### 4.4. Tách tập dữ liệu

| Split | Số intent | Cách dùng |
|---|---:|---|
| Dev | 70 | Phân tích failure, phát triển router/reranker |
| Validation | 20 | Chọn cấu hình và threshold |
| Sealed test | 30 | Chỉ mở khi chốt candidate/release |

Các case hiện có sau audit nên đưa chủ yếu vào Dev vì chúng đã được dùng để phát triển Phase 1-4. Sealed test phải gồm intent mới và được lưu manifest/hash để phát hiện thay đổi ngoài quy trình.

## 5. Schema Gold Question v2

Trường tối thiểu cho mọi case:

```yaml
id: gq_v2_...
intent_id: intent_...
split: dev | validation | test
question: "..."
answerable: true
domain: vehicle_registration
reasoning_type: single_hop | multi_hop | temporal | refusal | adversarial
difficulty: easy | medium | hard
as_of_date: "2026-06-24"
expected_doc_ids: []
relevant_chunk_ids: []
expected_answer: "..."
required_facts:
  - text: "..."
    supported_by: ["DOC::chunk"]
forbidden_claims: []
expected_citations: []
source_provenance:
  author: "..."
  verified_against: "corpus_v1"
  verified_at: "YYYY-MM-DD"
review:
  devil_advocate_status: pending | passed | changes_requested
  source_check_status: pending | passed | changes_requested
  human_approval: pending | approved | rejected
  reviewer: "..."
```

Trường bổ sung theo loại:

- temporal/validity: `expected_status_at_query_time`, `expected_effective_date`, `expected_valid_until`, `expected_relationships`;
- multi-hop: `expected_hops`, mỗi hop gắn chunk;
- unanswerable: `unanswerable_reason`, `nearest_misleading_chunks`, `expected_refusal_behavior`;
- adversarial/ambiguous: `ambiguity`, `clarification_required`, `unsafe_assumption`;
- paraphrase: `variant_of`; các variant không được tăng mẫu số intent độc lập.

## 6. Quy trình tạo và duyệt một case

### Bước 1 - Chọn coverage gap và câu hỏi thực tế

Chọn ô còn thiếu trong ma trận `domain × reasoning_type × difficulty × document`. Thu thập câu hỏi theo cách người không chuyên thực sự hỏi, ưu tiên log/tình huống nghiệp vụ hoặc người dùng tự soạn. Không nhìn sẵn câu trả lời trong corpus rồi chỉ đảo thành câu hỏi. LLM chỉ được đề xuất gap hoặc biến thể, không được tự động biến câu hỏi tổng hợp thành gold.

### Bước 2 - Xác định answerability và soạn hồ sơ nguồn

Giữ nguyên ý định của câu hỏi, sau đó kiểm tra corpus có đủ căn cứ hay không. Nếu đủ, người soạn xác định thời điểm áp dụng, chunk gốc, `required_facts`, `forbidden_claims` và đáp án chuẩn. Nếu không đủ, case phải được phân loại unanswerable hoặc out-of-scope thay vì lén sửa câu hỏi cho khớp corpus.

### Bước 3 - Devil's advocate review

Reviewer phản biện tìm:

- cách hiểu khác của câu hỏi;
- điều kiện hoặc ngoại lệ bị thiếu;
- câu hỏi vô tình lộ từ khóa văn bản/chunk;
- trường hợp hệ thống có thể trả lời đúng bề mặt nhưng sai phạm vi;
- claim nghe hợp lý nhưng không có căn cứ trong corpus.

### Bước 4 - Double-check/source verification

Reviewer độc lập kiểm từng claim với đúng văn bản, điều/khoản/điểm, hiệu lực tại `as_of_date`, `expected_doc_ids` và `relevant_chunk_ids`. Không duyệt chỉ vì đáp án “có vẻ đúng”.

### Bước 5 - Human approval

Case chỉ mang trạng thái gold khi:

- source check pass;
- devil's advocate pass hoặc mọi yêu cầu sửa đã được xử lý;
- human reviewer phê duyệt;
- toàn bộ kiểm tra tự động pass.

Người soạn không tự duyệt case của mình nếu có thể bố trí reviewer thứ hai. Với validity/multi-hop, bắt buộc review độc lập.

## 7. Kiểm tra tự động cần bổ sung

### 7.1. Schema và integrity

- ID và `intent_id` không trùng.
- Mọi chunk ID tồn tại trong corpus.
- Mọi required fact có `supported_by` hợp lệ.
- Answerable case có đáp án và căn cứ; unanswerable case có lý do từ chối.
- Ngày theo ISO-8601; quan hệ hiệu lực dùng vocabulary cố định.
- Không có case test trùng hoặc gần trùng với Dev/Validation.
- Quota coverage đạt ngưỡng và không có domain bị bỏ trống.

### 7.2. Duplicate/leakage

- exact duplicate sau normalize;
- fuzzy duplicate câu hỏi;
- trùng `intent_id` giữa các split;
- đáp án/citation bị lộ trực tiếp bất thường trong câu hỏi;
- paraphrase cluster chỉ được tính một intent khi báo cáo coverage.

### 7.3. Evaluator

Giữ evaluator deterministic hiện tại cho retrieval và bổ sung evaluator answer riêng:

- required-fact recall;
- forbidden-claim rate;
- citation precision/recall;
- refusal precision/recall;
- temporal/validity correctness;
- answer completeness theo hop đối với multi-hop.

LLM-as-judge hoặc DeepEval chỉ dùng làm tín hiệu phụ cho semantic equivalence. Các điều kiện pháp lý quan trọng vẫn dựa trên fact/citation đã được con người gắn nhãn.

Promptfoo có thể được thêm sau để chạy ma trận prompt/model và CI, nhưng không thay schema nguồn hoặc evaluator deterministic của repo.

## 8. Gate nghiệm thu đề xuất

### 8.1. Gate cho dataset

- 100% schema pass và chunk ID tồn tại.
- 100% case có provenance và human approval.
- 0 duplicate intent giữa các split.
- 100% validity/multi-hop có reviewer độc lập.
- Sealed test đủ 30 intent và chưa từng dùng để tune.

### 8.2. Gate cho candidate retriever/RAG

Ngưỡng chính thức được chốt sau pilot, nhưng baseline ban đầu nên gồm:

- không giảm `All Recall@10` tổng thể so với `bm25_safe_router`;
- không có regression nghiêm trọng ở bất kỳ domain critical nào;
- supporting-doc recall và chunk recall của multi-hop phải tăng hoặc giữ;
- forbidden-claim rate bằng 0 ở nhóm critical;
- citation recall tối thiểu 95% và citation precision tối thiểu 90%;
- refusal accuracy tối thiểu 95%;
- báo cáo riêng Dev, Validation và Sealed test, kèm latency P95;
- quyết định cuối dựa trên paired case comparison/CI, không chỉ nhìn một điểm trung bình.

Không đổi default nếu candidate chỉ thắng trên Dev nhưng không lặp lại trên Sealed test.

## 9. Cấu trúc file đề xuất

```text
evals/
  gold/
    schema-v2.yaml
    dev.yaml
    validation.yaml
    test.yaml
    manifest.json
    review-log.yaml
  prompts/
    generate-gold-question.prompt.md
    devils-advocate.prompt.md
    verify-source.prompt.md
  promptfooconfig.yaml             # optional ở giai đoạn sau
tests/
  test_gold_v2_schema.py
  test_gold_v2_integrity.py
  test_gold_v2_leakage.py
research/
  gold_v2_audit.py
  answer_eval.py
```

Các file `.github/agents` hoặc `.claude/agents` có thể là adapter theo công cụ, nhưng prompt review chuẩn nên để trong `evals/prompts/` để không khóa quy trình vào một agent framework.

## 10. Lộ trình thực hiện

| Giai đoạn | Công việc | Đầu ra | Thời lượng dự kiến |
|---|---|---|---:|
| 0. Freeze | Snapshot bộ hiện tại và metric Phase 4 | manifest + baseline report | 0.5 ngày |
| 1. Audit | Gom intent trùng, lập coverage matrix, kiểm schema/căn cứ | audit report | 1 ngày |
| 2. Schema/tooling | Tạo schema v2, validator, duplicate/leakage checks | tests + scripts | 1-2 ngày |
| 3. Pilot | Soạn và review 20 case mới | pilot dataset + review log | 2 ngày |
| 4. Calibrate | Chạy BM25/Phase 4, sửa schema/quy trình chứ không sửa gold theo metric | pilot report + gate chốt | 1 ngày |
| 5. Expand | Mở rộng tới 120 intent theo quota | Dev/Validation/Test draft | 4-6 ngày |
| 6. Independent review | Phản biện, source check, human approval | approved Gold v2.0 | 2-4 ngày |
| 7. Final benchmark | Chạy retrieval + answer eval trên các split | decision report | 1 ngày |

Tổng effort dự kiến: khoảng 12-17 ngày công, phụ thuộc tốc độ review pháp lý. Nút thắt chính là kiểm chứng nguồn, không phải sinh câu hỏi.

## 11. Definition of Done

Gold Question v2 hoàn thành khi:

- có 120 intent đạt quota và được chia Dev/Validation/Sealed test;
- schema, integrity, duplicate và leakage tests đều pass;
- mọi case có answer/source/provenance/review đầy đủ theo loại;
- evaluator đo được cả retrieval lẫn answer/citation/refusal;
- có baseline report cho `bm25_safe_router`, `rerank_bm25_safe_top50` và `graph_bm25_e5_safe_full_top20`;
- có decision report nêu rõ candidate thắng/thua/hòa trên Sealed test;
- không đổi retriever mặc định chỉ dựa trên bộ 40 case cũ.

## 12. Bước triển khai đầu tiên

Bắt đầu bằng Giai đoạn 0-2, chưa sinh hàng loạt câu hỏi:

1. snapshot bốn fixture và report Phase 4 hiện tại;
2. audit 43 entry để xác định số intent thực và các khoảng trống coverage;
3. chốt schema v2 cùng rubric review;
4. viết validator và evaluator skeleton;
5. sau khi tooling pass mới soạn pilot 20 case.

Cách làm này tránh tình trạng đã soạn hàng trăm câu rồi mới phát hiện schema không đủ để đo citation, refusal hoặc hiệu lực theo thời gian.

## 13. Thiết kế hệ thống sub-agent

### 13.1. Nguyên tắc điều phối

- Sub-agent không có quyền tự phong một case thành gold.
- Agent tạo nội dung không được là agent phê duyệt cùng case.
- Reviewer chỉ đọc artifact được giao và ghi report; không tự sửa nguồn gold âm thầm.
- Mọi lần trả lại phải có `reason_code`, severity và phần cần sửa.
- Workflow fail-closed: thiếu nguồn, thiếu ngày hiệu lực, thiếu review hoặc tool lỗi thì case giữ trạng thái chưa đạt.
- Human Approver là cổng cuối và không được thay bằng biểu quyết của nhiều LLM.
- Sealed Test Custodian tách biệt với nhóm phát triển retriever; không cung cấp nội dung test cho agent tuning.

### 13.2. Agent A0 - Gold Coordinator

| Thuộc tính | Đặc tả |
|---|---|
| Nhiệm vụ | Điều phối backlog, phân agent, theo dõi trạng thái, không soạn hoặc duyệt nội dung pháp lý |
| Input | Coverage matrix, case backlog, review reports, manifest |
| Output | Work order, trạng thái case, progress report, danh sách blocker |
| Được phép | Đọc metadata; tạo assignment; chuyển trạng thái đúng rule |
| Không được phép | Viết đáp án gold; bỏ qua review; mở Sealed Test cho agent tuning |
| Pass condition | Mỗi case có owner, reviewer độc lập, lịch sử trạng thái và artifact đầy đủ |

Checklist A0:

- [ ] Gán `case_id`, `intent_id`, split và owner.
- [ ] Kiểm tra người soạn khác người source-check.
- [ ] Kiểm tra validity/multi-hop có review bắt buộc.
- [ ] Chỉ chuyển `approved` khi đủ chữ ký và test tự động pass.
- [ ] Cập nhật coverage/progress sau mỗi batch.

### 13.3. Agent A1 - Coverage Curator

| Thuộc tính | Đặc tả |
|---|---|
| Nhiệm vụ | Phân tích khoảng trống coverage và chuẩn bị brief câu hỏi, không viết đáp án |
| Input | Corpus manifest, domain taxonomy, user scenarios, failure report |
| Output | Coverage matrix, `question_brief`, quota còn thiếu, candidate user questions |
| Được phép | Đọc corpus ở mức taxonomy; đọc failure report; nhóm intent |
| Không được phép | Chọn câu chỉ vì dễ retrieve; tạo hàng loạt câu tổng hợp rồi coi là dữ liệu thực |
| Pass condition | Brief nêu rõ domain, user persona/situation, reasoning type và lý do cần case |

Checklist A1:

- [ ] Câu hỏi phản ánh nhu cầu người không chuyên.
- [ ] Không lộ điều/khoản/chunk trừ khi người dùng thực tế sẽ hỏi như vậy.
- [ ] Không trùng intent đã có.
- [ ] Đánh dấu rõ nguồn câu hỏi: user-authored, scenario-derived hoặc synthetic-gap-fill.
- [ ] Synthetic-gap-fill không vượt quota đã chốt và phải human rewrite.

### 13.4. Agent A2 - Gold Question Author

| Thuộc tính | Đặc tả |
|---|---|
| Nhiệm vụ | Biến brief thành draft case hoàn chỉnh sau khi kiểm tra answerability |
| Input | `question_brief`, corpus chunks, schema v2 |
| Output | Draft YAML + evidence map + ghi chú điểm chưa chắc chắn |
| Được phép | Tìm chunk; viết draft answer/facts/forbidden claims; đề xuất unanswerable |
| Không được phép | Tự duyệt; bịa source; đổi intent để câu khớp corpus; che giấu uncertainty |
| Pass condition | Draft đúng schema, mọi fact có source, answerability có lý do |

Checklist A2:

- [ ] Question tự chứa đủ ngữ cảnh nhưng không nhồi đáp án.
- [ ] `as_of_date` phù hợp với câu hỏi.
- [ ] `expected_doc_ids` và chunk IDs tồn tại.
- [ ] Mỗi `required_fact` map tới chunk cụ thể.
- [ ] Có ngoại lệ/điều kiện/phạm vi áp dụng cần thiết.
- [ ] Có `forbidden_claims` cho lỗi dễ mắc.
- [ ] Unanswerable case nêu rõ lý do và nearest misleading chunks.
- [ ] Không ghi `human_approval: approved`.

### 13.5. Agent A3 - Devil's Advocate Reviewer

Thiết kế này được chuyển thể từ `devils-advocate.agent.md` của `github/awesome-copilot`: tập trung tìm objection mạnh, assumption, edge case và counterexample. Khác bản gốc, agent của dự án phải xuất report có cấu trúc và được phép đề nghị cách làm rõ, nhưng không tự sửa case.

| Thuộc tính | Đặc tả |
|---|---|
| Nhiệm vụ | Stress-test câu hỏi và đáp án draft |
| Input | Draft case, taxonomy, policy review |
| Output | Danh sách issue theo severity + verdict `passed/changes_requested/rejected` |
| Được phép | Tìm ambiguity, missing exception, leakage, adversarial interpretation |
| Không được phép | Xác nhận nguồn pháp lý; thay Source Verifier; chỉnh draft trực tiếp |
| Pass condition | Không còn critical/high issue chưa xử lý |

Checklist A3:

- [ ] Có cách hiểu hợp lý thứ hai không?
- [ ] Thiếu chủ thể, loại xe, mốc thời gian hoặc điều kiện áp dụng không?
- [ ] Có thể trả lời bề mặt đúng nhưng pháp lý sai phạm vi không?
- [ ] Câu hỏi có vô tình chỉ đường thẳng tới chunk không?
- [ ] Required facts có quá rộng hoặc quá hẹp so với câu hỏi không?
- [ ] Forbidden claims đã bao phủ lỗi nguy hiểm nhất chưa?
- [ ] Unanswerable case có thực sự không đủ căn cứ hay chỉ retrieval hiện tại chưa tìm được?

### 13.6. Agent A4 - Source Verification / Doublecheck

Thiết kế này chuyển thể pipeline của `doublecheck.agent.md` từ `github/awesome-copilot`: claim extraction, source verification và adversarial check. Với Traffic-RAG, nguồn kiểm chứng ưu tiên là corpus đã version hóa; web chỉ dùng để phát hiện corpus lỗi/thời điểm mới và không được tự động thay nguồn gold.

| Thuộc tính | Đặc tả |
|---|---|
| Nhiệm vụ | Kiểm chứng độc lập từng claim và citation |
| Input | Draft case, exact corpus snapshot, validity metadata |
| Output | Claim-source matrix, mismatch report, verdict |
| Được phép | Đọc toàn chunk và context lân cận; đối chiếu metadata hiệu lực |
| Không được phép | Duyệt bằng cảm giác; dùng snippet thay văn bản; tự sửa draft |
| Pass condition | 100% required facts được support; không forbidden claim nào xuất hiện trong expected answer; hiệu lực đúng thời điểm |

Checklist A4:

- [ ] Tách expected answer thành các claim nguyên tử.
- [ ] Mỗi claim có exact quote location/chunk và quan hệ support rõ ràng.
- [ ] Kiểm tra chunk lân cận để không bỏ ngoại lệ.
- [ ] Kiểm tra văn bản có hiệu lực tại `as_of_date`.
- [ ] Kiểm tra đủ supporting docs cho multi-hop.
- [ ] Kiểm tra citation không chỉ đúng document mà đúng điều/khoản/điểm.
- [ ] Gắn `unverified`, không đoán, nếu corpus không đủ.
- [ ] Ưu tiên report issue nghiêm trọng trước.

### 13.7. Agent A5 - Dataset QA & Leakage Auditor

| Thuộc tính | Đặc tả |
|---|---|
| Nhiệm vụ | Kiểm tra schema, duplication, leakage, split và coverage toàn bộ dataset |
| Input | Batch case đã review, schema, manifest, split policy |
| Output | QA report máy đọc được + lỗi cần sửa |
| Được phép | Chạy validator/tests; normalize/fuzzy-match; kiểm manifest/hash |
| Không được phép | Chấm đúng/sai nội dung pháp lý thay Source Verifier |
| Pass condition | Toàn bộ hard gate tự động pass |

Checklist A5:

- [ ] Schema và controlled vocabulary hợp lệ.
- [ ] 100% referenced chunk tồn tại.
- [ ] Không duplicate ID/intent.
- [ ] Không near-duplicate intent xuyên split.
- [ ] Không có sealed-test leakage.
- [ ] Quota coverage và difficulty đạt yêu cầu.
- [ ] Manifest/hash khớp snapshot.
- [ ] Báo cáo phân biệt số entry, số intent và số case được từng evaluator sử dụng.

### 13.8. Agent A6 - Benchmark & Regression Evaluator

| Thuộc tính | Đặc tả |
|---|---|
| Nhiệm vụ | Chạy benchmark tái lập và tạo decision report, không chỉnh gold/candidate |
| Input | Frozen dataset, retriever/RAG candidates, metric policy |
| Output | JSON/CSV/MD report, paired comparison, regression list |
| Được phép | Chạy evaluator, Promptfoo adapter và metric phụ đã phê duyệt |
| Không được phép | Xem Sealed Test trước release gate; đổi threshold sau khi thấy kết quả; loại case fail |
| Pass condition | Command/config/version/seed được ghi lại; report đủ split/category/latency |

Checklist A6:

- [ ] Tái lập baseline `bm25_safe_router`.
- [ ] Chạy hai candidate Phase 4 đã chốt.
- [ ] Báo cáo retrieval và answer/refusal riêng.
- [ ] Báo cáo per-domain/per-reasoning, không chỉ overall.
- [ ] Có paired regressions và failure artifacts.
- [ ] Không thay threshold sau khi mở Sealed Test.
- [ ] Lưu model/prompt/corpus/gold version.

### 13.9. Human roles ngoài hệ sub-agent

| Vai trò | Trách nhiệm bắt buộc |
|---|---|
| Domain Expert / Human Approver | Chịu trách nhiệm tính đúng và đủ của expert answer; phê duyệt case |
| Sealed Test Custodian | Quản lý file/hash test kín; chỉ cấp quyền ở release gate |
| Technical Owner | Chốt schema, metric, threshold và quyết định có đổi default |

## 14. Workflow trạng thái và cơ chế bàn giao

```text
BACKLOG
  -> BRIEF_READY          (A1)
  -> DRAFTED              (A2)
  -> ADVERSARIAL_REVIEWED (A3)
  -> SOURCE_VERIFIED      (A4)
  -> HUMAN_APPROVED       (Human Approver)
  -> QA_PASSED            (A5)
  -> FROZEN               (A0 + Custodian)
  -> BENCHMARKED          (A6)
```

Nhánh trả lại:

- A3 fail → về `DRAFTED`, giữ nguyên review report.
- A4 fail → về `DRAFTED`; không cho A2 chỉ đổi citation mà bỏ qua claim sai.
- Human reject → về `BRIEF_READY` hoặc `DRAFTED` tùy nguyên nhân.
- A5 fail → sửa metadata/schema; nếu lỗi làm thay đổi ý nghĩa phải chạy lại A3 và A4.
- Case đã `FROZEN` chỉ sửa qua change request và tăng dataset version.

Mỗi handoff phải có:

- `case_id`, version và checksum;
- người/agent gửi và nhận;
- input artifact;
- verdict;
- issues theo `critical/high/medium/low`;
- timestamp;
- next action.

## 15. RACI tối thiểu

| Hoạt động | A0 | A1 | A2 | A3 | A4 | A5 | A6 | Human |
|---|---|---|---|---|---|---|---|---|
| Coverage/quota | A | R | C | I | I | C | I | C |
| Soạn draft | I | C | R | I | I | I | I | C |
| Phản biện | I | I | C | R | I | I | I | C |
| Kiểm nguồn | I | I | C | I | R | I | I | C |
| Phê duyệt pháp lý | I | I | C | C | C | I | I | A/R |
| Dataset QA | A | I | C | I | C | R | I | I |
| Freeze split | R | I | I | I | I | C | I | A |
| Benchmark | I | I | I | I | I | C | R | A |
| Đổi default | I | I | I | I | I | C | C | A/R |

`R`: thực hiện; `A`: chịu trách nhiệm cuối; `C`: được tham vấn; `I`: được thông báo.

## 16. Checklist tiến độ tổng thể

### Milestone 0 - Hiện trạng và nguồn tham khảo

- [x] Xác định 43 entry hiện có và 40 case được retrieval benchmark sử dụng.
- [x] Xác định ba unanswerable case chưa tham gia benchmark answer/refusal.
- [x] Xác định failure Phase 4 ưu tiên.
- [x] Đọc trực tiếp `doublecheck.agent.md` và `devils-advocate.agent.md`.
- [x] Đọc trực tiếp hướng dẫn golden dataset của Microsoft.
- [x] Đọc trực tiếp Code Reviewer của VoltAgent và ví dụ RAG assertions của Promptfoo.
- [x] Lập kế hoạch Gold Question v2 ban đầu.

### Milestone 1 - Audit và đặc tả

- [x] Snapshot/hash bốn fixture và report Phase 4.
- [x] Audit 43 entry, nhóm theo `intent_id`.
- [x] Lập coverage matrix hiện tại.
- [x] Chốt taxonomy domain/reasoning/difficulty ở bản kỹ thuật.
- [x] Chốt schema v2 và controlled vocabulary ở bản kỹ thuật.
- [x] Tạo rubric Human Approval.
- [x] Chốt split policy và quyền truy cập Sealed Test.

Điều kiện hoàn thành: có audit report, schema được Technical Owner và Domain Expert duyệt, không còn field bắt buộc chưa rõ nghĩa.

### Milestone 2 - Sub-agent và tooling

- [x] Tạo spec/prompt cho A0-A6 trong `evals/agents/`.
- [x] Tạo structured output schema cho từng agent.
- [x] Tạo workflow state machine và reason codes.
- [x] Viết schema/integrity validator.
- [x] Viết duplicate/leakage checker.
- [x] Viết review-log validator.
- [x] Viết answer/refusal evaluator skeleton.
- [x] Thêm unit test cho fail-closed và separation-of-duty.

Điều kiện hoàn thành: dry-run một case qua toàn workflow; agent không thể tự approve; lỗi tool/source khiến case dừng đúng trạng thái.

### Milestone 3 - Pilot 20 case

- [ ] Thu thập 20 câu hỏi thực tế theo coverage gap.
- [x] Mỗi case migration trong pilot kỹ thuật có source provenance.
- [x] A2 có 20 draft migration để dry-run tooling; chưa thay thế 20 câu hỏi mới.
- [ ] A3 phản biện 100% case.
- [ ] A4 kiểm chứng 100% case.
- [ ] Human duyệt 100% case được nhận vào pilot.
- [x] A5 kiểm tra integrity/leakage cho toàn bộ 120 case, 0 issue.
- [ ] Đo thời gian và tỷ lệ case bị trả lại ở từng gate.
- [ ] Retrospective và khóa schema v2.0-rc1.

Điều kiện hoàn thành: tối thiểu 20 intent approved, 0 critical unresolved, 100% chunk/source valid, quy trình đủ rõ để mở rộng.

### Milestone 4 - Mở rộng và review

- [x] Tạo backlog/intake template cho 77 intent còn thiếu theo đúng quota split/reasoning.
- [x] Mở rộng Dev tới 70 intent.
- [x] Mở rộng Validation tới 20 intent.
- [x] Custodian tạo Sealed Test 30 intent.
- [x] Đạt quota reasoning/domain/difficulty.
- [x] Validity và multi-hop được second-review 100%.
- [x] Unanswerable/adversarial đạt quota.
- [x] A5 pass toàn bộ dataset.
- [ ] Human sign-off Gold v2.0.

Điều kiện hoàn thành: 120 intent approved, không duplicate/leakage, manifest và review log hoàn chỉnh.

### Milestone 5 - Benchmark và quyết định

- [x] Freeze config/threshold trước khi mở Sealed Test.
- [x] Chạy baseline và các Phase 4 candidates có/không E5.
- [x] Chạy retrieval metrics trên 105 case.
- [ ] Chạy answer/citation/refusal metrics.
- [x] Phân tích cross-report regression so với true baseline.
- [x] Đánh giá latency.
- [ ] Human review toàn bộ critical failures.
- [x] Viết decision report.
- [x] Không promote Phase 4 vì không vượt true baseline.

Điều kiện hoàn thành: report tái lập được và quyết định có bằng chứng; nếu fail, default giữ nguyên.

## 17. Ma trận đảm bảo chất lượng

| Lớp đảm bảo | Chủ trì | Phát hiện | Hard gate |
|---|---|---|---|
| Q0 Schema | A5 | Thiếu field, ID/chunk sai | Có |
| Q1 User realism | A1 + Human | Câu synthetic, không giống nhu cầu thật | Có với Sealed Test |
| Q2 Adversarial | A3 | Ambiguity, edge case, leakage | Có |
| Q3 Source truth | A4 + Human | Claim sai, thiếu ngoại lệ, sai hiệu lực | Có |
| Q4 Separation | A0 | Tự soạn-tự duyệt, bỏ gate | Có |
| Q5 Leakage/split | A5 + Custodian | Trùng intent, lộ test | Có |
| Q6 Evaluation | A6 | Regression, hallucination, citation/refusal lỗi | Có khi đổi default |
| Q7 Reproducibility | A5 + A6 | Thiếu version/hash/config | Có |

Chính sách đảm bảo:

- **Fail closed:** không đủ bằng chứng đồng nghĩa chưa đạt, không phải tạm coi là đúng.
- **No silent edits:** mọi thay đổi sau source verification làm đổi nghĩa phải review lại.
- **Version everything:** corpus, gold, prompt, model, retriever config và evaluator đều có version/hash.
- **Human accountability:** expert answer và quyết định đổi default luôn có người chịu trách nhiệm.
- **Metric defense:** không dùng một LLM score duy nhất để override lỗi fact/citation deterministic.
- **Test isolation:** nội dung Sealed Test không đi vào prompt, query expansion, agent memory hoặc failure-driven tuning.

## 18. Cách sử dụng các repo tham khảo

| Repo/file | Thành phần áp dụng | Cách áp dụng trong dự án |
|---|---|---|
| `github/awesome-copilot/agents/doublecheck.agent.md` | Claim extraction, source verification, adversarial review, severity-first | Chuyển thành A4, kiểm corpus/version trước; không bê nguyên web-first workflow |
| `github/awesome-copilot/agents/devils-advocate.agent.md` | Tìm objection, assumption, edge case | Chuyển thành A3 với structured report và pass/fail gate |
| `microsoft/promptflow-resource-hub/.../copilot-golden-dataset-creation-guidance.md` | Câu hỏi thực tế, expert answer, second expert review, 100-150 Q/A | Dùng để chốt question-first, human approval và mục tiêu 120 rồi mở rộng 150 |
| `VoltAgent/.../code-reviewer.md` | Checklist-based, actionable, severity-oriented review | Dùng mẫu cấu trúc cho A5/A6 và review tooling; không dùng agent này để duyệt pháp lý |
| `promptfoo/promptfoo/examples/eval-rag-full` | So sánh nhiều RAG config, deterministic assertions và rubric assertions | Là adapter benchmark tùy chọn sau khi evaluator Python lõi ổn định |

Không copy nguyên prompt vào repo ở giai đoạn kế hoạch. Khi triển khai, mỗi prompt phải được rút gọn theo schema Traffic-RAG, kiểm license/attribution và có test chống tự duyệt, sửa nguồn hoặc bỏ qua uncertainty.
