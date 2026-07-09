# RF12.1 Context-Limited Production E2E Benchmark Plan

Date: 2026-07-09

## Scope

RF12.1 validates the current backend chat-context path under a production-like `/v1/ask` harness, but only for context-limited readiness. Passing this plan must not be described as full production context persistence readiness.

The campaign starts from RF12.0 decision `rf12_0_context_ready_limited` and keeps the existing BE chat-history shape intact. The benchmark must prove that safe context metadata is attached to RAG cache identity, deterministic/direct routes stay cheap, legal answers remain citation-faithful, and follow-up questions can use bounded prior turns without leaking raw decrypted history into artifacts.

## Gates

1. `rf12_1_e2e_eval_set_gate`
   - Creates or validates `data/laws/eval/rf12_1/eval_set/rf12_1_eval_cases.json`.
   - Requires at least 100 cases and all RF12.1 groups.
   - Default target is 120 synthetic privacy-safe cases.

2. `production_e2e_benchmark`
   - Runs every case through `/v1/ask` with authenticated chat history enabled.
   - Uses a mock retriever and mock Gemini provider.
   - Uses a benchmark SQLite store that preserves request lifecycle but bypasses launch throttle quotas, because RF12.1 measures E2E routing/context behavior, not RPM limits.
   - Emits JSONL rows and summary metrics without raw decrypted stored history.

3. `rf12_1_production_e2e_benchmark_gate`
   - Requires hard-safety pass:
     - smalltalk provider calls: 0
     - invented citations: 0
     - legal `not_required`: 0
     - cross-conversation leakage: 0
     - RF11 only enabled for allowed groups
     - citation faithfulness >= 0.98
     - required fact coverage >= 0.90
     - `context_limited=true`
   - Requires quality pass:
     - case count >= 100
     - route accuracy >= 0.95
     - ok rate >= 0.98
     - expected citation hit >= 0.85
     - context fingerprint present rate = 1.0 for context-sensitive cases

4. `rf12_1_production_readiness_decision_gate`
   - Allowed final decisions include:
     - `rf12_1_production_candidate_limited_scope`
     - `rf12_1_e2e_pass_context_limited`
     - `rf12_1_keep_shadow_only`
     - `rf12_1_blocked_need_more_eval`
     - `rf12_1_blocked_regression_found`

## Non-Goals

- Do not claim full Supabase-backed context persistence readiness.
- Do not add raw decrypted chat history to benchmark artifacts.
- Do not relax RF11 citation/source constraints.
- Do not treat quota throttle bypass in the harness as a production behavior change.
