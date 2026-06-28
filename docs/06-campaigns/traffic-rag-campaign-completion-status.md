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

- Plan: `docs/06-campaigns/traffic-rag-c3-retrieval-improvement-campaign-plan.md`
- Workflow: `evals/workflow/c3-retrieval-improvement.yaml`
- Final manifest: `data/laws/eval/research/c3_retrieval_improvement/c3_final_manifest.yaml`
- Decision: `c3_shortlist_candidate`
- Shortlisted candidate: `routed_intent_rerank`
- Implementation: `traffic_eval.retrieval.phase4_targeted_rerank.run_variant`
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

- Plan: `docs/04-research-eval/traffic-rag-h3-final-retrieval-gate-plan.md`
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

- Plan: `docs/05-phase-plans/traffic-rag-phase-7-source-verification-cache-api-plan.md`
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

- Plan: `docs/05-phase-plans/traffic-rag-phase-8-router-agent-tracing-canary-plan.md`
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

- Plan: `docs/05-phase-plans/traffic-rag-phase-9-limited-user-test-promotion-plan.md`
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

Status: `repository_automation_complete / production_requirements_approved`

- Plan:
  `docs/07-production/traffic-rag-phase-10-runtime-promotion-production-hardening-plan.md`
- Production execution plan:
  `docs/07-production/traffic-rag-phase-10-production-execution-plan.md`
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
- `research/phase10_canary_closeout_gate.py`

Verification:

- Phase 10 focused suite: `59 passed`
- inherited Phase 7-9 regression: `52 passed`
- full repository suite: `283 passed`
- local shadow SLO: `pass`
- source-verification fault response: `rollback`
- latency fault response: `pause`
- rollback rehearsal: `pass`
- real Gemini smoke: `pass`
- artifact redaction scan: `pass`

Historical local-gate decision:
`phase10_blocked_environment_required`.

Current planning state:
`production_requirements_approved / implementation_pending`.

Completion summary:
`data/laws/eval/research/phase10_runtime_promotion/phase10-completion-summary.md`

Selected deployment target:

- profile: `docs/07-production/traffic-rag-production-vps-profile.md`
- architecture:
  `docs/07-production/traffic-rag-production-deployment-architecture.md`
- Debian 13 Trixie, user `daytona`, passwordless sudo/root verified
- `4 vCPU`, `8 GiB RAM`, `10 GiB` application overlay
- base-system storage is outside the overlay quota
- disk expansion is unavailable
- overlay persistence across restart still requires verification
- ingress: Cloudflare Tunnel supervised without systemd
- tunnel transport: forced HTTP/2 over outbound TCP `7844`; QUIC unavailable
- local origin: `http://127.0.0.1:8000`
- public app: `hoidapgiaothong.pqt69.site`
- public API: `apihoidapgiaothong.pqt69.site`
- protected operations: `opshoidapgiaothong.pqt69.site`
- Gemini 3.1 Flash Lite quota: `15 RPM / 250K TPM / 500 RPD`
- runtime guard: `12 RPM / 200K TPM / 400 RPD`
- configured Gemini keys: `10`, from 10 distinct accounts/projects
- aggregate Gemini quota: `150 RPM / 2.5M TPM / 5,000 RPD`
- initial global runtime guard: `60 RPM / 1M TPM / 4,000 RPD`
- Gemini key rotation: round-robin, `60s` rate cooldown, `6h` quota cooldown,
  one attempt/key, fail closed when all keys are unavailable
- traffic target: `60` generated answers/minute and `4,000`/day
- overload control: one worker, 8 Gemini calls, bounded queue `40`, maximum
  queue wait `20s`, then `429 Retry-After`
- shared state: SQLite WAL; Redis deferred until horizontal scaling
- alert channel: outbound-only Telegram bot to a private operator chat/group
- Telegram cannot deploy, run shell commands, or trigger rollback
- public access: Turnstile -> 30-minute anonymous session -> CSRF-protected API
- browser API key: prohibited
- external machine API: disabled at launch
- operations: Cloudflare Access plus origin-side JWT validation and role checks
- frontend: React/Vite/TypeScript using `assistant-ui` React primitives,
  Tailwind, shadcn/ui, and Lucide
