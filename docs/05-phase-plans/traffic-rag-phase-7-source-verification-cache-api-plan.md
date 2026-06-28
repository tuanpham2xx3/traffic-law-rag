# Traffic-RAG - Phase 7: Source Verification, Cache, and Gemini API Plan

Date: 2026-06-28

Status: `planned`

Owner approval: `approved_to_plan`

This document defines the implementation direction, completion requirements,
checklist, test/debug plan, and decision gates for Phase 7. Phase 7 may use the
real Gemini API keys already available in `config/gemini.keys.env`, but key
values must never be printed, committed, copied into reports, or written to
debug artifacts.

## 1. Current baseline

Completed entry evidence:

- H3 final retrieval gate: `final_retrieval_pass`
- A2 answer gate: `answer_gate_pass`
- R2 runtime contract smoke: `runtime_contract_pass`
- Pre-Phase 7 prep: `complete`
- Real Gemini key pool: available locally in `config/gemini.keys.env`

Current runtime posture:

```text
Default retriever:  bm25_safe_router
Candidate retriever: routed_intent_rerank
Answer generator: deterministic_context_expanded_v1
Rollback path: bm25_safe_router
```

Phase 7 must not remove the rollback path. Any API/runtime behavior must be
feature-flagged, testable with mock Gemini, and safe to disable.

## 2. Phase 7 objective

Build a verifiable runtime path for:

1. retrieval;
2. context packing;
3. Gemini answer generation;
4. source verification;
5. cache lookup/write/invalidation;
6. safe debug tracing;
7. gate report and go/no-go decision.

The main quality target is not "answer looks good"; it is:

- every material claim is supported by approved source chunks;
- citations are inside the packed context;
- stale cache cannot be served after source/config changes;
- Gemini failures fail closed or fall back by explicit policy;
- logs and artifacts do not leak secrets, raw prompt, or raw query by default.

## 3. Non-goals

Phase 7 must not:

- tune against H3 holdout;
- silently change production/default retriever;
- remove `bm25_safe_router`;
- log raw Gemini keys;
- log full prompt by default;
- log raw user query by default;
- accept Gemini output without schema/source validation;
- cache responses without corpus/config/model fingerprints;
- pass source verification if required validity metadata is missing for a
  temporal/validity case.

## 4. Required deliverables

Code deliverables:

- `research/source_provenance.py`
- `research/source_verification.py`
- `research/rag_cache.py`
- `research/gemini_runtime.py`
- `research/phase7_source_cache_gate.py`

Test deliverables:

- `tests/test_phase7_source_provenance.py`
- `tests/test_phase7_source_verification.py`
- `tests/test_phase7_cache.py`
- `tests/test_gemini_runtime.py`
- `tests/test_phase7_source_cache_gate.py`

Data/report deliverables:

- `data/laws/eval/research/phase7_source_cache/phase7-summary.md`
- `data/laws/eval/research/phase7_source_cache/phase7-report.json`
- `data/laws/eval/research/phase7_source_cache/phase7-cases.csv`
- `data/laws/eval/research/phase7_source_cache/phase7-debug-replay.jsonl`
- `data/laws/eval/research/phase7_source_cache/phase7-decision.md`

Documentation deliverables:

- this plan;
- updated campaign completion status after Phase 7 decision;
- updated Gemini/runtime safety notes if implementation changes policy.

## 5. Architecture direction

### 5.1 Source provenance

Purpose: create a single normalized source metadata layer.

Inputs:

- `data/laws/corpus_v1_manifest.yaml`
- `data/laws/chunks/corpus_v1_chunks.jsonl`
- `data/laws/chunks/corpus_v1_lookup.json`
- `data/laws/chunks/corpus_v1_bm25.json`
- `data/laws/metadata/validity_overrides.yaml`

Outputs per chunk:

- `chunk_id`
- `doc_id`
- title/source title
- article/khoan/diem path when available
- issuer/document role when available
- validity metadata
- source file path
- source fingerprint fields

Required fingerprints:

- `corpus_manifest_sha256`
- `chunks_sha256`
- `lookup_sha256`
- `bm25_sha256`
- `validity_overrides_sha256`

### 5.2 Source verification

Purpose: verify that the answer is supported by the context and approved
source metadata.

Minimum verification checks:

- split answer into atomic claims;
- map each claim to one or more supporting chunks;
- verify every citation exists in packed context;
- verify expected multi-hop/supporting documents are present;
- verify temporal/validity claims have enough metadata;
- mark unsupported or unverified claims explicitly;
- fail closed on material unsupported claims.

Output schema must extend the current lightweight schema:

```yaml
case_id: string
verifier_version: string
verdict: passed | changes_requested | rejected
claims:
  - claim: string
    material: boolean
    supported: boolean
    supported_by: [chunk_id]
    citation_status: valid | outside_context | missing | not_required
    validity_status: verified | not_applicable | missing_metadata | conflict
    note: string
issues:
  - code: string
    severity: info | warning | error
    message: string
metrics:
  unsupported_claim_count: int
  unverified_required_claim_count: int
  citation_outside_context_count: int
  forbidden_claim_count: int
timestamp: string
```

### 5.3 RAG cache

Purpose: cache safely without serving stale answers.

Cache layers:

- retrieval cache;
- context-pack cache;
- Gemini answer cache;
- source-verification cache.

Cache key must include:

- `query_sha256`
- `retriever_variant`
- `top_k`
- `candidate_k`
- `rank_depth`
- `max_context_chunks`
- `context_policy`
- `answer_generator_variant`
- `gemini_model_id`
- `prompt_version`
- `source_verifier_version`
- all source/corpus fingerprints.

Invalidation triggers:

- corpus manifest changes;
- chunk file changes;
- lookup/BM25 file changes;
- validity metadata changes;
- retriever variant/config changes;
- context policy changes;
- prompt version changes;
- Gemini model changes;
- source verifier schema/version changes.

### 5.4 Gemini runtime

Purpose: provide a controlled adapter around the real Gemini API.

Requirements:

- load keys from `config/gemini.keys.env`;
- never log key values;
- support multiple keys;
- rotate on rate limit/quota exceeded;
- retry at most `GEMINI_MAX_RETRIES_PER_KEY` per key;
- fail closed if all keys are exhausted;
- classify provider errors;
- support mock mode for tests;
- validate structured output before returning;
- include request timeout;
- expose safe observability metadata.

Allowed runtime metadata:

- `request_id`
- `query_sha256`
- `retriever_variant`
- `answer_generator_variant`
- `model_id`
- `config_version`
- `cache_key_sha256`
- `cache_hit`
- `latency_ms_by_stage`
- `retrieved_chunk_ids`
- `expanded_chunk_ids`
- `citation_ids`
- `source_verdict`
- `provider_error_class`
- `key_rotation_count`

Forbidden runtime metadata by default:

- raw Gemini key;
- raw user query;
- full prompt;
- full answer debug context;
- full provider payload.

## 6. Implementation checklist

### P7.0 - Entry confirmation

- [ ] Confirm owner approval to start Phase 7 implementation.
- [ ] Verify exact Gemini model ID against official Gemini documentation.
- [ ] Confirm whether API layer is in-scope for this repo or only runtime
  library/gate scripts.
- [ ] Confirm dependency policy for Gemini client and optional API server.
- [ ] Record current git commit and dirty status in Phase 7 run manifest.

### P7.1 - Source provenance

- [ ] Implement source metadata loader.
- [ ] Implement file SHA-256 fingerprint helper.
- [ ] Implement chunk/doc provenance lookup by `chunk_id`.
- [ ] Implement validity metadata merge.
- [ ] Add unit tests for missing files, valid files, and deterministic hashes.
- [ ] Add fixture covering at least one temporal/validity document.

### P7.2 - Source verifier

- [ ] Extend source-check output schema.
- [ ] Implement deterministic claim extraction baseline.
- [ ] Implement claim-to-citation support validation.
- [ ] Implement citation-inside-context validation.
- [ ] Implement validity metadata blocker for temporal/validity cases.
- [ ] Implement verdict aggregation.
- [ ] Add tests for passed, unsupported, citation mismatch, and missing
  validity metadata cases.

### P7.3 - Cache

- [ ] Implement cache key builder.
- [ ] Implement cold cache write/read.
- [ ] Implement warm cache parity check.
- [ ] Implement stale fingerprint detection.
- [ ] Implement cache namespace per layer.
- [ ] Add tests for key determinism.
- [ ] Add tests for invalidation on changed corpus/config/model/prompt.
- [ ] Add tests that stale cache fails closed or misses.

### P7.4 - Gemini runtime

- [ ] Implement secret env loader.
- [ ] Implement key pool parser.
- [ ] Implement provider adapter interface.
- [ ] Implement real Gemini adapter.
- [ ] Implement mock Gemini adapter.
- [ ] Implement rate-limit/quota retry rotation.
- [ ] Implement timeout handling.
- [ ] Implement structured output parser.
- [ ] Implement log redaction tests.
- [ ] Add tests for malformed response, timeout, quota, rate limit, and all
  keys exhausted.

### P7.5 - End-to-end gate

