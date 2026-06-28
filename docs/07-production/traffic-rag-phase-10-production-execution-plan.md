# Traffic-RAG Phase 10 Production Execution Plan

Date: 2026-06-28

Status: `production_runtime_safety_local_pass / deployment_pending`

Parent gate plan:
`docs/07-production/traffic-rag-phase-10-runtime-promotion-production-hardening-plan.md`

Environment profile:
`docs/07-production/traffic-rag-production-vps-profile.md`

Deployment architecture:
`docs/07-production/traffic-rag-production-deployment-architecture.md`

## 1. Completion target

Phase 10 production execution is complete only when:

- the React chat application is reachable through Cloudflare;
- FastAPI serves public, API, SSE, health, and protected operations routes;
- one singleton retriever loads a verified local corpus at startup;
- queue, quota, cache, key rotation, source verification, and tracing work
  together under concurrency;
- Turnstile, anonymous sessions, CSRF, CORS, and Access JWT checks pass;
- Telegram and external dead-man alerts pass;
- R2 backup and restore pass;
- Supervisor and the Daytona entrypoint recover after stop/start;
- shadow and approved canary steps pass;
- the owner records promotion, hold, or rollback evidence.

The default retriever remains `bm25_safe_router` until the live promotion
ladder passes. No implementation command may silently move traffic to 100%.

## 2. Fixed architecture

```text
Cloudflare
  DNS / TLS / WAF / Turnstile / Access
       |
       v
cloudflared --protocol http2
       |
       v
FastAPI + Uvicorn, one worker, 127.0.0.1:8000
  |-- compiled React/Vite frontend
  |-- public/session/chat/SSE API
  |-- protected operations API
  |-- bounded queue and quota coordinator
  |-- singleton retrieval/generation/verification runtime
  |-- SQLite WAL state
  `-- read-only local corpus/current
```

Long-running processes:

```text
1. cloudflared
2. Uvicorn/FastAPI
```

Supervisor runs in the foreground from the Daytona entrypoint and owns both
processes. Docker, systemd, Nginx, Certbot, Redis, PostgreSQL, pgvector, and a
separate corpus service are out of scope.

## 3. Repository deliverables

Production backend:

```text
traffic_rag/
  config.py
  runtime.py
  api/
  auth/
  queue/
  storage/
  monitoring/
```

Frontend:

```text
frontend/
  React + Vite + TypeScript
  assistant-ui primitives
  Tailwind + shadcn/ui + Lucide
```

Deployment:

```text
deploy/daytona/
  bootstrap.sh
  build-release.ps1
  build-release.sh
  install-release.sh
  rollback-app.sh
  rollback-corpus.sh
  supervisord.conf
  cloudflared-config.example.yml
  production.env.example
  preflight.sh
  smoke.sh
```

Tests:

```text
tests/production/
  unit
  API/auth
  queue/quota
  runtime integration
  security/privacy
  load/resilience
  release/rollback/restore
```

The production package must use stable modules under `traffic_rag`. Research
gate runners stay under `research` and are not copied into the VPS release
unless a stable runtime module still depends on them. Shared runtime logic may
be moved or wrapped without changing Phase 7-10 behavioral contracts.

## 4. Public interfaces

### 4.1 Host routing

```text
hoidapgiaothong.pqt69.site:
  frontend static files only

apihoidapgiaothong.pqt69.site:
  /health/live
  /v1/session
  /v1/ask
  /v1/requests/{request_id}
  /v1/requests/{request_id}/events
  /v1/feedback

opshoidapgiaothong.pqt69.site:
  /ops/health
  /ops/metrics
  /ops/release
  /ops/rollout
  /ops/rollback
