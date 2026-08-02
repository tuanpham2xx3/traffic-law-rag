# POL-01 — Kế hoạch fix tận gốc over-refusal / “police quá chặt”

Ngày lập lại: 2026-07-04  
Trạng thái: Draft v2 — cần triển khai theo phase, không hotfix lẻ  
Phạm vi: backend runtime, clarification/intake, retriever, source verifier, error taxonomy, observability, test/eval, rollout  
Không thuộc phạm vi: sửa UI copy đơn thuần, tắt source verifier, hard-code câu trả lời trong FE

## 0. Executive summary

Người dùng đang gặp lỗi:

```text
Vượt đèn đỏ bị phạt bao nhiêu tiền?
→ Cần làm rõ: loại phương tiện?
→ Xe máy
→ Lỗi có kiểm soát
```

Kết luận từ kiểm tra runtime:

- BE đã chạy release mới, không phải “chưa restart”.
- Request mới vẫn có thể `status=refused`, `error_class=source_verification_failed`.
- Root cause không nằm ở một module “police” đơn lẻ, mà là cả pipeline fail-closed:

```text
User message
→ clarification/intake
→ resolved query
→ retriever
→ LLM answer JSON
→ citation/source verifier
→ request status / FE error
```

Vấn đề chính: hệ thống đang đúng khi không cho trả lời không có nguồn, nhưng đang sai ở chỗ không cấp đủ context/evidence đúng cho verifier. Kết quả là câu hỏi hợp lệ bị từ chối quá nhiều.

Mục tiêu của POL-01:

1. Giảm over-refusal cho câu hỏi giao thông phổ thông.
2. Không hy sinh an toàn citation.
3. Mọi refusal phải phân loại được nguyên nhân thật.
4. Có golden/e2e tests chứng minh “chat được” chứ không chỉ “không crash”.

## 1. Sự thật đã xác minh

### 1.1 BE đã restart đúng release

Tại thời điểm kiểm tra:

```text
traffic-rag-api RUNNING
cwd=/home/tuan/traffic-rag-local/app/releases/clarification-original-ec156b9-20260704
```

File runtime có:

```text
ORIGINAL_MESSAGE_SLOT
```

=> Không được tiếp tục giả định “chưa deploy”. Lỗi còn lại nằm ở pipeline retrieval/source verification.

### 1.2 Request vẫn bị refused ở DB

Ví dụ request gần nhất:

```text
status=refused
error_class=source_verification_failed
citations=[]
source_verdict=source_verification_failed
route_decision.signals.penalty=true
rollback_used=true
selected_retriever_variant=bm25_safe_router
```

=> Router nhận đây là câu hỏi penalty, nhưng retrieval/generation/verifier không cho ra citation hợp lệ.

### 1.3 Retriever lấy sai context cho “vượt đèn đỏ”

Resolved query sau fix context có dạng:

```text
Original request: Vượt đèn đỏ bị phạt bao nhiêu tiền?
User-provided facts: vehicle_type=motorcycle.
Question: Under currently effective Vietnamese traffic law...
```

Nhưng top retrieval lại có các chunk như:

- hàng hóa “vượt phía trước/sau”;
- “vượt xe”;
- “vượt quá quy định được phép chở”;
- các chunk không chứa “đèn tín hiệu giao thông”.

=> Chữ “vượt” đang gây nhiễu mạnh hơn “đèn đỏ”.

## 2. Root causes cần fix

### RC1 — Clarification state không đủ bền

Đã vá một phần bằng hidden slot `__original_message`, nhưng cần hoàn thiện:

- pending cũ thiếu original message vẫn lỗi;
- resolved query chưa có canonical intent/topic rõ;
- hidden state chưa có schema/version;
- chưa có fallback đọc original message từ chat history bằng `original_message_id`.

### RC2 — Retriever thiếu intent-aware ranking

BM25 hiện không hiểu cụm pháp lý “vượt đèn đỏ” là shorthand cho:

```text
không chấp hành hiệu lệnh của đèn tín hiệu giao thông
```

Cần query expansion + boost/dampen theo intent, không chỉ thêm synonym thô.

### RC3 — Source verifier đang fail-closed đúng, nhưng error taxonomy quá thô

`source_verification_failed` hiện gộp nhiều lỗi:

- retrieval không có evidence đúng;
- provider trả citation rỗng;
- provider cite ngoài allowed context;
- answer unsupported;
- validity metadata missing;
- JSON/output malformed hoặc provider fallback.

Không phân biệt được thì không thể fix tận gốc.

### RC4 — Không có pre-generation evidence gate

