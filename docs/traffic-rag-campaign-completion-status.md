# Traffic RAG campaign completion status

Date: 2026-06-27

## H1 — Fresh locked holdout

Status: `complete / frozen`

- Gold Owner approval: `30/30`
- Final replacement: `H1-B033v4`
- Rejected/superseded:
  - `H1-B033v2`: novelty collision with historical expressway transition intent
  - `H1-B033v3`: out-of-scope after railway / NĐ81 context
- Canonical holdout: `evals/gold/h1/holdout-frozen.yaml`
- H1 QA: `pass`

## H2 — Final Retrieval Gate

Status: `complete / keep_frozen_control`

- Valid official run: `data/laws/eval/research/h2_final_retrieval_gate/official_after_h1_freeze/`
- Candidate: `calibrated_doc_guard`
- Control: `bm25_safe_router`
- Decision: `keep_frozen_control`
- Passed:
  - SLA
  - determinism
  - no missing case
  - no empty result
  - doc recall not lower
  - MRR not lower
- Failed:
  - zero regression vs control
  - chunk recall >= control
- Regression/recall-loss cases:
  - `H1-B008`
  - `H1-B036`

Conclusion: C1 is not promoted beyond research candidate.

## A1 — Answer Gate for C1

Status: `blocked_by_H2`

Reason: A1 only opens if C1 passes H2. Because H2 official decision is
`keep_frozen_control`, C1 must not be connected to answer generation as a
promotion/default candidate in this campaign.

Permitted future work: open a separate generation or retrieval-fix campaign
with a fresh protocol. Do not tune against the frozen H1 holdout.

## R1 — Runtime Integration

Status: `blocked_by_H2`

Reason: runtime default switch or API/app integration for C1 requires passing
both retrieval and answer gates. H2 did not pass, so rollback/default remains
the frozen control path.

Permitted future work: keep BM25 rollback path; only add C1 runtime flag in a
separate experimental/shadow-only campaign if explicitly scoped.

## P5 — Typed Legal-Edge Benchmark

Status: `complete / not_promoted`

- Output: `data/laws/eval/research/typed_legal_edge_benchmark_after_h2/`
- Edge gold seed: `evals/gold/p5/typed-legal-edge-gold.yaml`
- Typed-edge seed relation count: `36`
- Seed edge support check: `0` missing citations
- Best candidate variant: `routed_article_budget2`
- Phase 5 candidate subset: `9`
- Decision: `phase5_not_promoted`
- Gate failures:
  - candidate subset chunk recall gain was negative
  - zero new regressions failed
  - no newly fixed cases
  - overall recall/MRR did not stay non-lower

Conclusion: graph/typed-edge retrieval stays research evidence only. Do not
open graph-runtime integration from this result.

## Final campaign posture

- Production/default retrieval remains `bm25_safe_router` / frozen control.
- `calibrated_doc_guard` remains a research candidate, not default runtime.
- `routed_intent_rerank` passed H3 retrieval gate and A2 answer gate, but is
  not production/default until R2 runtime integration passes.
- C2 remains closed and unused.
- P5 graph retrieval remains research-only and not promoted.

## C3 — Retrieval improvement after H2 failure

Status: `research_complete_shortlist_frozen`

- Plan: `docs/traffic-rag-c3-retrieval-improvement-campaign-plan.md`
- Workflow: `evals/workflow/c3-retrieval-improvement.yaml`
- Final manifest: `data/laws/eval/research/c3_retrieval_improvement/c3_final_manifest.yaml`
- Decision: `c3_shortlist_candidate`
- Shortlisted candidate: `routed_intent_rerank`
- Implementation: `research.phase4_targeted_rerank.run_variant`
- Frozen config:
  - `top_k = 10`
  - `candidate_k = 50`