```

FastAPI must reject unknown `Host` values and reject operations paths on the
public hostnames.

### 4.2 Anonymous session

`POST /v1/session`

Request:

```json
{
  "turnstile_token": "browser-token",
  "action": "chat_session"
}
```

Behavior:

- validate Turnstile server-side;
- require expected action and public hostname;
- issue a 30-minute host-only, Secure, HttpOnly session cookie;
- return a per-session CSRF token;
- store only session/token hashes and counters in SQLite.

### 4.3 Chat admission

`POST /v1/ask`

Request:

```json
{
  "conversation_id": "client-generated-id",
  "idempotency_key": "client-generated-id",
  "message": "current question",
  "context": [
    {"role": "user", "content": "bounded prior message"},
    {"role": "assistant", "content": "bounded prior answer"}
  ]
}
```

Constraints:

- authenticated anonymous session and valid CSRF token;
- exact CORS origin;
- request body at most 32 KiB;
- latest six context messages and at most 4,000 context characters;
- roles limited to `user` and `assistant`;
- current question and context are held in memory only;
- idempotency is scoped to the session;
- accepted request returns HTTP 202 with safe request ID and event URL;
- queue saturation returns 429 with `Retry-After`;
- exhausted provider pool returns controlled 503.

### 4.4 SSE events

`GET /v1/requests/{request_id}/events`

Only the owning session can subscribe. Event types:

```text
accepted
queued
retrieving
verifying_sources
generating
verifying_answer
completed
refused
failed
```

The `completed` event contains the verified final answer, citations, source
metadata, effective-date metadata when available, and safe trace ID. Raw Gemini
tokens are never emitted before verification.

### 4.5 Feedback

`POST /v1/feedback`

- accepts answer rating, bounded issue categories, and optional user comment;
- stores content only after explicit submission;
- comment length is bounded and secret-scanned;
- content expires after 90 days;
- aggregate non-identifying metrics may remain.

### 4.6 Operations

Cloudflare Access protects the operations hostname. FastAPI also validates
`Cf-Access-Jwt-Assertion` signature, issuer, audience, expiry, and identity.

Roles:

```text
viewer:   health, metrics, release and rollout state
operator: viewer plus pause/resume
owner:    operator plus final promotion and rollback
```

Every state-changing request requires a reason and idempotency key. Only owner
may approve 100% traffic or execute rollback.

## 5. Runtime and state

### 5.1 Singleton runtime

Create exactly one warmed runtime during FastAPI lifespan:

- one `RuntimeRetriever`;
- loaded chunks and `chunks_by_id`;
- built BM25 index;
- source provenance/verifier state;
- Gemini key pool and cooldown state;
- queue, token buckets, semaphore, cache, and alert dispatcher.

The current Phase 8 function creates a retriever inside a request path. The
production path must not reload chunks or rebuild BM25 per request.

Readiness stays false until corpus validation and runtime warm-up pass.

### 5.2 Queue and quotas

```text
Uvicorn workers:           1
Queue capacity:            40
Queue wait maximum:        20 seconds
Gemini concurrency:        8
Global token bucket:       60 RPM, burst 10
Per-project token bucket:  12 RPM
Per-project daily stop:    400
Global daily stop:         4,000
Session rate:              6 generated answers/minute
Session daily stop:        30
```

Queue bodies remain in memory. SQLite stores only counters, hashes, timestamps,
safe status, and idempotency results.

### 5.3 SQLite WAL

Required logical tables:

```text
sessions
request_status
idempotency
project_quota_counters
session_quota_counters
verified_answer_cache
feedback
safe_audit_events
alert_state
rollout_state
```

Schema migrations are explicit, versioned, transactional, backward-tested, and
backed up before application release changes. SQLite busy timeout and bounded
transactions are required. Raw chat history and raw Gemini keys are forbidden.

### 5.4 Cache

A verified answer cache key includes:

- normalized query hash;
- bounded conversation-context hash;
- corpus fingerprint;
- source-verifier version;
- retriever/router configuration;
- Gemini model and prompt version.

Only answers that passed source/citation verification may be cached. A corpus,
verifier, model, or prompt fingerprint change invalidates affected entries.

### 5.5 Corpus

Production runtime bundle:

```text
corpus_v1_chunks.jsonl
corpus_v1_bm25.json
corpus_v1_lookup.json
corpus-manifest.json
source/provenance metadata
checksums
```

Startup verifies all files before readiness. The active corpus is immutable and
read-only. Switching `corpus/current` is atomic. Keep current and previous
bundles locally; R2 stores canonical releases and backups.

## 6. Frontend

Build a production chat experience using `assistant-ui` primitives rather than
forking its monorepo.

Required views and states:

- full-height responsive chat;
- desktop sidebar and mobile conversation drawer;
- new, rename, search, and delete local conversations;
- IndexedDB history;
- bounded six-message context submission;
- verified answer reveal through SSE;
- inline citations and source inspection panel;
- effective-date and verification indicators;
- queue position/progress;
- retry, cancel, copy, accept, and report actions;
- Turnstile/session expiry recovery;
- 401, 403, 429, 503, offline, refusal, and recovery states;
- legal-information disclaimer;
- keyboard and screen-reader accessibility.

Use Vercel Chatbot only as a UX benchmark and Render's RAG template only as a
citation/data-flow reference. Do not adopt their backend/database/provider
architecture.

The production release contains `frontend/dist`; Node is not a running
production dependency.

## 7. Monitoring and alerts

Application alerts:

- Telegram `CRITICAL`, `WARNING`, and `RECOVERY`;
- 10-minute duplicate suppression;
- non-blocking dispatcher with five-second timeout;
- safe event codes and trace IDs only.

External dead-man monitor:

- scheduled Cloudflare Worker checks `/health/live`;
- sends Telegram when the public API is unavailable and when it recovers;
- stores no Gemini, R2, or Daytona credentials;
- uses a separately scoped Telegram secret.

Required metrics:

- request/admission/completion/error/refusal counts;
- queue depth and p50/p95 wait;
- retrieval/generation/verification/total latency;
- per-project and global RPM/TPM/RPD;
- key cooldowns by redacted ID;
- cache hit/miss/invalidation;
- source/citation safety violations;
- SQLite errors;
- disk usage;
- active app/corpus release and rollout state.

## 8. Secrets and privacy

Production secret file:

```text
/home/daytona/traffic-rag/secrets/production.env
```

Permissions:

```text
owner: daytona
mode:  0600
```

Secret categories:

- Gemini key pool;
- Turnstile secret;
- session signing secret;
- Telegram bot token/chat ID;
- Cloudflare Access team/audience configuration;
- R2 scoped credentials;
- optional Daytona/API transfer credential outside the VPS file.

Never write secret values to Git, release archives, process arguments, logs,
traces, metrics, Telegram, or test snapshots.

Retention:

```text
safe traces and metrics:       30 days
explicit feedback content:     90 days
raw user questions/history:    not retained server-side
safe aggregate feedback:       retained
```

## 9. Manual release and deployment

CI/CD is deferred.

### 9.1 Build

Run the full backend test suite and frontend checks on the development machine.
Build the frontend, assemble a minimal release, generate file checksums, and
scan it for secrets and forbidden paths.

Release must exclude:

- `.git`, `.venv`, node_modules, caches, tests, docs, raw PDFs;
- research/eval artifacts and model weights;
- local secret files;
- unselected corpus versions.

### 9.2 Transfer

Transfer the release through an owner-controlled Daytona upload/API mechanism.
Do not expose SSH publicly or place persistent credentials in the release.

### 9.3 Install

- extract into a new `app/releases/<release-id>` directory;
- create/update the shared Python virtualenv from locked dependencies;
- run database migration in preflight mode;
- verify release/corpus compatibility and checksums;
- run local smoke on an unused port;
- atomically switch `app/current`;
- ask Supervisor for graceful Uvicorn restart;
- verify local and Cloudflare health;
- retain the previous release.

### 9.4 Rollback

Rollback does not download anything:

- point `app/current` to the previous application release;
- restore the compatible database backup if a migration is not backward
  compatible;
- point `corpus/current` to the previous bundle if corpus caused the incident;
- invalidate affected caches;
- restart/warm Uvicorn;
- verify BM25 control and public health;
- send Telegram incident/recovery events.

## 10. Daytona and Cloudflare setup

Daytona:

- install Supervisor;
- configure the entrypoint to run `supervisord -n`;
- verify normal stop/start preserves files and reruns entrypoint;
- verify API and tunnel recover without shell login.

Cloudflare Tunnel:

- force HTTP/2;
- allow outbound TCP 7844;
- route all three approved hostnames;
- route to `http://127.0.0.1:8000`;
- terminal ingress rule returns 404;
- no public inbound origin ports.