Hệ thống vẫn gọi Gemini dù top retrieved chunks sai chủ đề. Sau đó verifier từ chối. Đây là tốn tài nguyên và tạo UX “lỗi có kiểm soát”.

Cần gate trước LLM:

```text
Nếu intent=traffic_light_violation mà top-k không có chunk đèn tín hiệu,
không gọi provider; chạy fallback retrieval hoặc trả error có hướng dẫn.
```

### RC5 — Không có deterministic grounded path cho câu phổ biến

Các penalty phổ biến có cấu trúc rõ. Nếu đã retrieve đúng chunk, có thể dựng answer grounded ổn định thay vì phụ thuộc hoàn toàn vào LLM citation behavior.

### RC6 — Test coverage thiếu e2e “chat được”

Unit tests có, nhưng chưa đủ:

- e2e `/v1/ask` → clarification → reply slot → request completed;
- citation resolver trả official text;
- FE không hiện controlled error;
- refusal metrics giảm trên bộ câu hỏi phổ thông.

## 3. Thiết kế mục tiêu

### 3.1 Không nới verifier thành trả lời bừa

Luật bất biến:

- Legal answer phải có citation hợp lệ.
- Citation phải nằm trong retrieved/allowed context.
- Claim chính phải được support bởi chunk.
- Nếu câu hỏi về hiệu lực/thời gian, cited chunks phải có validity metadata đủ.

Không chấp nhận:

- Cho citation rỗng pass.
- FE tự render câu trả lời hard-code.
- Tắt source verifier.
- Retry provider vô hạn để “may ra có citation”.

### 3.2 Pipeline mới

```text
User message
→ Intake normalize + intent
→ Clarification state v2
→ Canonical resolved query
→ Intent-aware retrieval
→ Retrieval quality gate
   ├─ fail → fallback retrieval
   ├─ still fail → typed recoverable error
   └─ pass
→ deterministic grounded answer if eligible
   └─ else LLM generation
→ source verifier
→ typed final result
```

### 3.3 Error taxonomy mới

Giữ parent class để tương thích:

```json
{
  "class": "source_verification_failed",
  "subclass": "provider_empty_citations"
}
```

Subclasses bắt buộc:

- `retrieval_no_relevant_evidence`
- `retrieval_wrong_topic`
- `provider_empty_citations`
- `provider_citation_outside_context`
- `source_required_fact_unsupported`
- `source_validity_metadata_missing`
- `provider_output_malformed`
- `intake_policy_refused`
- `intake_out_of_scope`

Ưu tiên phân loại khi nhiều lỗi cùng lúc:

1. Nếu retrieval quality gate fail trước khi gọi provider → `retrieval_no_relevant_evidence` hoặc `retrieval_wrong_topic`.
2. Nếu retrieval pass nhưng provider không trả citation → `provider_empty_citations`.
3. Nếu provider trả citation không nằm trong allowed set → `provider_citation_outside_context`.
4. Nếu citation hợp lệ về ID nhưng source verifier không support claim → `source_required_fact_unsupported`.
5. Nếu lỗi do hiệu lực/metadata → `source_validity_metadata_missing`.

Không được ghi đè root cause sớm bằng lỗi muộn hơn. Ví dụ retrieval đã fail gate thì không gọi provider để rồi biến thành `provider_empty_citations`.

User-facing copy phải dựa trên subclass, không chỉ class chung.

## 4. Implementation plan

### Phase 1 — Diagnostics + taxonomy

File chính:

- `traffic_rag/runtime/__init__.py`
- `traffic_rag/runtime/source_verification.py`
- `traffic_rag/api/app.py`
- `traffic_rag/storage/sqlite.py` nếu cần lưu thêm safe meta

Việc làm:

1. Tách các nhánh trước khi `_refusal("source_verification_failed")`.
2. Thêm `error.subclass`.
3. Thêm `meta.failure_stage`.
4. Thêm `meta.safe_retrieval_diagnostics`:
   - selected retriever;
   - retrieved chunk IDs;
   - top doc IDs;
   - route decision;
   - retrieval filters;
   - không chứa raw secret/token.
5. Request status DB lưu full safe meta.

Acceptance:

- Với provider trả citation rỗng, DB có `subclass=provider_empty_citations`.
- Với citation ngoài context, DB có `subclass=provider_citation_outside_context`.
- Với retrieval không có chunk đúng topic, DB có `subclass=retrieval_no_relevant_evidence` hoặc `retrieval_wrong_topic`.

### Phase 2 — Clarification state v2

File chính:

- `traffic_rag/intake/clarification.py`
- `traffic_rag/repositories/clarification.py`
- `traffic_rag/api/app.py`
- `tests/production/test_clarification_gate.py`

