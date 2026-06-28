# Traffic-RAG - Phase 10: Runtime Promotion and Production Hardening Plan

Date: 2026-06-28

Status: `repository_automation_complete / phase10_blocked_environment_required`

Entry decision: `phase9_ready_for_runtime_promotion`

This document defines the implementation direction, requirements, checklist,
test/debug protocol, rollout gates, rollback rules, and completion evidence for
Phase 10. It inherits every source, citation, cache, privacy, tracing, and
rollback requirement from Phases 7-9.

Phase 10 is a controlled runtime-promotion campaign. Planning or running local
gates must not silently change a production deployment.

## 1. Current baseline

Completed entry evidence:

- H3 retrieval gate: `final_retrieval_pass`
- A2 answer gate: `answer_gate_pass`
- R2 runtime contract: `runtime_contract_pass`
- Phase 7: `phase7_ready_for_canary`
- Phase 8: `phase8_ready_for_limited_user_test`
- Phase 9: `phase9_ready_for_runtime_promotion`

Current safe posture:

```text
Production/default retriever: bm25_safe_router
Promotion candidate:          routed_intent_rerank
Router baseline:              no_router
Optional deterministic router: rule_router
Rollback retriever:           bm25_safe_router
Gemini key source:            gemini.keys.env (value must never be logged)
```

Repository limitation:

- the repository contains runtime adapters and gate runners;
- it does not currently prove the existence of a real production deployment,
  traffic manager, metrics backend, alert manager, or on-call integration;
- deployment-specific changes require the owner to provide or approve the
  target environment and rollout mechanism.

## 2. Phase 10 objective

Promote the approved candidate through a measured traffic ladder, prove that
the system remains safe and operable under production-like conditions, and
produce an auditable decision to promote, hold, or roll back.

Phase 10 must answer:

1. Can the candidate serve runtime traffic without safety regression?
2. Can it stay within latency, availability, error, quota, and cost budgets?
3. Do source verification, citations, cache invalidation, and trace redaction
   remain correct under concurrency and provider failures?
4. Can operators identify incidents from metrics and safe traces?
5. Can automatic and manual rollback restore `bm25_safe_router` quickly?
6. Can the rollout pause without data loss or mixed configuration ambiguity?
7. Is the candidate ready to become the runtime default?

## 3. Non-goals

Phase 10 must not:

- silently edit a production environment or switch 100% traffic;
- remove `bm25_safe_router` or its configuration;
- expose Gemini keys, raw prompts, provider payloads, or raw queries in logs;
- tune against frozen H1/H3 holdouts;
- treat mock traffic as proof of production readiness;
- introduce an LLM/agentic router during promotion;
- enable web fallback or unapproved legal sources;
- make legal/source policy changes as an operational optimization;
- continue rollout when a stop condition is met;
- claim production completion without deployment evidence.

## 4. Required inputs and owner decisions

Inputs already available:

- Phase 7-9 gate implementations and artifacts;
- candidate and rollback retrievers;
- safe tracing and source verification;
- real Gemini smoke capability through `gemini.keys.env`.

Required before real traffic:

- target environment and deployment command or pipeline;
- traffic-splitting mechanism;
- health/readiness endpoint location;
- metrics/log backend and access method;
- alert destination and responsible operator;
- production latency and availability SLOs;
- Gemini quota/rate limits and cost budget;
- approved rollout window;
- rollback authority and maximum rollback time;
- data-retention policy for traces and feedback;
- confirmation whether `no_router` or `rule_router` is the promotion target.

Safe defaults when an owner threshold is not yet supplied:

```text
Candidate traffic ladder: 0% shadow -> 1% -> 5% -> 10% -> 25% -> 50% -> 100%
Minimum observation:       30 minutes and 100 eligible requests per live step
Error rate:                <= control + 0.5 percentage points
Unsafe/wrong count:        0
Source verification:       100% for answered responses
Citation outside context:  0
Trace/secret leak count:   0
Availability:              >= 99.5% during each observation window
Runtime p95 latency:       <= 5000 ms and <= control * 1.25
Runtime p99 latency:       <= 8000 ms
Rollback completion:       <= 5 minutes
Gemini quota utilization:  < 80% of approved limit
Cost/request:              <= approved budget
```

Owner-supplied production SLOs override these defaults only when they are at
least as strict on legal safety, source verification, and secret protection.

## 5. Promotion architecture

### 5.1 Runtime modes