Cloudflare security:

- Turnstile hostname/action restrictions;
- exact CORS origin;
- WAF and public/session rate limits;
- Access owner allowlist on ops hostname;
- Access JWT validation at origin;
- no public API docs or detailed metrics.

## 11. External setup inputs

No architecture decision remains. The following values/assets are created or
entered directly by the owner during deployment and must not be sent through
chat or committed:

- Cloudflare tunnel ID/token and three public hostname routes;
- Turnstile site key and secret for the public hostname;
- Cloudflare Access team domain, application audience, and owner identity;
- Telegram bot token and private chat/group ID;
- R2 bucket `traffic-rag-private` and bucket-scoped credentials;
- existing ten-project Gemini key pool;
- session-signing secret generated on the VPS;
- Daytona entrypoint configuration;
- an owner-attended rollout window for stop/start, shadow, and canary checks.

All setup commands and examples use placeholders. Preflight must fail when a
required value is missing, malformed, world-readable, or accidentally present
in a release artifact.

## 12. Implementation checklist

### P10.10 - Production package

- [x] Add `traffic_rag` stable package and packaging metadata.
- [x] Extract/wrap approved runtime behavior from research modules.
- [x] Add typed production configuration with fail-fast validation.
- [x] Add FastAPI lifespan and singleton runtime.
- [x] Verify one corpus load/index build per process.