Schema encrypted slots:

```json
{
  "__schema_version": "clarification_state_v2",
  "__original_message": "Vượt đèn đỏ bị phạt bao nhiêu tiền?",
  "__intent": "traffic_light_violation",
  "__canonical_topic": "traffic_signals_penalty",
  "vehicle_type": "motorcycle"
}
```

Public decision must expose only:

```json
{
  "vehicle_type": "motorcycle"
}
```

Fallback for old pending records:

1. If `__original_message` exists, use it.
2. Else fetch original user message from chat history via `original_message_id`.
3. Else return typed error:

```text
clarification_context_expired
```

User message:

```text
Phiên làm rõ cũ thiếu ngữ cảnh. Vui lòng bấm Hỏi câu mới.
```

Acceptance:

- Pending created before v2 does not silently build generic query.
- Resolved query always includes original request or fails with typed recoverable error.

### Phase 3 — Intent-aware retrieval v2

File chính:

- `traffic_rag/runtime/retriever.py`
- `tests/test_retriever_runtime.py`
- `tests/fixtures/common-traffic-questions.yaml`

Add canonical traffic-signal mapping:

```python
traffic_light_violation:
  positive_terms:
    - "đèn đỏ"
    - "đèn tín hiệu"
    - "tín hiệu giao thông"
    - "không chấp hành hiệu lệnh của đèn tín hiệu giao thông"
  target_doc_ids:
    - "ND-168-2024"
  preferred_topics:
    - "penalty_points"
  negative_terms:
    - "vượt xe"
    - "cấm vượt"
    - "vượt phía trước"
    - "vượt quá số người"
```

Legal dimensions phải nhận diện hoặc làm rõ:

- `vehicle_type`: motorcycle, car, other; không tự áp cho mọi phương tiện.
- `signal_type`: red_light, yellow_light, traffic_signal_general nếu user nói mơ hồ.
- `exception_context`: rẽ phải khi đèn đỏ có biển/đèn phụ cho phép; hiệu lệnh người điều khiển giao thông; xe ưu tiên.
- `consequence_context`: có gây tai nạn hay không, nếu mức phạt/điểm phụ thuộc hậu quả.
- `validity_time`: hiện nay / năm cụ thể / trước-sau mốc hiệu lực.

Nếu thiếu dimension thật sự làm thay đổi câu trả lời, clarification phải hỏi thêm; nếu không làm thay đổi claim chính thì không hỏi lan man.

Ranking rules:

1. If normalized query contains `den do` or `den tin hieu`, inject canonical legal phrase.
2. Boost chunks containing `đèn tín hiệu giao thông`.
3. Prefer currently effective sanction documents via validity metadata; do not blindly hard-code `ND-168-2024` if corpus later marks replacement/amendment.
4. Dampen chunks with “vượt xe / cấm vượt / vượt phía trước” when they do not contain signal terms.
5. Keep deterministic tie-break by rank/chunk_id.

Acceptance:

- Query “Vượt đèn đỏ bị phạt bao nhiêu tiền? Xe máy” retrieves correct signal penalty chunk top 3.
- Query “Ô tô vượt đèn đỏ phạt bao nhiêu?” retrieves correct car signal penalty chunk top 3.
- Query “Vượt xe nơi cấm vượt phạt bao nhiêu?” must still retrieve overtaking chunks, not signal chunks.
- Query không dấu/typo “vuot den do xe may phat bao nhieu” retrieves the same target class.
- Query ambiguous “rẽ phải khi đèn đỏ” must not blindly answer generic red-light penalty if exception context is needed.

### Phase 4 — Retrieval quality gate

File mới đề xuất:

- `traffic_rag/runtime/evidence_gate.py`

Contract:

```python
EvidenceGateResult(
    passed: bool,
    reason_code: str,
    required_terms: tuple[str, ...],
    matched_chunk_ids: tuple[str, ...],
)
```

For `traffic_light_violation`:

- must match at least one retrieved chunk containing:
  - `đèn tín hiệu`, or
  - `tín hiệu giao thông`, or
  - canonical known chunk/article/metadata for traffic signal violation.

If fail:

1. Run fallback retrieval with expanded canonical query.
2. If still fail, do not call provider.
3. Return typed error `retrieval_no_relevant_evidence`.

Acceptance:

- Provider is not called with irrelevant “vượt xe” context for red-light query.
- Metrics record fallback attempt.
- Gate supports canonical metadata/article IDs as well as keywords, so OCR/chunk wording differences do not create a new over-refusal.

### Phase 5 — Deterministic grounded answer path

