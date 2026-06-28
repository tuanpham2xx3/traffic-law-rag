# Traffic-RAG - Phase 8: API Canary, Router/Agent, and Tracing Plan

Date: 2026-06-28

Status: `planned`

Owner approval: `approved_to_plan`

This document defines the implementation direction, requirements, checklist,
test/debug plan, and decision gates for Phase 8. Phase 8 inherits all safety
requirements from Phase 7: source verification, cache invalidation, Gemini key
safety, safe logging, rollback, and no silent production/default changes.

## 1. Current baseline

Completed entry evidence:

- H3 final retrieval gate: `final_retrieval_pass`
- A2 answer gate: `answer_gate_pass`
- R2 runtime contract smoke: `runtime_contract_pass`
- Phase 7 source/cache/Gemini gate: `phase7_ready_for_canary`
- Real Gemini key pool: available locally in `config/gemini.keys.env`

Current safe runtime posture:

```text
Default retriever:  bm25_safe_router
Candidate retriever: routed_intent_rerank
Answer generator: deterministic_context_expanded_v1
Source verifier: phase7-source-verifier-v1
Gemini runtime: phase7-gemini-runtime-v1
Rollback path: bm25_safe_router
```

Phase 8 must start from shadow/canary behavior. Production default must remain
unchanged until Phase 8 gates pass and owner explicitly approves promotion.

## 2. Phase 8 objective

Build and evaluate a runtime-facing layer for:

1. local/API answer service;
2. canary execution;
3. request tracing;
4. route decision logging;
5. optional router/agent experiments;
6. rollback and fail-closed behavior;
7. final canary/promotion decision.

The core question is:

> Does adding an API runtime, tracing, and optional router/agent behavior improve
> reliability or operability without reducing answer/source quality, increasing
> secret/log risk, or exceeding latency/cost limits?

## 3. Non-goals

Phase 8 must not:

- change production/default retriever silently;
- remove `bm25_safe_router` rollback;
- tune prompts, routing, or agent behavior against H3 holdout;
- expose raw Gemini keys;
- log raw query by default;
- log full prompt by default;
- send sealed/gold labels to runtime decisions;
- allow route decisions to use expected citations, required facts, or case IDs;
- promote an agent/router only because it is more complex;
- allow web search or external source fallback unless a separate owner-approved
  campaign defines its source policy.

## 4. Required deliverables

Code deliverables:

- `research/phase8_runtime_app.py`
- `research/phase8_canary_gate.py`
- `research/phase8_tracing.py`
- `research/phase8_router.py`

Optional code deliverables if API scope is approved:

- `app/` or `runtime/` package for a FastAPI service;
- `scripts/run_phase8_canary.ps1` or Python CLI helper.

Test deliverables:

- `tests/test_phase8_runtime_app.py`
- `tests/test_phase8_canary_gate.py`
- `tests/test_phase8_tracing.py`
- `tests/test_phase8_router.py`

Data/report deliverables:

- `data/laws/eval/research/phase8_canary/phase8-summary.md`
- `data/laws/eval/research/phase8_canary/phase8-report.json`
- `data/laws/eval/research/phase8_canary/phase8-cases.csv`
- `data/laws/eval/research/phase8_canary/phase8-traces.jsonl`
- `data/laws/eval/research/phase8_canary/phase8-decision.md`

Documentation deliverables:

- this plan;
- updated campaign completion status after Phase 8 decision;
- canary runbook;
- rollback runbook.

## 5. Architecture direction

### 5.1 Runtime API/service

Minimum local API surface:

```text
GET  /health
POST /answer
POST /debug/replay   disabled by default
```

`/answer` input:

- `query`
- optional `request_id`
- optional `retriever_variant`
- optional `mode`: `control | candidate | shadow`

`/answer` output:

- `request_id`
- `answer`
- `citations`
- `refused`
- `source_verdict`
- `retriever_variant`
- `model_id`
- `cache_hit_by_layer`
- `latency_ms_by_stage`
- `safe_trace_id`
- `error`

The API must use existing Phase 7 components:

- `traffic_rag.runtime.retriever`
- `traffic_eval.answer.generation`
- `traffic_corpus.provenance`
- `traffic_rag.runtime.source_verification`
- `traffic_rag.runtime.cache`
- `traffic_rag.runtime.gemini`

### 5.2 Canary modes

Supported modes:

- `control`: use `bm25_safe_router`.
- `candidate`: use `routed_intent_rerank`.
- `shadow`: run control and candidate, return control by default, record
  candidate comparison.

Canary must support:

- dry-run/mock Gemini;
- real Gemini smoke;
- small owner-approved manual query set;
- approved H3/A2 non-tuning regression set;
- fail-closed error behavior.

### 5.3 Router/agent candidates

Phase 8 should test router/agent only as bounded candidates:

- `no_router`: direct candidate pipeline.
- `rule_router`: deterministic routing by query/domain hints.
- `llm_router`: Gemini classifier only if mock and real smoke gates pass.
- `agentic_router`: multi-step agent only if rule/LLM router shows clear need.

Router/agent output may include:

- selected retriever variant;
- selected context budget;
- selected refusal path;
- route confidence;
- route rationale code.

Router/agent output must not include:

- gold labels;
- expected citations;
- required facts;
- raw prompt;
- raw Gemini key;
- unapproved external source content.

### 5.4 Tracing

Every request must produce a replay-safe trace.

Required trace fields:

- `trace_id`
- `request_id`
- `query_sha256`
- `mode`
- `retriever_variant`
- `router_variant`
- `route_decision`
- `model_id`
- `config_version`
- `source_fingerprints`
- `cache_key_sha256`
- `cache_hit_by_layer`
- `retrieved_chunk_ids`
- `expanded_chunk_ids`
- `citation_ids`
- `source_verdict`
- `latency_ms_by_stage`
- `provider_error_class`
- `fallback`
- `rollback_used`

Forbidden trace fields by default:

- raw Gemini key;
- raw query;
- full prompt;
- full retrieved text;
- full provider payload.

## 6. Implementation checklist

### P8.0 - Entry confirmation

- [ ] Confirm owner approval to start Phase 8 implementation.
- [ ] Confirm whether FastAPI dependency is allowed.
- [ ] Confirm whether Phase 8 should be CLI-only first or API service first.
- [ ] Confirm canary query set owner-approved and not used for tuning.
- [ ] Confirm latency/cost budget.
- [ ] Record current git commit and dirty status.

### P8.1 - Runtime app skeleton

- [ ] Implement `/health`.
- [ ] Implement `/answer` with mock Gemini support.
- [ ] Return controlled error shape.
- [ ] Keep `bm25_safe_router` as rollback.
- [ ] Add tests for health, answer success, answer refusal, and controlled
  failure.

### P8.2 - Phase 7 integration

- [ ] Connect retrieval runtime.
- [ ] Connect answer generation/Gemini runtime.
- [ ] Connect source provenance.
- [ ] Connect source verification.
- [ ] Connect RAG cache.
- [ ] Ensure stale fingerprints miss/fail closed.
- [ ] Add tests for source-verification failure blocking response.

### P8.3 - Tracing

- [ ] Implement safe trace builder.
- [ ] Write traces to JSONL artifact.
- [ ] Redact raw query/prompt/key.
- [ ] Add tests for trace shape and redaction.
- [ ] Add replay helper for local debug.

### P8.4 - Canary gate

- [ ] Implement `phase8_canary_gate`.
- [ ] Run control mode.
- [ ] Run candidate mode.
- [ ] Run shadow mode.
- [ ] Compare source verdicts, citations, refusal, latency, cache, and errors.
- [ ] Generate summary/report/cases/traces/decision artifacts.

### P8.5 - Router experiments

- [ ] Implement `no_router` baseline.
- [ ] Implement `rule_router` only if it can be tested deterministically.
- [ ] Add `llm_router` only behind explicit flag.
- [ ] Add `agentic_router` only after rule/LLM router evidence shows need.
- [ ] Compare router variants against `no_router`.
- [ ] Reject any router with quality regression, high wrong-route rate, or
  unacceptable latency/cost.

### P8.6 - Real Gemini canary

- [ ] Run mock canary first.
- [ ] Run real Gemini smoke only after mock canary passes.
- [ ] Run a small owner-approved real query canary.
- [ ] Confirm no secret/raw-query leak.
- [ ] Confirm fail-closed on provider errors.
- [ ] Confirm rollback path still works.

### P8.7 - Documentation and closeout

- [ ] Update campaign completion status.
- [ ] Write canary runbook.
- [ ] Write rollback runbook.
- [ ] Record final commands and test results.
- [ ] Record final decision.

