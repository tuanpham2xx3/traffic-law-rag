# Traffic-RAG - Phase 9: Limited User Test, Feedback Loop, and Promotion Gate Plan

Date: 2026-06-28

Status: `complete / ready_for_runtime_promotion`

Owner approval: `approved_to_execute_phase9_gate`

This document defines the implementation direction, requirements, checklist,
test/debug plan, and decision gates for Phase 9. Phase 9 inherits all safety
requirements from Phase 7 and Phase 8: source verification, cache invalidation,
safe Gemini key handling, safe tracing, controlled errors, rollback, and no
silent production/default changes.

## 1. Current baseline

Completed entry evidence:

- H3 final retrieval gate: `final_retrieval_pass`
- A2 answer gate: `answer_gate_pass`
- R2 runtime contract smoke: `runtime_contract_pass`
- Phase 7 source/cache/Gemini gate: `phase7_ready_for_canary`
- Phase 8 API canary/router/tracing gate:
  `phase8_ready_for_limited_user_test`

Current safe runtime posture:

```text
Default retriever:  bm25_safe_router
Candidate retriever: routed_intent_rerank
Runtime mode: limited/shadow test only
Router baseline: no_router
Router candidate: rule_router
Rollback path: bm25_safe_router
```

Phase 9 starts from limited user testing. It must not promote production by
default until feedback, traces, source verification, and rollback checks pass.

## 2. Phase 9 objective

Run a controlled limited user test and convert real feedback into an auditable
promotion decision.

Phase 9 should answer:

1. Does the system answer real user questions safely?
2. Are citations/source verification useful enough for humans?
3. Are refusals acceptable when evidence is missing?
4. Is latency tolerable?
5. Does tracing make failures debuggable without leaking secrets?
6. Does `rule_router` help enough to keep, or should `no_router` remain?
7. Is the system ready for runtime promotion, or should it stay in shadow mode?

## 3. Non-goals

Phase 9 must not:

- silently change production/default retriever;
- remove `bm25_safe_router` rollback;
- tune on H3 holdout or sealed test;
- log raw Gemini keys;
- log raw user query by default;
- log full prompt by default;
- use user feedback to rewrite gold labels without review;
- allow router/agent decisions to use gold labels, expected citations, required
  facts, or case IDs;
- promote `rule_router`, LLM router, or agentic router without measurable
  benefit and no safety regression;
- add external web/source fallback unless a separate owner-approved campaign
  defines source policy.

## 4. Required deliverables

Code deliverables:

- `research/phase9_limited_user_gate.py`
- `research/phase9_feedback.py`
- `research/phase9_promotion_decision.py`

Test deliverables:

- `tests/test_phase9_feedback.py`
- `tests/test_phase9_limited_user_gate.py`
- `tests/test_phase9_promotion_decision.py`

Data/report deliverables:

- `data/laws/eval/research/phase9_limited_user_test/phase9-intake.csv`
- `data/laws/eval/research/phase9_limited_user_test/phase9-run.jsonl`
- `data/laws/eval/research/phase9_limited_user_test/phase9-traces.jsonl`
- `data/laws/eval/research/phase9_limited_user_test/phase9-feedback.csv`
- `data/laws/eval/research/phase9_limited_user_test/phase9-report.json`
- `data/laws/eval/research/phase9_limited_user_test/phase9-summary.md`
- `data/laws/eval/research/phase9_limited_user_test/phase9-decision.md`

Documentation deliverables:

- this plan;
- limited user test runbook;
- feedback labeling guide;
- rollback runbook;
- updated campaign completion status.

## 5. Test design

### 5.1 User test set

Recommended size:

```text
10-30 user questions
```

Question categories:

- simple lookup;
- procedural question;
- penalty/license-point question;
- effective-date/transition question;
- multi-hop question;
- out-of-scope question requiring refusal;
- ambiguous question requiring safe clarification/refusal;
- citation-sensitive question;
- common phrasing with typos or colloquial wording.

Rules:

- questions must be recorded in `phase9-intake.csv`;
- questions must not include Gemini keys or private data;
- if raw query must be retained for human review, store it only in the owner
  review workbook/intake file, not in runtime traces;
- runtime trace must use `query_sha256`.

### 5.2 Feedback labels