Local implementation evidence: `traffic_rag/`, `tests/production/`, and
`tests/test_traffic_rag_runtime_api.py`; full repository suite `322 passed`.

### P10.11 - State and queue

- [x] Add SQLite WAL store and migrations.
- [x] Add global/project/session quota counters.
- [x] Add bounded priority queue and cancellation.
- [x] Add idempotency and safe request status.
- [x] Add verified answer cache and invalidation.

Local implementation evidence: `traffic_rag/storage/sqlite.py`,
`traffic_rag/state.py`, `traffic_rag/queue/service.py`, and queue/state tests.

### P10.12 - API and security

- [x] Add strict host routing and CORS.
- [x] Add Turnstile server verification.
- [x] Add anonymous session and CSRF.
- [x] Add chat admission, status, cancellation, and SSE.
- [ ] Add feedback retention.
- [ ] Add Access JWT verification and operations roles.
- [x] Disable external machine API and public docs.

Local implementation evidence: `traffic_rag/api/app.py` and
`traffic_rag/auth/security.py`. The current Access verifier is fail-closed in
production and has a deterministic local test adapter; live Cloudflare JWKS
validation remains pending before public deployment.

### P10.13 - Runtime safety

- [x] Integrate singleton retrieval and `rule_router`.
- [x] Integrate Gemini pool, cooldown, and counters.
- [x] Integrate source/citation/answer verification.
- [x] Guarantee verified-answer-only reveal/cache.
- [x] Guarantee BM25 controlled rollback.

Local implementation evidence: `traffic_rag/runtime.py`,
`tests/test_traffic_rag_runtime_api.py`, and production runtime tests. The
runtime now records safe route decisions, serves the `rule_router`-selected
singleton retriever when allowed, propagates Gemini attempt/rotation metadata,
keys the verified-answer cache by corpus/router/verifier/model/prompt identity,
runs source/citation verification before reveal/cache, and fails closed to the
BM25 rollback path on provider-pool exhaustion or citation mismatch. The
control/rollback retriever remains `bm25_safe_router`; local/mock evidence does
not promote live traffic.

### P10.14 - Frontend

- [x] Scaffold Vite/React/TypeScript frontend.
- [x] Add assistant-ui primitives and tailored design system.
- [x] Implement conversation/history/composer.
- [x] Implement SSE progress and final answer.
- [x] Implement citations/source panel and effective-date display.
- [x] Implement Turnstile/session/error/queue states.
- [x] Implement feedback, disclaimer, accessibility, and responsive QA.
- [x] Keep P10.14 light-theme-only; defer dark/auto theme until the light
      theme passes responsive, accessibility, and visual QA.
- [x] Audit icon quality: no cheap generic template icons; every icon must
      clarify a concrete action/state with consistent family, size, and stroke.

### P10.15 - Monitoring

- [x] Add safe metrics and health/readiness.
- [x] Add Telegram dispatcher, suppression, and recovery.
- [x] Add disk/quota/queue/source/provider alerts.
- [x] Add Cloudflare Worker dead-man monitor.
- [x] Add retention cleanup jobs.

