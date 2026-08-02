# BE-19 — Policy, clarification, and source-verifier recovery plan

Date: 2026-07-04  
Status: plan / do not implement before review  
Scope: backend `/v1/ask`, clarification intake, conversation context handoff, retrieval/source verification diagnostics, controlled-refusal UX, production rollout

## 0. Why this plan exists

Production is currently too brittle for normal chat use. The visible symptom is:

- user asks an answerable legal question, for example “Vượt đèn đỏ bị phạt bao nhiêu tiền?”;
- backend asks a useful clarification, for example vehicle type;
- after the user answers “Xe máy”, the system may return a controlled refusal;
- older pending clarification state can also route the next turn into the wrong intent, such as asking speed-over-limit details for a red-light question.

This is not a frontend bug. The frontend is mostly rendering the backend contract. The root problem sits in backend orchestration: clarification state, resolved-query construction, retrieval evidence, and source-verifier failure handling are not observable or tolerant enough.

The goal is not to “turn off the police”. The goal is to make the police legible, calibrated, and recoverable:

- legal answers with money, points, license suspension, effective date, or legal basis still require citations;
- conversational/onboarding/clarification routes must not be forced through legal source verification;
- answerable legal questions must not fail just because the pipeline lost the original context or because one verifier sub-check is too coarse.

## 1. Product target

After BE-19, these flows must work in production:

1. “Xin chào” returns a short assistant greeting without RAG/source-verifier.
2. “Nộp phạt ở đâu?” returns safe procedure guidance or asks a bounded clarification without controlled refusal.
3. “Vượt đèn đỏ bị phạt bao nhiêu tiền?” asks only the missing material fact, normally vehicle type.
4. If user answers “Xe máy”, backend preserves the original red-light question and produces a legal-answer request that retrieves the relevant Decree 168 evidence.
5. If evidence is still insufficient, backend returns a helpful verified-limits response, not a generic “hệ thống từ chối”.
6. Old or corrupted pending clarification state is detected and safely reset instead of contaminating the next question.

## 2. Working diagnosis

### 2.1 Clarification can lose or dilute the original question

Current resolved query shape is close to:

```text
Original request: <maybe present>
User-provided facts: vehicle_type=motorcycle.
Question: Under currently effective Vietnamese traffic law, what penalty or legal consequence applies to this case?
```

If `Original request` is missing from persisted pending state, the final query becomes too generic. The retriever then has no strong lexical signal for “vượt đèn đỏ / đèn tín hiệu”, and source verification correctly refuses because the evidence is weak.

Required fix: original user message must be a first-class persisted field for clarification, not a private pseudo-slot that can disappear during repository serialization, expiry, or deploy migration.

### 2.2 Pending clarification state can over-own the next turn

When a pending clarification exists, the backend may interpret the next user message as a slot answer even if it is actually a new question. The current `_looks_like_new_question` heuristic is too thin and intent comparison can be ambiguous.

Required fix: every pending clarification follow-up must pass a “reply vs new question” classifier/rule gate before slot parsing. New legal-question signals must cancel or supersede stale pending state.

### 2.3 Intent routing still depends on fragile lexical matches

The red-light incident showed that `traffic_light_violation` and `speeding_penalty` can collide when Vietnamese text, aliases, or previous pending state are involved. Some repo files also appear mojibake-rendered, which makes review harder and increases alias risk.

Required fix: build a small deterministic intent regression suite from real production phrases and browser choices. Do not rely only on one happy-path test.

### 2.4 Source verifier returns one coarse failure to the product layer

Runtime commonly collapses several distinct cases into `source_verification_failed`:

- generated answer has no citations;
- citation IDs are outside retrieved context;
- effective-date metadata is missing for temporal answer;
- required support was not retrieved;
- required support was retrieved but model cited the wrong chunk;
- verifier token-recall or forbidden-claim matching rejected a reasonable answer;
- model refused even though retrieved evidence was enough.