- frontend references: `vercel/ai-chatbot` for polished UX and
  `render-examples/RAG-chatbot-template` for citation/RAG flow only
- UX: ChatGPT/Gemini-style multi-conversation chat with citations and sources
- history: browser IndexedDB; raw server-side chat retention disabled at launch
- transport: SSE progress plus verified-answer reveal, never raw Gemini tokens
- autonomy: conversational RAG only; arbitrary agent tools disabled
- owner-approved defaults: verified-answer reveal, Turnstile, Access,
  Telegram alerts, private R2, Supervisor/Daytona recovery test, 30-day safe
  telemetry, no default raw-query retention, legal disclaimer, owner-only final
  promotion, and automatic BM25 rollback
- selected router: `rule_router` from Phase 9 promotion evidence
- availability: single Daytona sandbox accepted for MVP; no HA
- dead-man monitor: scheduled Cloudflare Worker -> Telegram
- Gemini paid budget: `0`; no automatic billing/tier upgrade
- explicit feedback retention: `90 days`
- CI/CD: deferred; initial production deployment is manual
- Nginx/Certbot: omitted from the initial production stack
- apt, Node/npm, Python/pip, Git/curl/wget, and build tools are available
- Docker CLI 29.2.1 and Compose v5.0.2 exist, but Docker deployment is
  unavailable because the daemon/socket does not exist
- systemd is unavailable by sandbox design
- production runtime: direct Python virtualenv
- startup: Daytona entrypoint session running Supervisor in foreground
- Supervisor manages Uvicorn and `cloudflared`; SysV services are not used
- normal stop/start and automatic public recovery require one live preflight;
  deletion/recreation requires snapshot, volume, or external backup
- backup target: private Cloudflare R2 for sources/corpus/releases; private
  GitHub for code and manifests
- downloaded E5 cache (`~1.06 GiB`) is reproducible and excluded from backup
- backend/corpus: independent immutable releases and rollback paths
- production corpus: validated read-only local bundle; R2 is backup/release
  storage, not queried during user requests

## Phase 10 production execution slice - P10.10 to P10.12

Status: `production_package_local_slice_pass / deployment_pending`

Completed locally:

- stable `traffic_rag` production package;
- typed fail-fast production config for the approved Daytona/direct-Python
  deployment;
- singleton runtime wrapper and verified-answer reveal/cache contract;
- SQLite WAL state, quota/idempotency/cache/audit/alert/rollout schema;
- bounded queue primitives;
- FastAPI app factory with host zoning, CORS, Turnstile test adapter, signed
  anonymous session, CSRF, admission/status/SSE, and protected ops gate;
- Daytona Supervisor/cloudflared/preflight/smoke/rollback templates.

Verification:

- production focused suite: `28 passed`
- production + Phase 10 focused suite: `87 passed`
- full repository suite: `322 passed`

Still pending before production deployment: live Cloudflare Access JWKS
adapter, feedback retention endpoint/job, frontend, Telegram/dead-man/R2,
Daytona bootstrap/install, public smoke, stop/start recovery, and real canary
evidence.

## Phase 10 production execution slice - P10.13

Status: `runtime_safety_local_pass / deployment_pending`

Completed locally:

- production runtime safe route decision via `rule_router`;
- singleton retrieval remains warmed once per process;
- `rule_router`-selected candidate retrieval is served through a singleton
  retriever when allowed;
- Gemini pool fail-closed behavior propagates provider attempts and key
  rotation metadata;
- source/citation verification runs before any answer reveal/cache;
- verified-answer cache identity includes corpus, router, verifier, model, and
  prompt version;
- BM25 control/rollback path remains `bm25_safe_router` and is used for
  provider or verification failure.

Verification:

- production focused suite: `32 passed`
- production + Phase 10 focused suite: `91 passed`
- inherited Phase 7-9 safety/router regression: `22 passed`
- full repository suite: `328 passed`

Still pending before production deployment: live provider smoke on Daytona,
frontend P10.14, feedback retention/JWKS completion, Telegram/dead-man/R2,
public smoke, stop/start recovery, and real shadow/canary evidence.