File mới đề xuất:

- `traffic_rag/runtime/deterministic_penalties.py`

Supported first intents:

1. `traffic_light_violation`
2. `helmet_penalty`
3. `speeding_penalty`
4. `alcohol_penalty`

Minimum viable v1: only `traffic_light_violation` and `helmet_penalty`.

Rules:

- Only answer if required citation chunks are present and resolvable.
- Answer text must be assembled from structured facts extracted from verified chunks, not from hand-written legal assumptions.
- Structured facts must include:
  - document ID and official symbol;
  - article/clause/point;
  - vehicle type applicability;
  - monetary penalty range;
  - penalty points / license consequence if present;
  - effective-date status.
- Return citations from chunk IDs.
- Still pass through source verifier, or through a deterministic verifier with an explicit contract and tests equivalent to source verifier.

Acceptance:

- Red-light motorcycle flow completes without LLM dependency if citations are present.
- No deterministic answer without citation.
- Citation resolver must resolve returned citation to public official text shown in UI.

### Phase 6 — User-facing error contract

BE response should include:

```json
{
  "error": {
    "class": "source_verification_failed",
    "subclass": "retrieval_no_relevant_evidence",
    "user_message": "Mình chưa tìm được điều khoản phù hợp trong bộ dữ liệu hiện tại. Bạn thử hỏi rõ loại xe/hành vi hơn hoặc bấm Hỏi câu mới."
  }
}
```

FE can render `user_message`; fallback to generic only if missing.

Acceptance:

- User never sees one generic “Lỗi có kiểm soát” for all causes.
- FE does not need to infer backend failure reason.

## 5. Test plan

### 5.1 Unit tests

Add/update:

- `tests/test_retriever_runtime.py`
  - red-light motorcycle top-3 exact target.
  - red-light car top-3 exact target.
  - overtaking query remains overtaking, not traffic signal.

- `tests/test_runtime_source_refusal_taxonomy.py`
  - empty citations → `provider_empty_citations`.
  - outside citation → `provider_citation_outside_context`.
  - unsupported source report → `source_required_fact_unsupported`.
  - validity missing → `source_validity_metadata_missing`.

- `tests/production/test_clarification_gate.py`
  - v2 hidden metadata not exposed.
  - old pending fallback reads original message.
  - old pending without history returns `clarification_context_expired`.

### 5.2 Integration tests

Add:

- `tests/production/test_red_light_penalty_flow.py`

Cases:

1. New conversation:

```text
Vượt đèn đỏ bị phạt bao nhiêu tiền?
→ Xe máy
→ completed
→ citation non-empty
→ citation resolves
```

2. Direct:

```text
Xe máy vượt đèn đỏ phạt bao nhiêu?
→ completed without clarification if vehicle extracted
```

3. Car:

```text
Ô tô vượt đèn đỏ phạt bao nhiêu?
→ completed
```

4. Negative:

```text
Vượt xe nơi cấm vượt phạt bao nhiêu?
→ not routed to traffic_light_violation
```

5. Ambiguity/exception:

```text
Rẽ phải khi đèn đỏ có bị phạt không?
→ asks/handles exception context; does not blindly answer generic red-light penalty
```

6. No-diacritics:

```text
xe may vuot den do phat bao nhieu
→ completed with citation
```

7. Citation resolver:

```text
final citation id
→ /v1/citations/{id} returns official symbol, article path, verified effective date where available, and text containing traffic signal violation
```

### 5.3 Golden suite

Create:

- `tests/fixtures/common-traffic-questions.yaml`

Minimum 30 questions:

- red-light;
- helmet;
- speeding;
- alcohol;
- GPLX;
- registration;
- inspection;
- payment procedure;
- out-of-scope.

Each golden case must define:

- expected intent;
- expected required legal dimensions;
- expected citation/chunk/article IDs or acceptable citation set;
- expected refusal subclass if refusal is correct;
- whether clarification is expected.

Metrics:

- retrieval expected citation top-3 ≥ 90%;
- final completed rate for in-scope common questions ≥ 85%;
- over-refusal ≤ 10%;
- fabricated citation = 0;
- out-of-scope refusal correctness ≥ 95%.

## 6. Rollout plan

### Stage 0 — Local-only diagnostics

- No behavior change except taxonomy/metadata.
- Confirm DB records subclasses.

### Stage 1 — Retrieval v2 behind flag

Flag:

```text
TRAFFIC_RAG_RETRIEVAL_INTENT_HINTS_V2=true
```

Deploy to local production-like.

Checks:

- health ready;
- red-light smoke;
- common-traffic suite;
- request DB status.