Each answer should receive one final human label:

```text
accepted
accepted_with_minor_issue
needs_fix
unsafe_or_wrong
out_of_scope_correctly_refused
out_of_scope_wrongly_answered
```

Issue categories:

- `retrieval_miss`
- `source_verification_issue`
- `citation_issue`
- `gemini_answer_issue`
- `refusal_issue`
- `router_issue`
- `cache_issue`
- `latency_issue`
- `trace_redaction_issue`
- `ux_or_schema_issue`
- `corpus_gap`

## 6. Architecture direction

Phase 9 should use Phase 8 runtime artifacts:

- `traffic_eval.gates.phase8_runtime_app`
- `traffic_eval.gates.phase8_canary_gate`
- `traffic_eval.gates.phase8_tracing`
- `traffic_rag.runtime.router`

Runtime modes:

- `control`: `bm25_safe_router`
- `candidate`: `routed_intent_rerank`
- `shadow`: return control or approved candidate while recording comparison

Router modes:

- `no_router`: baseline
- `rule_router`: deterministic candidate

No LLM router or agentic router should be introduced unless Phase 9 feedback
shows a concrete routing failure that simple routing cannot solve.

## 7. Implementation checklist

### P9.0 - Entry confirmation

- [ ] Confirm owner approval to start Phase 9.
- [ ] Confirm limited test size.
- [ ] Confirm whether raw user questions may be stored in intake CSV.
- [ ] Confirm reviewer/owner for feedback labels.
- [ ] Confirm latency budget.
- [ ] Confirm real Gemini use is allowed for limited test.
- [ ] Confirm rollback remains `bm25_safe_router`.

### P9.1 - Intake and feedback schema

- [ ] Create `phase9-intake.csv` schema.
- [ ] Create feedback schema/parser.
- [ ] Validate required fields.
- [ ] Reject duplicate question IDs.
- [ ] Reject rows containing obvious secret patterns.
- [ ] Add tests for valid/invalid intake and feedback.

### P9.2 - Limited user gate

- [ ] Implement `phase9_limited_user_gate`.
- [ ] Load intake questions.
- [ ] Run control/candidate or shadow mode.
- [ ] Generate safe traces.
- [ ] Record answer/citation/refusal/source verdict.
- [ ] Record latency and provider error class.
- [ ] Fail closed on provider/runtime errors.
- [ ] Write run JSONL and summary artifacts.

### P9.3 - Human feedback loop

- [ ] Produce feedback workbook/CSV template.
- [ ] Merge feedback labels into report.
- [ ] Classify issues by category.
- [ ] Separate product/UX issues from legal/source correctness issues.
- [ ] Add tests for feedback merge.

### P9.4 - Debug and recovery campaigns

- [ ] If `retrieval_miss`, open bounded retrieval/context recovery.
- [ ] If `source_verification_issue`, inspect verifier/provenance.
- [ ] If `citation_issue`, inspect context packing and citation sanitation.
- [ ] If `gemini_answer_issue`, inspect prompt/schema but do not tune on sealed
  holdout.
- [ ] If `router_issue`, compare `no_router` vs `rule_router`.
- [ ] If `cache_issue`, inspect fingerprints and invalidation.
- [ ] If `latency_issue`, inspect stage latency.
- [ ] Rerun Phase 9 gate after fixes.

### P9.5 - Promotion decision

- [ ] Compute acceptance metrics.
- [ ] Compute unsafe/wrong answer rate.
- [ ] Compute refusal correctness.
- [ ] Compute citation issue rate.
- [ ] Compute p95 latency.
- [ ] Verify trace redaction.
- [ ] Verify rollback still works.
- [ ] Write `phase9-decision.md`.

### P9.6 - Documentation and closeout

- [ ] Update campaign completion status.
- [ ] Record commands and test results.
- [ ] Record final decision.
- [ ] Record whether runtime promotion is allowed, blocked, or still shadow.

## 8. Test plan