```text
control:  bm25_safe_router
shadow:   control response returned; candidate evaluated without user impact
canary:   candidate serves a bounded percentage of eligible traffic
promoted: candidate is runtime default; control remains available for rollback
rollback: all eligible traffic returns to bm25_safe_router
```

### 5.2 Promotion state machine

```text
planned
  -> preflight_passed
  -> shadow_passed
  -> canary_1_passed
  -> canary_5_passed
  -> canary_10_passed
  -> canary_25_passed
  -> canary_50_passed
  -> runtime_promoted
```

Any live state may transition to:

```text
rollout_paused
rollback_required
rolled_back
phase10_blocked
```

Promotion must be monotonic and checkpointed. A process restart must recover
the last approved state rather than infer a higher traffic percentage.

### 5.3 Traffic assignment

- assignment must be deterministic by a privacy-safe request/session hash;
- assignment must not use gold labels or expected citations;
- internal health checks must be excluded from quality metrics;
- out-of-scope and refused requests must remain in safety metrics;
- retries must not be counted as independent successful requests;
- traffic percentage and config version must be written to safe traces;
- the control path must remain independently callable.

### 5.4 Required controls

- explicit feature flag for candidate activation;
- explicit traffic percentage with validation from `0` to `100`;
- allowlist for eligible environment;
- immutable config/version identifier;
- kill switch;
- circuit breaker for provider/runtime failures;
- bounded retry with jitter for retryable errors only;
- timeout and concurrency limits;
- rate/quota guard;
- safe fallback to control where policy permits;
- idempotent rollback command;
- promotion lock preventing concurrent operators.

## 6. Planned deliverables

Code:

- `research/phase10_rollout_config.py`
- `research/phase10_traffic_splitter.py`
- `research/phase10_slo_monitor.py`
- `research/phase10_rollout_controller.py`
- `research/phase10_production_gate.py`

Tests:

- `tests/test_phase10_rollout_config.py`
- `tests/test_phase10_traffic_splitter.py`
- `tests/test_phase10_slo_monitor.py`
- `tests/test_phase10_rollout_controller.py`
- `tests/test_phase10_production_gate.py`

Artifacts:

- `data/laws/eval/research/phase10_runtime_promotion/phase10-config.json`
- `data/laws/eval/research/phase10_runtime_promotion/phase10-preflight.json`
- `data/laws/eval/research/phase10_runtime_promotion/phase10-events.jsonl`
- `data/laws/eval/research/phase10_runtime_promotion/phase10-metrics.jsonl`
- `data/laws/eval/research/phase10_runtime_promotion/phase10-alerts.jsonl`
- `data/laws/eval/research/phase10_runtime_promotion/phase10-rollback.json`
- `data/laws/eval/research/phase10_runtime_promotion/phase10-report.json`
- `data/laws/eval/research/phase10_runtime_promotion/phase10-summary.md`
- `data/laws/eval/research/phase10_runtime_promotion/phase10-decision.md`

Documentation:

- this plan;
- deployment adapter/runbook;
- alert and incident runbook;
- manual/automatic rollback runbook;
- quota and cost budget record;
- final completion summary;
- updated campaign completion status.

## 7. Implementation checklist

### P10.0 - Approval and environment discovery

- [ ] Confirm owner approval to implement Phase 10 local gates.
- [ ] Identify target deployment environment.
- [ ] Identify traffic-splitting mechanism.
- [ ] Identify deploy, status, pause, resume, and rollback commands.
- [ ] Confirm metrics and alert integrations.
- [ ] Confirm on-call/rollback owner.
- [ ] Confirm rollout window and observation duration.
- [ ] Confirm SLO, quota, and cost thresholds.
- [ ] Confirm target router mode.
- [ ] Record all decisions without storing credentials.

### P10.1 - Frozen rollout configuration

- [ ] Define a typed rollout config schema.
- [ ] Require environment, candidate, control, router, traffic ladder, SLOs,
  observation window, quota, cost, and rollback timeout.
- [ ] Reject unknown retriever/router variants.
- [ ] Reject invalid, decreasing, duplicate, or out-of-range traffic steps.
- [ ] Reject a configuration that lacks the BM25 rollback.
- [ ] Fingerprint the approved config.
- [ ] Redact secret-like fields and values.
- [ ] Add schema and property tests.

### P10.2 - Deterministic traffic splitter

