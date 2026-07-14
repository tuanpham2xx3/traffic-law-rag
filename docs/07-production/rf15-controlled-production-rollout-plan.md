# RF15 controlled production rollout plan

## 1. Quyết định triển khai

RF15 đủ điều kiện cho **controlled canary**, không đủ bằng chứng để mở toàn bộ
traffic-law production. Phạm vi phục vụ chỉ là các legal branch đã có reviewed
evidence profile và policy contract. Mọi nhánh không đủ slot, không có validity
metadata, không thuộc profile, hoặc không xác minh được evidence phải giữ nguyên
hành vi `clarify`, `refuse`, hoặc `unsupported_scope`.

Không thay đổi nguyên tắc production: LLM chỉ sinh câu trả lời khi RF15 đã chọn
route và evidence đủ điều kiện. Policy terminal không được ép LLM trả lời luật.

## 2. Baseline đã chốt

- Fixture/contract đã approved: 300 case.
- Full live Gemini benchmark hậu sửa: 300/300 pass; 0 provider/rate-limit error;
  p50 938 ms, p95 1,219 ms; 0 citation-profile mismatch.
- 99 case gọi Gemini thật. Các case còn lại là deterministic policy terminal,
  deterministic evidence answer, hoặc không cần provider.
- Artifact baseline: `GP-rag-lab/artifacts/rf15-live/rf15-v2-contract-full-300-postfix-20260714/`.

Baseline là regression gate, không phải bằng chứng đủ để mở scope pháp luật mới.

## 3. Scope canary và feature flags

### In scope

1. RF15 legal branch có `evidence_profile_id` reviewed.
2. Exact citation và validity route đã nằm trong RF13-approved scope.
3. Clarification, validity refusal, not-applicable và unsupported scope theo
   contract hiện hành.

### Out of scope

- Profile mới chưa legal review.
- Legal subtype/chủ thể/phương tiện chưa có policy row.
- Promotion RF11 sang all traffic hoặc global legal branch.
- Thay đổi corpus, model, prompt, profile registry trong khi canary đang chạy.

### Config bắt buộc

- RF15 bật riêng cho candidate cohort; control giữ rollback safe router.
- RF13 vẫn chỉ phục vụ legal-location scope đã duyệt.
- Canary assignment dùng deterministic bucket theo conversation/request identity.
- `kill_switch` phục vụ rollback tức thì về `bm25_safe_router`.
- Release ID, corpus fingerprint, fixture/contract hash và profile-registry version
  phải được ghi vào safe telemetry cho mọi canary request.

## 4. Gates trước khi nhận traffic thật

Tất cả phải pass trên cùng commit và corpus fingerprint:

1. Unit/regression RF15, RF15-MI, scope policy, leaf verifier và execution contract.
2. `rf15_execution_contract_gate` với candidate fixture và approved contract: 0 failure.
3. Lab dry-run contract: 300/300.
4. Live Gemini regression:
   - chạy lại toàn bộ 300 case, 3 shard × 100, ba key pool độc lập;
   - 0 citation-profile mismatch;
   - 0 unexpected `source_verification_failed` cho expected answer;
   - không stopped early; provider error rate <= 1%.
5. Holdout độc lập:
   - tối thiểu 100 query mới, không chia random theo paraphrase;
   - split theo `template_family`/`split_group`;
   - legal reviewer duyệt oracle của các case answer;
   - không dùng holdout để sửa prompt/profile trước lần đánh giá đầu tiên.
6. Security/operations: preproduction gates, secret scan, safe trace redaction,
   dashboard và alert transport pass.

Failure ở bất kỳ gate nào: không promotion; sửa và chạy lại failure-first trước,
sau đó mới full regression.

## 5. Các pha rollout

| Pha | Traffic RF15 | Thời lượng tối thiểu | Điều kiện vào | Điều kiện qua pha |
|---|---:|---:|---|---|
| Shadow | 0% served | 24 giờ | Preflight pass | Có telemetry đủ, không lỗi schema/PII |
| Canary-1 | 1% eligible | 24 giờ, >=100 eligible | Shadow sạch | Không critical alert, rollback rate <=1% |
| Canary-2 | 5% eligible | 48 giờ, >=500 eligible | Canary-1 pass | Citation mismatch =0, unexpected verifier failure <=0.5% |
| Limited | 10% eligible | 7 ngày, >=2,000 eligible | Holdout pass + Canary-2 pass | SLO đạt toàn window, legal audit mẫu pass |
| Review | giữ 10% | 7 ngày | Limited pass | Quyết định mở rộng scope/traffic phải có owner approval |

Không tự động vượt 10%. Full rollout là một quyết định release riêng, sau một
holdout mới và review pháp lý/operations.

## 6. SLO, dashboard và alert

Theo dõi theo `release_id`, corpus fingerprint, RF15 route, profile ID và model
ID; không lưu raw query, prompt, answer hoặc API key.

### SLO canary

- Citation-profile mismatch: **0**.
- Failed leaf borrowing citation: **0**.
- Unexpected source-verification failure trên expected-answer route: <=0.5%.
- Provider/rate-limit error: <=1.0%.
- Clarify/refuse/unsupported ratio: không lệch quá 20% tương đối so với approved
  baseline theo từng category, trừ khi có release note giải thích.
- p95 end-to-end: <=5 giây; p99 <=10 giây.
- Trace-less legal request: 0.

### Critical alert và rollback ngay

1. Citation profile mismatch hoặc cross-branch citation leakage >0.
2. `source_verification_failed` unexpected >2% trong 15 phút.
3. Provider/rate-limit >5% trong 15 phút.
4. P95 >10 giây trong 15 phút khi có ít nhất 50 request.
5. Corpus fingerprint/release mismatch, trace redaction failure, hoặc kill-switch
   test thất bại.

## 7. Rollback runbook

1. Bật kill switch, route toàn bộ traffic về `bm25_safe_router`.
2. Freeze profile/prompt/model/corpus deployment; ghi release ID và thời điểm.
3. Export safe aggregate: route, profile, verdict, provider error class,
   corpus/release fingerprint, safe trace ID.
4. Không replay raw user data. Tái hiện bằng approved fixture hoặc sanitized
   synthetic case.
5. Mở incident, bổ sung regression case, legal review nếu evidence/profile liên quan.
6. Canary chỉ được bật lại từ 1% sau khi preflight và failure-first pass.

## 8. Ownership và evidence cần lưu

| Hạng mục | Owner | Bằng chứng |
|---|---|---|
| Profile/citation applicability | Legal reviewer | review ref, profile registry version |
| RF15 runtime và rollback | Engineering | commit, test report, contract hash |
| Gemini key pools/rate limits | Platform | sanitized provider metrics |
| Canary decision | Release owner | phase decision record, dashboard snapshot |
| Incident/rollback | On-call + legal owner | safe incident report, new regression ID |

## 9. Definition of done cho limited production

1. Tất cả preflight gate pass.
2. Holdout độc lập pass theo oracle đã review.
3. Canary-1, Canary-2 và Limited đạt SLO trong toàn observation window.
4. Ít nhất một kill-switch drill chứng minh rollback hoạt động.
5. Dashboard/alerts có owner trực và không ghi dữ liệu nhạy cảm.
6. Release owner và legal owner ký quyết định bằng evidence artifact cụ thể.

Nếu thiếu một mục, trạng thái là `canary_only`, không phải production fully open.