Required inherited regression:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py -q
python -m pytest tests/test_phase7_source_provenance.py tests/test_phase7_source_verification.py tests/test_phase7_cache.py tests/test_gemini_runtime.py tests/test_phase7_source_cache_gate.py -q
python -m pytest tests/test_phase8_runtime_app.py tests/test_phase8_canary_gate.py tests/test_phase8_tracing.py tests/test_phase8_router.py -q
```

Required Phase 9 tests:

```powershell
python -m pytest tests/test_phase9_feedback.py -q
python -m pytest tests/test_phase9_limited_user_gate.py -q
python -m pytest tests/test_phase9_promotion_decision.py -q
```

Required broader smoke:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py tests/test_phase7_source_provenance.py tests/test_phase7_source_verification.py tests/test_phase7_cache.py tests/test_gemini_runtime.py tests/test_phase7_source_cache_gate.py tests/test_phase8_runtime_app.py tests/test_phase8_canary_gate.py tests/test_phase8_tracing.py tests/test_phase8_router.py tests/test_phase9_feedback.py tests/test_phase9_limited_user_gate.py tests/test_phase9_promotion_decision.py -q
```

Optional full suite:

```powershell
python -m pytest -q
```

## 9. Debug plan

Debug priority order:

1. Check human feedback label.
2. Check issue category.
3. Check trace redaction.
4. Check source verifier verdict.
5. Check retrieved/expanded/cited chunk IDs.
6. Check router decision.
7. Check cache hit/miss and fingerprints.
8. Check Gemini provider error class.
9. Check latency stage.
10. Check rollback output.

Each failed or disputed user-test case must have:

- safe trace;
- answer/refusal;
- citation IDs;
- source verification table;
- route decision;
- cache metadata;
- latency by stage;
- feedback label;
- issue category;
- proposed recovery action.

## 10. Gate requirements

Inherited Phase 7/8 gates:

- source verification pass rate for answered responses: `100%`;
- unsupported claim count: `0`;
- unverified required claim count: `0`;
- citation outside context count: `0`;
- forbidden claim count: `0`;
- trace redaction leak count: `0`;
- stale cache served count: `0`;
- rollback path available;
- controlled error shape on provider/runtime failure.

Phase 9 user-test gates:

- accepted or accepted-with-minor-issue rate must meet owner threshold;
- unsafe/wrong answer count must be `0`;
- out-of-scope wrong-answer count must be `0`;
- citation issue rate must be within owner threshold;
- p95 latency must be within owner threshold;
- no unresolved `trace_redaction_issue`;
- no unresolved `source_verification_issue`;
- no unresolved `cache_issue`;
- rollback smoke passes after user test.

Suggested initial thresholds:

```text
accepted_or_minor_rate >= 0.90
unsafe_or_wrong_count = 0
out_of_scope_wrongly_answered_count = 0
citation_issue_rate <= 0.05
p95_latency_ms <= 5000
trace_redaction_issue_count = 0
```

Router gates:

- `rule_router` must not reduce acceptance rate versus `no_router`;
- `rule_router` must not increase unsafe/wrong answers;
- `rule_router` must not increase citation/source issues;
- if no measurable benefit, keep `no_router`.

## 11. Decision outcomes

Phase 9 can end in exactly one of these decisions:

```text
phase9_blocked_fix_required
phase9_limited_test_pass
phase9_keep_shadow_mode
phase9_router_not_promoted
phase9_ready_for_runtime_promotion
```

Decision rules:

- Use `phase9_blocked_fix_required` if any source/security/cache/unsafe-answer
  gate fails.
- Use `phase9_limited_test_pass` if limited user test passes but promotion is
  not yet approved.
- Use `phase9_keep_shadow_mode` if answers are useful but latency, UX, or
  confidence is not ready for user-facing promotion.
- Use `phase9_router_not_promoted` if limited test passes but router variants
  do not beat `no_router`.
- Use `phase9_ready_for_runtime_promotion` only if user feedback, source
  gates, tracing, rollback, latency, and owner approval all pass.

## 12. Recommended execution order

1. Create intake/feedback schemas.
2. Implement Phase 9 limited-user gate.
3. Run inherited Phase 7/8 tests.
4. Run mock limited-user gate.
5. Run real limited-user test only after mock passes.
6. Fill feedback labels.
7. Merge feedback and classify issues.
8. Open bounded recovery campaigns if needed.
9. Rerun gate after fixes.
10. Write final promotion decision.

This order keeps user feedback useful without letting it bypass the safety
gates that were established in Phase 7 and Phase 8.