- [ ] Implement stable privacy-safe assignment.
- [ ] Keep the same subject in the same variant during a rollout step.
- [ ] Support shadow, canary, promoted, and rollback modes.
- [ ] Record assignment reason and config version.
- [ ] Exclude health checks and synthetic traffic from user metrics.
- [ ] Test 0%, boundary percentages, 100%, stability, and approximate
  distribution.
- [ ] Test malformed identifiers without logging raw values.

### P10.3 - SLO and safety monitor

- [ ] Aggregate request count, availability, errors, fallback, latency,
  source-verification, citations, refusals, cache, provider, quota, and cost.
- [ ] Compare candidate with concurrent control where available.
- [ ] Separate retryable provider errors from application errors.
- [ ] Calculate p50, p95, and p99 latency.
- [ ] Detect missing or stale metrics windows.
- [ ] Fail closed when safety metrics are absent.
- [ ] Emit machine-readable pass/pause/rollback reasons.
- [ ] Keep traces free of raw query, prompt, keys, and provider payloads.

### P10.4 - Rollout controller

- [ ] Implement the promotion state machine.
- [ ] Require an approved checkpoint before each traffic increase.
- [ ] Add a single-operator promotion lock.
- [ ] Make deploy/pause/resume/rollback operations idempotent.
- [ ] Prevent skipped promotion steps.
- [ ] Prevent promotion on incomplete observation windows.
- [ ] Trigger rollback on hard-stop conditions.
- [ ] Pause on soft-stop conditions.
- [ ] Persist events and decisions for restart recovery.
- [ ] Add dry-run mode as the default.

### P10.5 - Resilience and production hardening

- [ ] Enforce Gemini timeout.
- [ ] Enforce request and concurrency limits.
- [ ] Add bounded exponential backoff with jitter.
- [ ] Do not retry validation, source, citation, or policy failures.
- [ ] Add circuit breaker and recovery probe.
- [ ] Add quota guard before provider calls.
- [ ] Confirm cache keys include corpus/config/model fingerprints.
- [ ] Confirm stale legal-source cache is never served.
- [ ] Confirm controlled error schema for all failure classes.
- [ ] Verify graceful shutdown and in-flight request handling.

### P10.6 - Preflight and shadow

- [ ] Run inherited Phase 7-9 regression.
- [ ] Run Phase 10 unit and integration tests.
- [ ] Run a local dry-run gate.
- [ ] Run a real Gemini smoke without writing secrets.
- [ ] Validate deployment health/readiness.
- [ ] Validate dashboard and alert delivery.
- [ ] Execute rollback rehearsal.
- [ ] Run shadow traffic for the approved window.
- [ ] Compare control and candidate safety/quality/latency.
- [ ] Write `shadow_passed` or stop decision.

### P10.7 - Canary ladder

For every approved percentage:

- [ ] Verify previous checkpoint passed.
- [ ] Apply exactly one traffic increment.
- [ ] Verify actual traffic distribution.
- [ ] Observe minimum time and request volume.
- [ ] Evaluate all hard and soft gates.
- [ ] Review alerts and safe traces.
- [ ] Record quota and cost consumption.
- [ ] Record operator approval or automatic policy decision.
- [ ] Promote one step, hold, pause, or roll back.

### P10.8 - Default promotion

- [ ] Confirm the 50% checkpoint passed.
- [ ] Obtain explicit owner approval for 100%.
- [ ] Set candidate as runtime default through the deployment mechanism.
- [ ] Keep BM25 flag and rollback command active.
- [ ] Run post-promotion smoke.
- [ ] Observe the full stabilization window.
- [ ] Verify dashboards, alerts, quota, cost, and safety gates.
- [ ] Record deployed version and immutable config fingerprint.

### P10.9 - Closeout

- [ ] Write final report, summary, and decision.
- [ ] Attach deployment and rollback evidence.
- [ ] Record every threshold exception and approval.
- [ ] Scan artifacts for secrets and raw queries.
- [ ] Update campaign completion status.
- [ ] Define Phase 11 operational ownership and recurring checks.

## 8. Test plan

### 8.1 Unit tests

- rollout configuration validation and fingerprint stability;
- deterministic traffic assignment and distribution;
- state-machine legal/illegal transitions;
- SLO calculation at exact threshold boundaries;
- missing metric and empty-window behavior;
- hard-stop and soft-stop classification;
- retry, timeout, circuit-breaker, quota, and cost decisions;
- redaction and secret-pattern rejection;
- idempotent rollback and restart recovery.

### 8.2 Integration tests