## 7. Test plan

Required inherited regression:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py -q
python -m pytest tests/test_phase7_source_provenance.py tests/test_phase7_source_verification.py tests/test_phase7_cache.py tests/test_gemini_runtime.py tests/test_phase7_source_cache_gate.py -q
```

Required Phase 8 unit tests:

```powershell
python -m pytest tests/test_phase8_runtime_app.py -q
python -m pytest tests/test_phase8_tracing.py -q
python -m pytest tests/test_phase8_router.py -q
python -m pytest tests/test_phase8_canary_gate.py -q
```

Required Phase 8 broader smoke:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py tests/test_phase7_source_provenance.py tests/test_phase7_source_verification.py tests/test_phase7_cache.py tests/test_gemini_runtime.py tests/test_phase7_source_cache_gate.py tests/test_phase8_runtime_app.py tests/test_phase8_tracing.py tests/test_phase8_router.py tests/test_phase8_canary_gate.py -q
```

Optional full suite:

```powershell
python -m pytest -q
```

## 8. Debug plan

Debug priority order:

1. Check API controlled error shape.
2. Check trace redaction.
3. Check source verifier verdict.
4. Check cache hit/miss and source fingerprints.
5. Check route decision and router confidence.
6. Check Gemini provider error class.
7. Check rollback path.

Every failed canary case must produce:

- safe trace;
- route decision;
- retrieved IDs;
- citation IDs;
- source verifier table;
- cache metadata;
- provider error class if any;
- rollback/fallback event if any.

## 9. Gate requirements

Inherited Phase 7 gates:

- `unsupported_claim_count = 0`
- `unverified_required_claim_count = 0`
- `citation_outside_context_count = 0`
- `forbidden_claim_count = 0`
- `cold_warm_output_identity = true`
- `stale_invalidation = true`
- `secret_or_raw_query_leak_count = 0`
- mock Gemini gate passes before real Gemini use.

Phase 8 API gates:

- `/health` passes.
- `/answer` returns controlled schema.
- provider timeout fails closed.
- malformed provider output fails closed.
- rollback path returns valid response or controlled refusal.
- no raw key/query/prompt leak in traces.

Phase 8 canary gates:

- source verdict pass rate must be `100%` for answered responses;
- citation outside context count must be `0`;
- forbidden claim count must be `0`;
- candidate must not reduce inherited A2 answer metrics;
- candidate must not regress against control on approved regression set;
- p95 latency must stay within owner-approved SLA;
- cache stale rate must be `0`;
- real Gemini smoke must pass before canary-ready decision.

Router/agent gates:

- wrong-route rate must be `0` on safety-critical cases;
- no quality regression versus `no_router`;
- no increase in unsupported/unverified claims;
- p95 latency and provider call count stay within budget;
- route decision never uses gold labels or expected citations;
- agent/router can be disabled by feature flag without code changes.

## 10. Decision outcomes

Phase 8 can end in exactly one of these decisions:

```text
phase8_blocked_fix_required
phase8_shadow_canary_pass
phase8_router_not_promoted
phase8_ready_for_limited_user_test
phase8_ready_for_runtime_promotion
```

Decision rules:

- Use `phase8_blocked_fix_required` if any API/source/cache/security gate
  fails.
- Use `phase8_shadow_canary_pass` if runtime/canary passes but user-facing
  exposure is not approved.
- Use `phase8_router_not_promoted` if the API canary passes but router/agent
  variants do not beat `no_router`.
- Use `phase8_ready_for_limited_user_test` if API canary passes and owner
  approves a controlled user test.
- Use `phase8_ready_for_runtime_promotion` only if canary, rollback, tracing,
  source verification, cache, and owner approval all pass.

## 11. Recommended execution order

1. Implement tracing and safe runtime schemas.
2. Implement local runtime/API wrapper using mock Gemini.
3. Implement canary gate in mock mode.
4. Run inherited Phase 7 gate as preflight.
5. Run Phase 8 mock canary.
6. Run real Gemini smoke.
7. Run small owner-approved real canary.
8. Test `no_router` versus `rule_router`.
9. Only add LLM/agent router if simple routing has a measurable gap.
10. Generate Phase 8 decision artifacts.

This order keeps the system boring at the point where safety matters most:
first prove the API, tracing, rollback, source verification, and cache are
stable; then evaluate whether router/agent complexity earns its keep.