- Dev/validation metrics:
  - All R@10: `0.678`
  - Chunk R@10: `0.734`
  - Doc R@10: `0.828`
  - MRR@10: `0.630`
  - P95 latency: `55.3 ms` in determinism rerun
  - Pass-to-fail regressions vs control: `0`
- Determinism: `pass`, 3/3 signatures identical
- Tests: `38 passed`

Promotion status: retrieval/answer promotion gates passed after H3 and A2.
Runtime/default promotion is still blocked pending R2 integration with feature
flag, observability, smoke tests, canary and rollback.

## H3 — Final Retrieval Gate for C3

Status: `complete / final_retrieval_pass`

- Plan: `docs/traffic-rag-h3-final-retrieval-gate-plan.md`
- Gold Owner approval: `APPROVED H3`
- Canonical holdout: `evals/gold/h3/holdout-frozen.yaml`
- Holdout manifest: `evals/gold/h3/h3-holdout-manifest.yaml`
- Protocol: `data/laws/eval/research/h3_final_retrieval_gate/h3-gate-protocol.yaml`
- Official run: `data/laws/eval/research/h3_final_retrieval_gate/official_holdout/`
- Candidate: `routed_intent_rerank`
- Control: `bm25_safe_router`
- Reference/report-only: `bm25_baseline`
- Decision: `final_retrieval_pass`
- Cases: `30`
- Frozen config:
  - `top_k = 10`
  - `candidate_k = 50`
- Official H3 metrics:
  - Control All/Chunk/Doc R@10: `0.733 / 0.733 / 0.733`
  - Candidate All/Chunk/Doc R@10: `0.733 / 0.733 / 0.733`
  - Control MRR@10: `0.581`
  - Candidate MRR@10: `0.581`
  - Candidate P95 latency: `48.3 ms`
- Gate checks:
  - zero regression vs control: `pass`
  - All R@10 >= control: `pass`
  - Chunk R@10 >= control: `pass`
  - Supporting Doc R@10 >= control: `pass`
  - MRR@10 >= control: `pass`
  - SLA P95 <= 100 ms: `pass`
  - determinism: `pass`
  - no missing case / no empty result: `pass`

Conclusion: C3 passed retrieval gate against the frozen control on the fresh
H3 holdout. This does not change production/default retrieval yet; A2 answer
gate must pass before any runtime/default integration.

## A2 — Answer Gate for C3

Status: `complete / answer_gate_pass`

- Protocol: `data/laws/eval/research/a2_answer_gate/a2-gate-protocol.yaml`
- Official run: `data/laws/eval/research/a2_answer_gate/official_holdout/`
- Control retriever: `bm25_safe_router`
- Candidate retriever: `routed_intent_rerank`
- Fixed answer generator: `deterministic_context_expanded_v1`
- Decision: `answer_gate_pass`
- Cases: `30`
- Official A2 metrics:
  - Required fact recall: control `0.733`, candidate `0.733`
  - Citation recall: control `0.733`, candidate `0.733`
  - Citation precision: control `0.733`, candidate `0.733`
  - Forbidden claim rate: control `0.000`, candidate `0.000`
  - Refusal accuracy: control `0.733`, candidate `0.733`
  - Internal-term leak rate: control `0.000`, candidate `0.000`
  - Candidate P95 latency: `53.7 ms`
- Gate checks:
  - missing responses zero: `pass`
  - fact/citation/refusal non-regression: `pass`
  - forbidden claim rate zero: `pass`
  - internal-term leak zero: `pass`
  - latency SLA: `pass`

Conclusion: C3 may proceed to R2 runtime integration. Runtime/default remains
unchanged until R2 passes with feature flag and rollback.

## R2 — Runtime Integration for C3

Status: `complete / runtime_contract_pass`

- Adapter: `research/retriever_runtime.py`
- Tests: `tests/test_retriever_runtime.py`
- Smoke artifact: `data/laws/eval/research/r2_runtime_integration/r2-runtime-smoke.yaml`
- Smoke decision: `data/laws/eval/research/r2_runtime_integration/r2-runtime-smoke-decision.md`
- Supported feature flags:
  - `RETRIEVER_VARIANT=bm25_safe_router`
  - `RETRIEVER_VARIANT=routed_intent_rerank`