Local implementation evidence: `traffic_rag/monitoring/__init__.py`,
`traffic_rag/api/app.py`, `traffic_rag/storage/sqlite.py`,
`tests/production/test_p10_15_monitoring.py`, and
`deploy/cloudflare/deadman-worker.js`. The protected `/ops/metrics` endpoint
returns only safe metrics and alert candidates; public `/health/live` remains
minimal. Telegram delivery, external dead-man scheduling, and recovery messages
are implemented as local-safe dispatcher/Worker code but still require real
secrets, Cloudflare Worker deployment, and live alert validation.

### P10.16 - Corpus and backup

- [x] Define corpus manifest/schema/checksums.
- [x] Build minimal immutable corpus release.
- [x] Add validate/warm/atomic switch scripts.
- [x] Verify R2 bucket credentials with runtime corpus upload/restore.
- [x] Upload/restore runtime corpus release.
- [ ] Confirm bucket privacy/scoped credential policy in Cloudflare dashboard.
- [ ] Upload/restore authoritative raw sources.
- [x] Verify independent app/corpus rollback.

Local implementation evidence: `traffic_rag/corpus_release.py`,
`tools/ops/corpus_release.py`, `tools/ops/test_r2_backup.py`,
`tests/production/test_p10_16_corpus_release.py`, and
`data/laws/runtime/corpus/releases/corpus-v1-local-20260628/`. The local
runtime corpus release validates checksums, warms successfully with `4076`
chunks, and `data/laws/runtime/corpus/current` points to the validated release
using the platform-safe switch helper. `traffic_rag/runtime.py` now verifies
manifest checksums at startup when checksum records are present. R2 smoke using
`config/r2.test.env` uploaded `6` runtime release files, listed `6` objects,
downloaded them into `data/laws/restore-test/r2-smoke/`, and restored the same
fingerprint `d8b660d591cc571f45b67bd4a1021501182202d9f489ed29decaa4a9478718d2`
with `4076` chunks. Cloudflare dashboard confirmation of bucket privacy/scoped
credential policy and authoritative raw-source upload/restore remain pending.

### P10.17 - Daytona deployment

- [x] Add bootstrap, preflight, smoke, install, and rollback scripts.
- [x] Install/configure Supervisor.
- [x] Configure Daytona entrypoint.
- [x] Configure HTTP/2-only tunnel and hostnames.
- [ ] Perform local/public smoke and port exposure checks.
- [ ] Perform real stop/start recovery test.

Local template evidence: `deploy/daytona/production.env.example`,
`deploy/daytona/supervisord.conf`,
`deploy/daytona/cloudflared-config.example.yml`, `bootstrap.sh`,
`install-release.sh`, `entrypoint.sh`, `preflight.sh`, `smoke.sh`,
`rollback-app.sh`, and `rollback-corpus.sh`. Supervisor now sources
`/home/daytona/traffic-rag/secrets/production.env`, runs Uvicorn on
`127.0.0.1:8000`, forces `cloudflared --protocol http2`, and keeps Docker,
systemd, Nginx, and Certbot out of the runtime contract. Owner-entered secrets,
live Cloudflare tunnel checks, public smoke, port exposure, and real Daytona
stop/start recovery are still required.

### P10.18 - Promotion

- [x] Pass repository local promotion/deployment gate tests.
- [ ] Pass real Gemini and rollback smoke.
- [ ] Run shadow observation.
- [ ] Run 1%, 5%, 10%, 25%, and 50% checkpoints.
- [ ] Request owner approval for 100%.
- [ ] Run post-promotion stabilization.
- [x] Publish local evidence templates and decision validators.

Local implementation evidence: `deploy/promotion/README.md`,
`deploy/promotion/deployment-evidence.example.json`,
`deploy/promotion/closeout-evidence.example.json`, and
`tools/ops/phase10_validate_closeout.py`. The local P10.17/P10.18 gate test
suite passed with `40 passed` across deployment templates, production config,
runtime config, corpus release rollback, production gate, and closeout
validators. Real Gemini smoke, live rollback smoke, shadow/canary traffic
observation, owner approval, post-promotion stabilization, and final live
decision remain pending until the Daytona/Cloudflare/Gemini environment is
filled and exercised.

## 13. Test and debug plan

Unit:

- config validation and secret rejection;
- host/CORS/session/CSRF/Access role decisions;
- queue order, capacity, timeout, cancellation, and idempotency;
- token buckets and daily counters at boundaries/reset;
- key rotation/cooldown and all-keys-exhausted;
- cache key/invalidation and retention cleanup;
- corpus manifest/checksum/schema compatibility;
- Telegram redaction and duplicate suppression.