- [ ] Build phase gate runner.
- [ ] Run control path with `bm25_safe_router`.
- [ ] Run candidate path with `routed_intent_rerank` where allowed.
- [ ] Run mock Gemini gate first.
- [ ] Run real Gemini smoke only after mock gate passes.
- [ ] Generate per-case CSV.
- [ ] Generate machine JSON report.
- [ ] Generate human summary.
- [ ] Generate decision document.

### P7.6 - Documentation and closeout

- [ ] Update campaign completion status.
- [ ] Record final commands and test results.
- [ ] Record any Gemini runtime limitations.
- [ ] Record whether Phase 7 is blocked, shadow-only, or ready for canary.
- [ ] Keep `config/gemini.keys.env` untracked.

## 7. Test plan

Required local regression:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py -q
python -m pytest tests/test_h2_final_retrieval_gate.py tests/test_phase4_targeted_rerank.py -q
```

Required Phase 7 tests:

```powershell
python -m pytest tests/test_phase7_source_provenance.py -q
python -m pytest tests/test_phase7_source_verification.py -q
python -m pytest tests/test_phase7_cache.py -q
python -m pytest tests/test_gemini_runtime.py -q
python -m pytest tests/test_phase7_source_cache_gate.py -q
```

Required broader smoke:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py tests/test_phase7_source_provenance.py tests/test_phase7_source_verification.py tests/test_phase7_cache.py tests/test_gemini_runtime.py tests/test_phase7_source_cache_gate.py -q
```

Optional full suite:

```powershell
python -m pytest -q
```

## 8. Debug plan

Every Phase 7 run must produce a replay-safe debug artifact.

Replay artifact fields:

- `request_id`
- `case_id`
- `query_sha256`
- `retriever_variant`
- `model_id`
- `cache_key_sha256`
- `cache_hit_by_layer`
- `source_fingerprints`
- `retrieved_chunk_ids`
- `expanded_chunk_ids`
- `context_policy`
- `citation_ids`
- `claim_verification_table`
- `verdict`
- `latency_ms_by_stage`
- `error_class`

Debug workflow:

1. If a case fails, inspect verifier issue codes first.
2. If citation is outside context, debug context packing before Gemini.
3. If claim is unsupported, debug prompt/schema before retrieval.
4. If cache mismatch appears, compare source/config fingerprints.
5. If Gemini fails, replay the same case with mock Gemini.
6. If mock passes and real fails, inspect provider error class and structured
   output parser.

## 9. Gate requirements

Inherited non-regression gates:

- required fact recall must not decrease versus approved control;
- citation recall must not decrease versus approved control;
- citation precision must not decrease versus approved control;
- refusal accuracy must not decrease versus approved control;
- forbidden claim rate must be `0`;
- internal term leak rate must be `0`;
- no missing responses;
- no empty retrieval results;
- determinism passes for deterministic layers.

New source gates:

- `unsupported_claim_rate = 0`
- `unverified_required_claim_rate = 0`
- `citation_outside_context_count = 0`
- `forbidden_claim_count = 0`
- `effective_date_unverified_blockers = 0` for temporal/validity cases
- `source_verification_pass_rate = 100%` on the approved gate set

New cache gates:

- `cold_warm_output_identity = 100%`
- `stale_cache_served_count = 0`
- `cache_invalidation_correctness = 100%`
- `cache_debug_replay_pass = 100%`
- `secret_or_raw_query_leak_count = 0`

New Gemini/API gates:

- mock Gemini gate passes before real Gemini smoke;
- real Gemini smoke has no secret/log leaks;
- malformed provider output fails closed;
- all-keys-exhausted path fails closed;
- rate-limit/quota path rotates keys as configured;
- timeout path returns controlled error shape.

## 10. Decision outcomes

Phase 7 can end in exactly one of these decisions:

```text
phase7_blocked_fix_required
phase7_pass_shadow_only
phase7_ready_for_canary
```

Decision rules:

- Use `phase7_blocked_fix_required` if any source/cache/security gate fails.
- Use `phase7_pass_shadow_only` if all gates pass but real Gemini/API latency,
  dependency, or deployment posture is not ready for canary.
- Use `phase7_ready_for_canary` only if source/cache/security gates pass, real
  Gemini smoke passes, rollback is verified, and owner approves canary.

## 11. Recommended execution order

1. Implement source provenance and tests.
2. Implement source verification and tests.
3. Implement cache and invalidation tests.
4. Implement Gemini runtime with mock tests.
5. Run mock end-to-end Phase 7 gate.
6. Run a small real Gemini smoke using the local key pool.
7. Generate Phase 7 reports.
8. Decide blocked, shadow-only, or canary-ready.

This order keeps the expensive and externally variable Gemini step last. It
also makes failures easier to isolate: source and cache correctness are proven
before provider behavior enters the loop.