- Default/rollback: `bm25_safe_router`
- Candidate: `routed_intent_rerank`
- Observability fields:
  - `request_id`
  - `retriever_variant`
  - `config_version`
  - `latency_ms`
  - `query_sha256`
  - `retrieved_chunk_ids`
  - `retrieved_doc_ids`
  - `filters`
  - `error`
  - `fallback`
- Smoke checks:
  - rollback variant available: `pass`
  - candidate variant available: `pass`
  - both variants return chunks: `pass`
  - observability metadata present: `pass`
  - raw query not logged in run payload: `pass`
  - no runtime error: `pass`

Conclusion: runtime contract is wired with feature flag and rollback at the
research/runtime-adapter layer. This repository does not contain a real
FastAPI/Next app runtime, so API canary/shadow deployment remains an external
integration step. Production default remains `bm25_safe_router` unless the
deployment explicitly sets `RETRIEVER_VARIANT=routed_intent_rerank`.

External deployment checklist:

- add `RETRIEVER_VARIANT=routed_intent_rerank`;
- keep `RETRIEVER_VARIANT=bm25_safe_router` as rollback;
- log retriever variant, config, retrieved chunk IDs, citation IDs and latency;
- run integration tests, local/API smoke tests, shadow/canary if applicable;
- do not remove BM25 rollback.

## Phase 7 - Source verification, cache, and Gemini smoke

Status: `complete / ready_for_canary`

- Plan: `docs/traffic-rag-phase-7-source-verification-cache-api-plan.md`
- Gate runner: `research/phase7_source_cache_gate.py`
- Source provenance: `research/source_provenance.py`
- Source verifier: `research/source_verification.py`
- Cache: `research/rag_cache.py`
- Gemini runtime: `research/gemini_runtime.py`
- Mock gate artifact: `data/laws/eval/research/phase7_source_cache/mock_h3/`
- Real-smoke artifact: `data/laws/eval/research/phase7_source_cache/real_smoke_h3/`
- Recovery summary: `data/laws/eval/research/phase7_source_cache/phase7-recovery-summary.md`

Final decision: `phase7_ready_for_canary`

Gate checks:

- source verification pass rate: `1.000`
- unsupported claim count: `0`
- unverified required claim count: `0`
- citation outside context count: `0`
- forbidden claim count: `0`
- cold/warm cache identity: `pass`
- stale cache invalidation: `pass`
- mock Gemini smoke: `pass`
- real Gemini smoke: `pass`

Safety posture:

- Gemini key values were not written to artifacts.
- Raw user query is not logged by default; safe metadata uses `query_sha256`.
- Rollback retriever remains `bm25_safe_router`.
- Candidate retriever remains feature-flagged as `routed_intent_rerank`.
- Canary still requires explicit deployment approval.

## Phase 8 - API canary, router, and tracing

Status: `complete / ready_for_limited_user_test`

- Plan: `docs/traffic-rag-phase-8-router-agent-tracing-canary-plan.md`
- Runtime app: `research/phase8_runtime_app.py`
- Canary gate: `research/phase8_canary_gate.py`
- Tracing: `research/phase8_tracing.py`
- Router: `research/phase8_router.py`
- Mock canary artifact: `data/laws/eval/research/phase8_canary/mock_h3/`
- Real-smoke artifact: `data/laws/eval/research/phase8_canary/real_smoke_h3/`
- Completion summary: `data/laws/eval/research/phase8_canary/phase8-completion-summary.md`

Final decision: `phase8_ready_for_limited_user_test`

Gate checks:

- health check: `pass`
- runtime smoke: `pass`
- candidate source verification pass rate: `1.000`
- unsupported claim count: `0`
- unverified required claim count: `0`
- citation outside context count: `0`
- forbidden claim count: `0`
- traces written: `pass`
- real Gemini smoke: `pass`

Router result:

- `no_router`: pass
- `rule_router`: no source-verification regression versus candidate baseline
- LLM router / agentic router: not promoted in this phase

Safety posture:

- Rollback retriever remains `bm25_safe_router`.
- Candidate retriever remains feature-flagged as `routed_intent_rerank`.
- Raw Gemini key/query/prompt values were not written to Phase 8 artifacts.
- Limited user test still requires explicit owner approval.

## Phase 9 - Limited user test, feedback loop, and promotion gate

Status: `complete / ready_for_runtime_promotion`

- Plan: `docs/traffic-rag-phase-9-limited-user-test-promotion-plan.md`
- Limited-user gate: `research/phase9_limited_user_gate.py`
- Feedback schema: `research/phase9_feedback.py`
- Promotion decision: `research/phase9_promotion_decision.py`
- Mock limited-user artifact: `data/laws/eval/research/phase9_limited_user_test/`
- Real-smoke artifact: `data/laws/eval/research/phase9_limited_user_test/real_smoke/`
- Completion summary: `data/laws/eval/research/phase9_limited_user_test/phase9-completion-summary.md`

Final decision: `phase9_ready_for_runtime_promotion`

Gate checks:

- accepted or minor rate: `1.000`
- unsafe or wrong answer count: `0`
- out-of-scope wrongly answered count: `0`
- citation issue rate: `0.000`
- p95 latency: `pass` under `5000 ms`
- trace redaction issues: `0`
- source verification issues: `0`
- cache issues: `0`
- runtime errors: `0`
- traces written: `pass`
- rollback available: `pass`
- real Gemini smoke: `pass`

Safety posture:

- Rollback retriever remains `bm25_safe_router`.
- Candidate retriever remains feature-flagged as `routed_intent_rerank`.
- Runtime traces store `query_sha256`, not raw user questions.
- Raw Gemini key/prompt/provider payload values were not written to Phase 9 artifacts.
- Production/default promotion still requires an explicit deployment rollout step.

## Phase 10 - Runtime promotion and production hardening

Status: `repository_automation_complete / phase10_blocked_environment_required`

- Plan:
  `docs/traffic-rag-phase-10-runtime-promotion-production-hardening-plan.md`
- Entry decision: `phase9_ready_for_runtime_promotion`
- Planned rollout:
  `shadow -> 1% -> 5% -> 10% -> 25% -> 50% -> 100%`
- Planned controls:
  deterministic traffic assignment, SLO monitor, promotion state machine,
  circuit breaker, quota/cost guard, alerting, and idempotent rollback
- Rollback retriever: `bm25_safe_router`

Current posture:

- No production/default setting has been changed.
- Local Phase 10 automation is implemented and verified.
- A real rollout additionally requires the target deployment, traffic control,
  metrics/alerts, SLO/quota/cost budgets, and rollback owner.
- `phase10_runtime_promoted` requires real deployment and stabilization
  evidence; mock or local tests alone are insufficient.

Implemented:

- `research/phase10_rollout_config.py`
- `research/phase10_traffic_splitter.py`
- `research/phase10_slo_monitor.py`
- `research/phase10_rollout_controller.py`
- `research/phase10_production_gate.py`

Verification:

- Phase 10 focused suite: `41 passed`
- inherited Phase 7-9 regression: `52 passed`
- full repository suite: `262 passed`
- local shadow SLO: `pass`
- source-verification fault response: `rollback`
- latency fault response: `pause`
- rollback rehearsal: `pass`
- real Gemini smoke: `pass`
- artifact redaction scan: `pass`

Final decision: `phase10_blocked_environment_required`.

Completion summary:
`data/laws/eval/research/phase10_runtime_promotion/phase10-completion-summary.md`