Rollback immediately if:

- exact reported red-light flow still refuses;
- fabricated citation count > 0;
- in-scope completed rate decreases by more than 5 percentage points on golden suite;
- p95 latency increases by more than 30% without completed-rate gain;
- out-of-scope incorrect allow rate increases.

### Stage 2 — Evidence gate behind flag

Flag:

```text
TRAFFIC_RAG_EVIDENCE_GATE_ENABLED=true
```

Monitor:

- provider calls reduced for bad retrieval;
- `retrieval_no_relevant_evidence` not exploding;
- completed rate improves.

### Stage 3 — Deterministic grounded answer

Flag:

```text
TRAFFIC_RAG_DETERMINISTIC_PENALTIES_ENABLED=true
```

Start with:

- red-light;
- helmet.

### Stage 4 — User-facing copy

FE consumes `error.user_message`.

## 7. Hard “do not do”

- Do not disable source verifier.
- Do not allow legal answers with empty citations.
- Do not hide refusal by returning fake “try again” while status is failed.
- Do not hard-code answer in FE.
- Do not merge retrieval changes without negative tests.
- Do not deploy from dirty worktree.
- Do not treat “BE restarted” as sufficient proof; always inspect DB request status.
- Do not boost a fixed document ID without validating current effective source metadata.
- Do not count “citation non-empty” as success unless citation resolves and supports the claim.
- Do not let deterministic answer bypass verifier under an undefined “equivalent” check.

## 8. Acceptance criteria for the reported bug

The exact reported flow must pass:

```text
User: Vượt đèn đỏ bị phạt bao nhiêu tiền?
BE: Cần làm rõ loại phương tiện
User: Xe máy
BE: completed answer with citation
```

DB:

```text
request_status.status = completed
result_json.ok = true
result_json.citations.length > 0
result_json.source_verdict = passed
```

Runtime:

```text
retrieved_chunk_ids top-3 includes traffic-signal penalty chunk
provider_empty_citations = false
provider_citation_outside_context = false
```

Citation support:

```text
citation resolves through citation API
resolved text supports:
- hành vi không chấp hành hiệu lệnh đèn tín hiệu giao thông;
- đúng vehicle_type;
- đúng mức phạt tiền;
- đúng điểm GPLX / hình thức bổ sung nếu answer nêu;
- nguồn đang hiệu lực hoặc hiệu lực được nêu rõ.
```

FE:

```text
Không hiện “Lỗi có kiểm soát”.
Không hỏi nhầm tốc độ.
Không mất context khi user chọn option.
```

## 9. Implementation order

1. Create failing tests for reported flow and retrieval red-light top-k.
2. Add source failure taxonomy.
3. Add safe retrieval diagnostics to request status.
4. Implement clarification state v2 + old pending fallback.
5. Implement intent-aware retrieval v2 for traffic-signal.
6. Implement evidence gate.
7. Implement deterministic grounded answer for red-light.
8. Run targeted tests.
9. Run common-traffic golden suite.
10. Deploy local production-like.
11. Verify DB + FE manually.
12. Commit/push/deploy.

## 10. Review gate

Before implementation is accepted, answer these:

1. Which exact subclass did the old failing request produce?
2. Which retrieved chunk IDs are expected for red-light motorcycle/car?
3. Can “vượt xe” still retrieve overtaking chunks?
4. Does old pending clarification recover original message?
5. Does source verifier still reject empty citations?
6. Does FE receive a better user message?
7. Does local production-like DB show completed for the reported flow?

If any answer is missing, the fix is incomplete.

## 11. Phản biện nghiêm khắc đã tích hợp

Reviewer độc lập yêu cầu các điểm sau phải được coi là blocker, không phải nice-to-have:

- Không được giả định root cause duy nhất là retrieval. Phase 1 taxonomy phải xác định tầng fail thật trước khi đổi behavior.
- Deterministic grounded answer không được thành hard-code trá hình; mọi fact phải extract từ chunk/version/effective metadata.
- `traffic_light_violation` không chỉ có `vehicle_type`; cần xét signal type, exception context, consequence context, validity time.
- Query boost theo `ND-168-2024` phải dựa trên nguồn đang hiệu lực, không cố định doc ID một cách mù.
- Evidence gate không được chỉ dựa keyword; phải hỗ trợ canonical article/chunk/metadata.
- Taxonomy phải có priority khi nhiều lỗi cùng lúc.
- Rollout phải có rollback threshold định lượng.
- Citation non-empty chưa đủ; citation phải resolve được và support đúng claim chính.
- Golden suite aggregate không thay thế exact reported flow; reported flow là blocker riêng.