The UI and production logs then cannot tell whether the policy is too strict, retrieval failed, or context was lost upstream.

Required fix: add typed refusal subreason and safe trace payloads. A refusal without reason taxonomy is operationally blind.

### 2.5 “Controlled refusal” is too user-hostile

The current generic message is useful for safety but terrible for recovery. For an in-scope legal question, the assistant should say what is missing:

- “Mình chưa đủ căn cứ vì chưa xác định loại phương tiện.”
- “Mình chưa tìm thấy điều khoản phù hợp trong nguồn đã xác minh.”
- “Mình tìm được căn cứ về ô tô nhưng bạn hỏi xe máy, nên cần hỏi lại.”

Required fix: map backend refusal subreasons to a narrow set of user-facing recovery messages.

## 3. Architecture decision

Keep three separate layers. Do not merge them into one “policy agent”.

```text
/v1/ask
  -> auth/session/history
  -> intake route and pending clarification gate
  -> direct safe response OR clarification OR legal RAG
  -> retrieval
  -> answer generation
  -> source verification
  -> response/error UX mapping
```

Layer ownership:

| Layer | Owns | Must not own |
|---|---|---|
| Intake / clarification | intent, required user facts, old-pending detection, resolved query | legal penalties, citations, final legal conclusions |
| Legal RAG runtime | retrieval, answer generation, citations, source verification | chat smalltalk, stale pending clarification repair |
| UX mapping | clear user-facing message, retry/new-question guidance | legal fact validation |

## 4. Implementation slices

### BE-19A — Observability first

Add typed, low-cardinality diagnostics before changing thresholds.

Backend result/refusal taxonomy:

- `intake_pending_stale`
- `intake_original_missing`
- `intake_new_question_superseded_pending`
- `retrieval_no_candidate`
- `retrieval_expected_topic_missing`
- `generation_no_citation`
- `generation_citation_outside_context`
- `verification_missing_validity`
- `verification_required_support_missing`
- `verification_required_citation_missing`
- `verification_required_fact_unverified`
- `verification_forbidden_claim`
- `runtime_safety_failed`
- `provider_error`

Artifacts:

- add safe `meta.refusal_code` and `meta.refusal_stage`;
- include retrieved chunk IDs already allowed by existing safe trace policy;
- log query hash, intent, slot-state hash, route, refusal code, retriever variant, verifier version;
- never log raw JWT, raw service keys, or full private conversation history.

Exit gate:

- for the red-light motorcycle failure, logs must show the exact stage and subreason without reading raw secrets.

### BE-19B — Clarification state hardening

Make original context durable and auditable.

Changes:

- add explicit `original_message_text_ciphertext` or equivalent encrypted field for pending clarification;
- preserve `original_message_id`, `original_message_hash`, and `original_message_preview_safe` if preview is permitted;
- stop relying on `__original_message` pseudo-slot as the only source of truth;
- when old pending state lacks original message, mark `intake_original_missing` and ask the user to resend or start a new question instead of sending a generic legal query to RAG;
- add stale-pending supersession: if a user message looks like a new legal question, cancel/supersede pending and evaluate it as a fresh question.

Exit gate:

- old pending clarification rows from before the migration cannot produce generic resolved queries;
- follow-up “Xe máy” after red-light question resolves to a query containing both `vượt đèn đỏ` and `vehicle_type=motorcycle`.

### BE-19C — Intent and slot regression suite

Create a production-phrase test pack, not just unit tests.

Minimum cases:

- `Vượt đèn đỏ bị phạt bao nhiêu tiền?` -> `traffic_light_violation`, missing `vehicle_type`;
- follow-up `Xe máy` -> ready, no speed slot;
- follow-up `Ô tô` -> ready, no speed slot;
- `Chạy quá tốc độ bị phạt bao nhiêu?` -> `speeding_penalty`, asks vehicle then speed range;
- `Xe máy vượt quá tốc độ 15 km/h` -> asks/uses only missing vehicle or speed facts correctly;
- `Không đội mũ bảo hiểm bị phạt bao nhiêu?` -> must not route to speeding;
- a pending speeding clarification followed by a red-light question must supersede pending;
- a pending red-light clarification followed by “Tôi không biết” must handle unknown according to slot policy, not loop.

Exit gate:

- deterministic tests pass for direct intake and HTTP `/v1/ask`;
- clarification max-round fallback never fabricates a legal answer.

### BE-19D — Retrieval support for resolved clarification queries

For legal RAG queries produced from clarification, enrich query with controlled canonical phrases.

Example for red-light:

```text
Original request: Vượt đèn đỏ bị phạt bao nhiêu tiền?
Intent: traffic_light_violation / không chấp hành hiệu lệnh của đèn tín hiệu giao thông
Vehicle: xe mô tô, xe gắn máy
Need: mức phạt tiền, điểm GPLX nếu có, căn cứ Nghị định 168/2024/NĐ-CP
```

Rules:

- canonical phrases are server-owned, reviewed, and intent-specific;
- they are retrieval hints, not final answer claims;
- cache key must include resolved query and intent version;
- citation verifier still validates final answer.

Exit gate:

- top-10 retrieved chunks for red-light motorcycle include the relevant Decree 168 motorcycle traffic-light provision;
- same for car traffic-light provision;
- no regression on speeding/alcohol/license intent packs.

### BE-19E — Calibrated source-verifier recovery

Do not lower all verifier thresholds globally. Add recovery paths only when evidence is present.

Recovery policy:

1. If no retrieved candidates match intent/topic, refuse with helpful evidence-gap message.
2. If candidate evidence is present but generator produced no citations, retry generation once with stricter citation instruction and same context.
3. If citation outside context, retry once with allowed IDs only.
4. If validity metadata missing only for non-temporal query, do not block solely on temporal validity.
5. If required fact support is missing, refuse with precise missing-support reason.
6. If verifier fails because token recall is brittle, emit a review artifact; do not auto-pass until the evaluator is fixed.

Exit gate:

- answerable red-light motorcycle/car cases complete with citations;
- truly unsupported questions still refuse;
- refusal rate decreases because answerable cases recover, not because verifier is disabled.

### BE-19F — UX contract for recoverable refusal

Update API/FE contract so users see actionable states.

Backend may return:

```json
{
  "status": "controlled_refusal",
  "reason_code": "retrieval_expected_topic_missing",
  "message": "Mình chưa tìm được căn cứ đã xác minh phù hợp với câu hỏi này. Bạn có thể hỏi lại kèm loại phương tiện hoặc hành vi cụ thể hơn.",
  "can_retry": true,
  "suggested_actions": ["ask_new", "add_details"]
}
```

Frontend should:

- stop showing only a generic red/error state for in-scope recoverable refusals;
- show “Hỏi câu mới” and “Bổ sung thông tin” actions;
- not ask the same clarification repeatedly after cancellation or supersession.

Exit gate:

- controlled refusal feels like a useful assistant boundary, not a crash.

## 5. Test plan

### Unit tests

- `traffic_rag/intake/clarification.py`
  - original-message persistence;
  - stale pending supersession;
  - intent collision cases;
  - unknown slot policy.

- `traffic_rag/intake/resolved_query.py`
  - canonical phrase enrichment;
  - no legal conclusion injection;
  - cache identity changes when intent catalog version changes.

- `traffic_rag/runtime/source_verification.py`
  - each verifier issue maps to a stable refusal subreason;
  - no broad global threshold reduction.

### API tests

- `/v1/ask` clarification branch;
- `/v1/ask` follow-up branch;
- old pending row lacking original context;
- direct smalltalk/onboarding route;
- recoverable refusal payload contract.

### Retrieval smoke tests