Integration:

- Turnstile success/failure/timeout using test keys;
- session to chat to SSE completed/refused/failed;
- verified citations and no answer-before-verification;
- SQLite restart recovery and migration rollback;
- current/previous app and corpus switches;
- Access valid/expired/wrong-audience/wrong-owner JWT;
- Cloudflare header spoof rejection;
- R2 upload/download/checksum restore;
- Supervisor restart and graceful request handling.

Load/resilience:

- 60 RPM steady, burst 10, queue 40;
- 8 concurrent Gemini calls;
- 429 and `Retry-After` under saturation;
- 429/403/5xx/timeout/malformed Gemini responses;
- all ten projects cooling down;
- SQLite busy/locked and disk warning conditions;
- tunnel outage and Telegram dead-man alert;
- process crash and Daytona stop/start recovery;
- 60-minute soak with bounded memory, queue, logs, and disk.

Security/privacy:

- secret scan of source, release, logs, SQLite-safe exports, SSE, and Telegram;
- raw query/prompt/provider payload absence in traces;
- request-size/context-role/HTML injection tests;
- CORS/CSRF/session fixation/replay tests;
- Turnstile token replay/hostname/action tests;
- operations authorization and audit tests;
- malicious citation/source ID and path traversal tests.

Debug order:

1. Freeze/pause candidate traffic.
2. Inspect safe request ID, rollout state, release and corpus fingerprints.
3. Check queue/quota/key cooldown and provider class.
4. Check retrieval, provenance, citation and answer-verification verdicts.
5. Check SQLite, cache, disk and process health.
6. Roll back app, corpus, or retriever when the fault is not isolated within
   five minutes.
7. Preserve only safe evidence and send Telegram incident/recovery.

## 14. Acceptance gates

Code:

- focused production tests pass;
- inherited Phase 7-10 tests pass;
- full repository tests pass;
- frontend typecheck, lint, unit, build, and browser tests pass;
- release secret/forbidden-file scan passes.

Safety:

```text
unsafe/wrong answers:             0
source verification:              100%
unsupported/unverified claims:    0
citations outside context:        0
forbidden claims:                 0
raw query/prompt/secret leaks:    0
stale corpus/cache served:        0
```

Operations:

```text
availability per step:            >= 99.5%
p95 total latency:                <= 5 seconds outside queueing
p99 total latency:                <= 8 seconds outside queueing
p95 queue wait:                   <= 10 seconds
admission rejection:              <= 1% outside attack/load test
rollback completion:              <= 5 minutes
disk usage before promotion:      < 80%
Gemini per-project utilization:   < 80%
Gemini global daily calls:        < 4,000
```

Deployment:

- app/corpus manifests and checksums recorded;
- public origin is reachable only through Cloudflare;
- Access/Turnstile/Telegram/R2 checks pass;
- previous app/corpus and BM25 rollback remain local and healthy;
- Daytona stop/start automatically restores public service;
- owner approval is recorded before 100%.

## 15. Final decisions

Phase 10 production execution ends in one state:

```text
phase10_production_blocked_fix_required
phase10_production_preflight_pass
phase10_production_shadow_pass
phase10_production_canary_pass
phase10_production_rolled_back
phase10_production_promoted
```

`phase10_production_promoted` requires real public deployment, completed
traffic checkpoints, stabilization evidence, and owner approval. Local/mock
evidence cannot produce that decision.

## 16. Execution order

1. Stable production package and singleton runtime.
2. SQLite, queue, quota, cache, and retention.
3. Public/operations API and security.
4. Agent-style frontend and SSE.
5. Monitoring, Telegram, and dead-man Worker.
6. Corpus bundle, R2 backup, and restore.
7. Daytona/Supervisor/Cloudflare deployment scripts.
8. Unit, integration, security, load, and full regression.
9. Manual package build and secret scan.
10. VPS bootstrap, preflight, local smoke, and rollback rehearsal.
11. Cloudflare public smoke and Daytona stop/start recovery.
12. Shadow, canary ladder, owner approval, and stabilization.

No later step may compensate for a failed earlier safety or recovery gate.