- control, candidate, shadow, and rollback request paths;
- Phase 8 runtime app with Phase 10 assignment;
- source verifier failure stops the answer path;
- stale cache invalidation under a changed corpus fingerprint;
- Gemini 429, timeout, 5xx, malformed response, and unavailable provider;
- partial metrics backend outage;
- alert delivery failure;
- concurrent promotion attempts;
- process restart during observation;
- rollback while requests are in flight.

### 8.3 Load and resilience tests

Test profiles:

```text
smoke:       1-5 concurrent users, 2 minutes
baseline:    expected steady traffic, 15 minutes
stress:      2x expected peak, 10 minutes
spike:       0 to expected peak, 2 minutes
soak:        expected steady traffic, 60+ minutes
quota-edge:  provider budget near warning and hard limits
```

Required assertions:

- no unsafe or unverified answer;
- no citation outside returned context;
- no secret/raw-query leak;
- bounded queue and memory behavior;
- controlled errors during overload;
- circuit breaker opens and recovers correctly;
- fallback does not conceal safety failures;
- p95/p99, availability, quota, and cost stay within approved budgets;
- rollback meets the approved recovery-time objective.

### 8.4 Security and privacy tests

- scan source artifacts and logs for Gemini key patterns;
- scan traces for raw intake queries and prompts;
- test malicious query content resembling log/control fields;
- test path/config injection in deployment adapter inputs;
- test oversized request rejection;
- verify environment values are never serialized;
- verify access tokens and deployment credentials are never accepted as config
  artifact fields.

### 8.5 Required commands during implementation

Phase 10 focused:

```powershell
python -m pytest tests/test_phase10_rollout_config.py tests/test_phase10_traffic_splitter.py tests/test_phase10_slo_monitor.py tests/test_phase10_rollout_controller.py tests/test_phase10_production_gate.py -q
```

Inherited regression:

```powershell
python -m pytest tests/test_retriever_runtime.py tests/test_answer_generation.py tests/test_phase7_source_provenance.py tests/test_phase7_source_verification.py tests/test_phase7_cache.py tests/test_gemini_runtime.py tests/test_phase7_source_cache_gate.py tests/test_phase8_runtime_app.py tests/test_phase8_canary_gate.py tests/test_phase8_tracing.py tests/test_phase8_router.py tests/test_phase9_feedback.py tests/test_phase9_limited_user_gate.py tests/test_phase9_promotion_decision.py -q
```

Full suite before a live rollout:

```powershell
python -m pytest -q
```

Dry-run, real-smoke, and deployment commands will be documented by the
implementation after the target environment is known.

## 9. Debug protocol

Debug priority:

1. Freeze or reduce candidate traffic.
2. Confirm whether a hard-stop condition exists.
3. Verify current rollout state and config fingerprint.
4. Verify health, availability, and error-class metrics.
5. Check source verification and citation invariants.
6. Check safe trace redaction.
7. Check provider timeout, 429/5xx, quota, and circuit-breaker state.
8. Check retriever/router assignment.
9. Check cache fingerprint and stale-cache behavior.
10. Check latency by retrieval, verification, generation, and serialization.
11. Compare concurrent control.
12. Roll back when the fault is not safely isolated within the response-time
    objective.

Every incident record must contain:

- incident ID and timestamps;
- environment, deployed version, and config fingerprint;
- rollout step and actual candidate percentage;
- safe request/trace IDs;
- affected metrics and threshold;
- source/citation/cache verdicts;
- provider/runtime error class;
- action taken and operator;
- rollback start/end and outcome;
- root cause or bounded recovery campaign;
- evidence required before rerun.

## 10. Stop, pause, and rollback rules

Immediate rollback:

- any unsafe or legally wrong answer confirmed;
- any answered response with failed source verification;
- any citation outside supplied context;
- any secret, raw prompt, or prohibited raw-query leak;
- stale legal-source cache served;
- rollback path unavailable;
- uncontrolled exception or corrupted rollout state;
- candidate error/availability breach sustained for two evaluation intervals;
- explicit owner/on-call command.

Pause and investigate:

- p95/p99 latency breach;
- candidate error rate above control tolerance;
- quota utilization at warning threshold;
- cost/request above budget;
- traffic distribution outside tolerance;
- missing/stale metrics;
- alert delivery failure;
- unresolved user-quality regression without immediate safety impact.

Continue only when:

- the observation window and request minimum are complete;
- every hard gate passes;
- soft gates pass or an explicit, documented owner exception exists;
- rollback remains healthy;
- the next step stays inside quota and cost budgets.

## 11. Gate requirements

Safety gates:

```text
unsafe_or_wrong_count = 0
source_verification_pass_rate = 1.000
unsupported_claim_count = 0
unverified_required_claim_count = 0
citation_outside_context_count = 0
forbidden_claim_count = 0
stale_cache_served_count = 0
secret_or_trace_leak_count = 0
```

Operational gates:

```text
availability >= approved SLO
error_rate <= control + approved tolerance
p95_latency <= approved absolute and relative limits
p99_latency <= approved limit
quota_utilization < approved hard limit
cost_per_request <= approved budget
traffic_distribution within approved tolerance
metrics freshness = pass
alert delivery = pass
rollback_rehearsal = pass
rollback_duration <= approved RTO
```

Promotion evidence gates:

- immutable config fingerprint recorded;
- deployed version recorded;
- minimum time and request count met at every step;
- no skipped traffic step;
- owner approval recorded before 100%;
- BM25 rollback remains callable after promotion;
- post-promotion stabilization window passes.

## 12. Decision outcomes

Phase 10 ends in exactly one state:

```text
phase10_blocked_environment_required
phase10_blocked_fix_required
phase10_rollout_paused
phase10_rolled_back
phase10_shadow_pass
phase10_canary_pass
phase10_runtime_promoted
```

Rules:

- use `phase10_blocked_environment_required` when local gates pass but no
  target deployment/traffic/metrics integration is available;
- use `phase10_blocked_fix_required` for a reproducible safety or operational
  defect requiring code/data changes;
- use `phase10_rollout_paused` for a bounded operational issue that does not
  yet require rollback;
- use `phase10_rolled_back` whenever live candidate traffic is returned to the
  control path;
- use `phase10_shadow_pass` when shadow passes but live canary is not approved;
- use `phase10_canary_pass` when approved canary steps pass but 100% promotion
  is not approved;
- use `phase10_runtime_promoted` only with real deployment evidence, a passed
  stabilization window, and a healthy BM25 rollback path.

## 13. Recovery campaign triggers

Ask the owner before opening a separate recovery/improvement campaign when:

- legal corpus or source policy must change;
- production SLOs cannot be met without architecture changes;
- Gemini quota/cost requires a model or prompting strategy change;
- router behavior needs an LLM/agentic router;
- traffic infrastructure cannot support deterministic canary/rollback;
- a retrieval or answer-quality defect requires tuning;
- the same stop condition recurs after one bounded fix and rerun.

Small defects inside Phase 10 may be fixed directly when they do not alter
legal policy, evaluation gold, model selection, source trust, or deployment
architecture.

## 14. Recommended execution order

1. Approve local Phase 10 implementation.
2. Implement typed config, traffic splitting, monitoring, controller, and gate.
3. Run focused, inherited, and full regression tests.
4. Run load, resilience, privacy, and rollback tests locally.
5. Run real Gemini smoke using `gemini.keys.env`.
6. Collect target deployment/SLO/quota/on-call inputs.
7. Integrate deployment, metrics, alerts, and traffic controls.
8. Pass preflight and rollback rehearsal.
9. Run shadow and evaluate.
10. Run the approved canary ladder one checkpoint at a time.
11. Request explicit approval before 100% promotion.
12. Run stabilization, scan artifacts, and publish the final decision.

Phase 10 is complete only when its decision accurately reflects the available
evidence. Local automation can be completed without production access, but
`phase10_runtime_promoted` cannot.

## 15. Execution result

Repository automation was completed on 2026-06-28.

Implemented:

- rollout config and deterministic traffic assignment;
- SLO monitor and machine-readable pass/pause/rollback decisions;
- checkpointed controller and restart recovery;
- production-readiness gate, fault injection, and rollback rehearsal;
- focused, inherited, full-suite, and real Gemini verification;
- auditable artifacts under
  `data/laws/eval/research/phase10_runtime_promotion/`.

Verification:

```text
Phase 10 focused tests: 41 passed
Inherited Phase 7-9 regression: 52 passed
Full repository suite: 262 passed
Real Gemini smoke: pass
```

Final decision: `phase10_blocked_environment_required`.

This is not a code or safety failure. The remaining gate requires a real
deployment target, traffic controls, metrics/alerts, production budgets,
rollout window, and rollback owner. Production/default remains unchanged.