Create a small smoke fixture for high-frequency user questions:

- red light, motorcycle;
- red light, car;
- helmet, motorcycle;
- speeding, motorcycle 5–10;
- speeding, car 10–20;
- alcohol, motorcycle unknown level;
- no license / forgot license;
- paying fines;
- driver points;
- registration/inspection.

Each fixture records:

- expected intent;
- required slots;
- expected topic tokens;
- expected document family;
- expected top-10 chunk category or exact chunk if stable.

### Production smoke

After deploy, run authenticated browser/API smoke:

1. new conversation;
2. ask red-light question;
3. choose motorcycle;
4. verify final response or actionable refusal;
5. ask unrelated new question while pending exists;
6. verify no cross-intent contamination.

## 6. Metrics and dashboards

Add daily/rolling metrics:

- clarification rate by intent;
- clarification completion rate;
- stale pending supersession count;
- controlled refusal rate by stage/code;
- answerable-recovery retry count;
- retrieval top-10 topic-hit rate for curated smoke pack;
- generation retry success rate;
- source-verifier pass rate;
- user retry-after-refusal rate.

Target for initial rollout:

- reduce generic controlled refusal on curated in-scope smoke pack to 0;
- keep unsupported/out-of-scope refusal intact;
- no increase in citation-outside-context accepted answers;
- p95 latency increase under an agreed bound for retry paths.

## 7. Rollout and rollback

Feature flags:

- `TRAFFIC_RAG_REFUSAL_TAXONOMY_ENABLED`
- `TRAFFIC_RAG_CLARIFICATION_ORIGINAL_REQUIRED`
- `TRAFFIC_RAG_CLARIFICATION_SUPERSEDE_PENDING_ENABLED`
- `TRAFFIC_RAG_RESOLVED_QUERY_ENRICHMENT_ENABLED`
- `TRAFFIC_RAG_GENERATION_CITATION_RETRY_ENABLED`
- `TRAFFIC_RAG_RECOVERABLE_REFUSAL_UX_ENABLED`

Rollout:

1. deploy BE-19A observability only;
2. collect current refusal distribution;
3. enable clarification original-required and stale-pending supersession;
4. enable resolved-query enrichment for `traffic_light_violation` only;
5. run smoke pack;
6. expand to speeding/alcohol/license;
7. enable generation citation retry.

Rollback:

- each flag can be disabled independently;
- never roll back by deleting pending clarification data;
- old pending rows remain readable but may be marked “needs_restart” if required original context is missing.

## 8. Risks

- Over-enrichment can bias retrieval toward the wrong article. Mitigation: intent-specific canonical phrases must be reviewed and tested.
- Generation retry can increase latency and quota. Mitigation: one retry only, only when retrieved evidence exists.
- Softer refusal UX can look like legal advice without citation. Mitigation: recoverable refusal must not contain legal penalties or conclusions.
- Dirty worktree/deploy risk is high in the current repo. Mitigation: implementation commits should be staged from clean blobs or isolated worktrees, and deployment must use a clean commit SHA.

## 9. Definition of done

BE-19 is complete only when:

- red-light clarification works for motorcycle and car from a fresh conversation;
- old/corrupt pending clarification state no longer causes generic RAG queries;
- source-verifier failures are categorized in logs and response metadata;
- FE displays actionable recoverable refusal messages;
- curated smoke pack passes locally and against production-like BE;
- rollback flags are documented and tested;
- deployment evidence records commit SHA, app release path, corpus release, health, and smoke outputs.

## 10. Immediate next implementation order

1. Implement BE-19A refusal taxonomy and safe trace.
2. Implement BE-19B original-message persistence guard and stale-pending supersession.
3. Add BE-19C regression tests for the exact production phrases.
4. Add BE-19D query enrichment for `traffic_light_violation`.
5. Deploy behind flags and run the red-light production smoke before touching broader verifier calibration.

