# Traffic-RAG Production VPS Profile

Date confirmed: 2026-06-28

Status: `selected / direct_python / daytona_entrypoint / cloudflare_http2`

This document is the default infrastructure profile for future production
deployment advice and Phase 10 deployment work.

Deployment component map:
`docs/07-production/traffic-rag-production-deployment-architecture.md`

## Owner-approved production defaults

Approved on 2026-06-28:

- return no raw Gemini token stream;
- complete source/citation/answer verification before revealing an answer;
- SSE may progressively reveal only the already verified final answer;
- create Cloudflare Turnstile for the public application;
- protect the operations hostname with Cloudflare Access;
- the owner identity is the only identity allowed to approve 100% promotion
  and rollback;
- Telegram bot/private group is the selected alert destination; credentials
  are configured directly on the VPS;
- use the private R2 bucket `traffic-rag-private`;
- keep an additional copy of authoritative legal PDFs outside the VPS/R2;
- install Supervisor and run it through the Daytona entrypoint;
- perform one real Daytona stop/start recovery test;
- do not retain raw user questions by default;
- retain safe hashes, metrics, and traces for 30 days;
- store content only when a user explicitly submits feedback;
- display a legal-information disclaimer and require comparison with official
  legal sources;
- show source and effective-date metadata when available;
- automatic rollback returns to `bm25_safe_router`;
- `rule_router` is the selected deterministic router based on the passed Phase
  9 promotion evidence;
- only the owner can approve the final 100% traffic step.

These are implementation requirements, not optional recommendations.

Additional owner decisions:

- accept single-Daytona-sandbox availability for the initial MVP; no HA;
- use an external Cloudflare Worker scheduled health check to notify the
  Telegram destination when the VPS/tunnel is unreachable;
- Gemini paid-spend budget is zero; do not enable billing or automatically
  upgrade to a paid tier;
- retain explicitly submitted feedback content for 90 days, then delete the
  content and retain only non-identifying aggregate metrics;
- CI/CD is deferred; initial production deployment is manual and follows the
  documented preflight, smoke, promotion, and rollback checklist.

## Confirmed resources

```text
User:             daytona
Operating system: Debian 13 (Trixie)
Interactive shell: zsh
CPU:              4 vCPU
Memory:           8 GiB
Application disk: 10 GiB overlay
Disk expansion:   unavailable
Tunnel transport: HTTP/2 only
```

Observed application filesystem:

```text
Filesystem      Size  Used Avail Use% Mounted on
overlay          10G   38M   10G   1%
```

The base system storage is not counted against this 10 GiB overlay. The
application therefore starts with almost the full 10 GiB available.

## Verified host capabilities

```text
sudo:              available without a password
root via sudo:     verified
root filesystem:   writable through sudo
apt / apt-get:     available
node / npm:        available
python / pip:      available
git / curl / wget: available
make / gcc / g++:  available
docker command:    installed
Docker Compose:    v5.0.2 installed
Docker daemon:     unavailable (no Docker socket)
systemd:           unavailable by sandbox design
Cloudflare Tunnel: tested successfully with HTTP/2
```

The verified sudo checks returned `root`, UID/GID `0`, and successfully created
and removed a temporary file under `/`.

Docker cannot be used for application deployment in the current sandbox. The
CLI and Compose plugin are installed, but both the unprivileged and sudo
daemon checks fail because `/var/run/docker.sock` does not exist.

Daytona lifecycle behavior:

- PID 1 is `/usr/local/bin/daytona sleep infinity`;
- no init system starts SysV services automatically;
- Daytona provides an entrypoint session for the configured startup command;
- normal stop/start preserves the sandbox filesystem but clears process memory;
- deletion/recreation must not be treated as persistence without a snapshot,
  volume, or external backup.

Still to verify:

- a marker file survives one real Daytona stop/start cycle;
- the configured entrypoint runs again after start;
- the external Cloudflare hostname recovers automatically after start.

## Deployment defaults

- Run the production API directly in a dedicated Python 3.11 virtual
  environment.
- Use Cloudflare Tunnel as the public ingress and TLS edge.
- Configure the Daytona entrypoint to run Supervisor in the foreground.
- Let Supervisor manage the API and `cloudflared`; do not use SysV `service`,
  `nohup`, shell startup files, or systemd.
- Force `cloudflared` protocol to `http2`; QUIC/UDP is unavailable in the VPS
  sandbox.
- Bind the application only on `127.0.0.1:8000`.
- Route the public API hostname through the tunnel to
  `http://127.0.0.1:8000`.
- Do not install Nginx or Certbot for the initial deployment.
- Keep `bm25_safe_router` as the rollback retriever.
- Keep `routed_intent_rerank` feature-flagged for canary promotion.
- Use Gemini through a permission-restricted environment file; never include
  the key in repository artifacts, logs, shell history, or process arguments.
- Deploy only runtime code and the required corpus/index.
- Exclude raw PDFs, research artifacts, test caches, `.git`, and local model
  weights from the production release.
- Do not run Prometheus or Grafana on this VPS.
- Use external uptime/error monitoring and bounded local logs.

## Confirmed production stack

```text
Public application:     hoidapgiaothong.pqt69.site
Public API:             apihoidapgiaothong.pqt69.site
Protected operations:  opshoidapgiaothong.pqt69.site
Public DNS/TLS/WAF:    Cloudflare
Ingress:               Cloudflare Tunnel (cloudflared)
Startup mechanism:     Daytona entrypoint session
Process supervisor:    supervisord in foreground
Application API:       FastAPI
Application server:    Uvicorn
Runtime isolation:     Python virtualenv
Container runtime:     unavailable; do not use Docker
Origin bind:           127.0.0.1:8000
Application language:  Python 3.11
Retrieval control:     bm25_safe_router
Retrieval candidate:   routed_intent_rerank
Answer provider:       Gemini API
Gemini model:          Gemini 3.1 Flash Lite
Metrics/uptime:        external service
Alert channel:         Telegram bot (outbound notifications only)
Error reporting:       local structured events + Telegram summaries
```

Nginx remains an optional future component only if multiple local applications
or origin-side routing rules make it necessary.

## Cloudflare Tunnel policy

- Route `hoidapgiaothong.pqt69.site` to the user-facing application.
- Route `apihoidapgiaothong.pqt69.site` to the public API.
- Route `opshoidapgiaothong.pqt69.site` only through Cloudflare Access.
- Do not expose application ports on the public interface.
- Allow `cloudflared` outbound connectivity on TCP port `7844`.
- Start the connector with `--protocol http2` or the equivalent managed-tunnel
  configuration.
- Do not use `auto` or `quic` protocol selection in this sandbox.
- Do not require outbound UDP port `7844`.
- Configure a terminal catch-all ingress rule returning HTTP 404.
- Apply Cloudflare WAF and rate limits to the public API hostname.
- Protect admin, health-detail, metrics, rollout, and rollback endpoints with
  Cloudflare Access or keep them unexposed.
- Trust `CF-Connecting-IP` only when the request arrived through the local
  `cloudflared` path.
- Preserve `CF-Ray` as a safe correlation field.
- Run `cloudflared` with automatic restart and verify tunnel health externally.
- Store the tunnel token/credentials outside release files and repository
  artifacts.

## Disk budget

Recommended budget inside the 10 GiB overlay:

```text
Python environment and runtime: <= 2.0 GiB
Runtime corpus/index:           <= 1.0 GiB
Current and rollback releases:  <= 1.5 GiB
Logs, cache, and temporary data: <= 1.0 GiB
Mandatory free reserve:         >= 3.0 GiB
```

Operational limits:

- warning at 70% disk usage;
- stop promotion at 80% disk usage;
- emergency cleanup or rollback at 90%;
- retain at most the active release and one rollback source release;
- rotate each application log at 10 MiB with three retained files;
- clear pip/apt/build caches after installation.

## Capacity posture

This VPS is suitable for an initial small production deployment using BM25
retrieval and the external Gemini API. It does not require a GPU.

Initial runtime defaults:

```text
API workers:            1
Maximum app concurrency: 8 Gemini calls
Request timeout:        30 seconds end-to-end
Gemini timeout:         10 seconds
Maximum request body:   32 KiB
Cloudflare rate limit:  30 requests/minute/client
Swap:                   disabled or at most 512 MiB
```

These values must be adjusted using measured latency, memory, Gemini quota,
and real traffic rather than increased speculatively.

## Gemini quota budget

Confirmed quota for the current Gemini API allocation:

```text
Configured API keys:        10
Distinct quota projects:    10
Distinct Google accounts:   10
Requests per minute (RPM): 15
Tokens per minute (TPM):   250,000
Requests per day (RPD):    500
```

Each key was confirmed by the owner to belong to a separate Google account and
separate Google Cloud project.

Aggregate provider capacity:

```text
Requests per minute (RPM): 150
Tokens per minute (TPM):   2,500,000
Requests per day (RPD):    5,000
```

Per-project guardrails:

```text
Warning RPM:              10
Hard application RPM:     12
Warning TPM:              175,000
Hard application TPM:     200,000
Warning daily requests:   350
Stop candidate at:        400
Reserved daily requests:  100
```

Initial global application guardrails:

```text
Global RPM at launch:      60
Global TPM at launch:      1,000,000
Warning daily requests:    3,500
Stop generation at:        4,000
Total daily reserve:       1,000
```

Rules:

- allow at most one Gemini generation call per user answer;
- do not call Gemini for health checks, metrics, static pages, validation
  failures, or deterministic refusals;
- serve verified answer-cache hits without another Gemini call;
- queue bounded bursts instead of sending more than 12 calls per minute to one
  project or 60 calls per minute globally at launch;
- return a controlled busy/quota response when the queue is full;
- stop generation for an individual project at 400 daily calls and stop the
  full pool at 4,000 daily calls;
- use at most one retry for a retryable provider failure and include it in the
  quota budget;
- maintain independent counters and cooldowns for each project/key;
- use only accounts/projects owned or explicitly authorized by the operator;
- comply with current provider terms and do not use account/project rotation
  to evade a provider restriction or enforcement action;
- reset accounting according to the provider's observed quota reset, not the
  VPS local clock assumption.

Implemented key-pool behavior:

```text
Normal selection:            round-robin across available keys
Rate-limit cooldown:         60 seconds
Quota-exhausted cooldown:    6 hours
Retries per key:             1
All keys unavailable:        fail closed without another provider call
Raw key in logs/artifacts:   prohibited
```

Cooldown is maintained in runtime memory and is rebuilt after a process
restart. Provider-side quota remains authoritative. The current pool is
configured as one key per independent quota project.

## Traffic capacity and overload queue

Capacity is limited primarily by Gemini generation and the daily quota pool,
not by BM25 retrieval or the VPS CPU.

Initial production target:

```text
Generated answers/minute:     60 maximum
Generated answers/day:        4,000 maximum
Short admission burst:        10 requests
Simultaneous Gemini calls:     8
Maximum queued requests:      40
Maximum queue wait:            20 seconds
Gemini provider timeout:       10 seconds
Maximum end-to-end time:       30 seconds
Uvicorn workers:               1
```

Approximate daily audience when every accepted question requires Gemini:

```text
3 generated questions/user/day: about 1,330 daily users
5 generated questions/user/day: about   800 daily users
10 generated questions/user/day: about  400 daily users
```

Verified cache hits, deterministic refusals, static content, and retrieval-only
requests do not consume Gemini RPD and can raise total HTTP traffic well above
these generation figures.

Queue architecture:

```text
Cloudflare rate limit
  -> FastAPI admission control
  -> bounded asyncio priority queue
  -> global token bucket (60 RPM, burst 10)
  -> per-project token bucket (12 RPM)
  -> Gemini semaphore (8 concurrent)
  -> round-robin healthy-key pool
```

Implementation rules:

- run one Uvicorn worker so the in-memory queue, key cooldowns, and token
  buckets have one authoritative owner;
- persist daily project counters and verified answer-cache metadata in SQLite
  with WAL enabled;
- keep queued request bodies in memory only and never store raw user questions
  in queue logs;
- use a request/idempotency hash to prevent client retries from generating a
  duplicate Gemini call;
- prioritize interactive user requests over smoke checks and background work;
- reject admission when the queue reaches 40 or estimated wait exceeds 20
  seconds;
- return HTTP `429` with `Retry-After` for rate/queue saturation;
- return HTTP `503` with a controlled safe response when every Gemini project
  is cooling down or the provider is unavailable;
- never bypass source verification or citation gates to drain the queue;
- cancel queued work when the client disconnects before provider execution;
- allow an in-flight provider call to finish safely during Supervisor restart,
  with a bounded shutdown grace period;
- do not add Redis initially; one process plus SQLite is sufficient for this
  VPS and avoids extra memory, disk, and operations overhead.

Scale-up triggers:

- sustained queue depth above 20 for 10 minutes;
- p95 queue wait above 10 seconds;
- more than 1% admission rejection outside an attack;
- sustained generation demand above 60 RPM;
- daily generation demand above 3,500 requests;
- SQLite lock errors or a requirement for multiple API workers/servers.

At those thresholds, move the limiter/queue to a shared external service and
scale API workers horizontally rather than increasing the local queue without
bound.

## Monitoring and Telegram alerts

Telegram is the selected operator alert channel.

Architecture:

```text
FastAPI / Supervisor / quota monitor / external uptime check
  -> safe alert event
  -> bounded alert dispatcher
  -> Telegram Bot API sendMessage
  -> private operator chat/group
```

The initial bot is outbound-only. It must not accept deployment, rollback,
shell, configuration, or secret-management commands.

Required secret configuration:

```text
TELEGRAM_BOT_TOKEN=<secret>
TELEGRAM_ALERT_CHAT_ID=<secret>
```

Store these values in the permission-restricted production secrets file. Never
commit them, place them in process arguments, or write them to logs/artifacts.

Alert levels:

```text
CRITICAL:
  public API/tunnel unavailable
  source-verification or citation safety breach
  all Gemini projects unavailable
  disk usage >= 90%
  rollback failed

WARNING:
  disk usage >= 70%
  Gemini daily usage >= 3,500
  queue depth > 20 for 10 minutes
  p95 queue wait > 10 seconds
  admission rejection > 1%
  repeated provider/runtime errors

RECOVERY:
  send once when a previous CRITICAL/WARNING condition clears
```

Alert safety and noise controls:

- include environment, severity, event code, timestamp, release ID, safe trace
  ID, current metric, threshold, and suggested operator action;
- never include raw user queries, prompts, answers, legal text, Gemini keys,
  Cloudflare credentials, Telegram token, or provider payloads;
- fingerprint duplicate alerts and suppress repeats for 10 minutes;
- allow CRITICAL escalation at most once every 5 minutes while unresolved;
- send one recovery message and clear the incident fingerprint;
- buffer at most 100 alert events in memory and drop duplicate low-priority
  warnings before critical events;
- use a five-second Telegram request timeout and do not block user requests
  while sending alerts;
- record only delivery status and Telegram error class, not the bot request
  body;
- external uptime monitoring must alert the same Telegram destination so a
  dead VPS can still be reported.

## API access control

The production API has three access zones.

### Public web users

The initial product does not require user registration. It also does not embed
a reusable API key in browser code.

Flow:

```text
hoidapgiaothong.pqt69.site
  -> Cloudflare WAF/rate limit
  -> Turnstile challenge
  -> POST apihoidapgiaothong.pqt69.site/v1/session
  -> server-side Turnstile Siteverify
  -> short-lived anonymous session
  -> POST /v1/ask
```

Session policy:

```text
Session lifetime:        30 minutes
Cookie:                  host-only, HttpOnly, Secure, SameSite=Lax
CSRF protection:         per-session token in X-CSRF-Token
Allowed browser origin:  https://hoidapgiaothong.pqt69.site only
Anonymous rate limit:    6 generated answers/minute/session
Daily session limit:     30 generated answers
Request body:            JSON, maximum 32 KiB
```

The backend must validate Turnstile through Siteverify and check the expected
hostname and action. A client-side Turnstile result alone is never trusted.
Turnstile secret, session signing key, and CSRF state remain server-side.

Public endpoints:

```text
GET  /health/live             minimal boolean health, rate-limited
POST /v1/session              Turnstile exchange
POST /v1/ask                  session + CSRF + admission limits
GET  /v1/requests/{id}        owning session only
DELETE /v1/session            revoke current anonymous session
```

The health endpoint must not expose versions, quota, key state, corpus paths,
stack traces, environment variables, or dependency details.

### Machine-to-machine API

External machine API access is disabled at launch. If enabled later:

- issue a different random credential per client;
- store only an Argon2id hash and short visible key identifier;
- attach explicit scopes and per-client RPM/RPD limits;
- transmit credentials only as `Authorization: Bearer`;
- support expiry, revocation, last-used timestamp, and rotation;
- never reuse Gemini, Cloudflare, Telegram, or deployment credentials;
- do not permit machine credentials to reach operations endpoints.

Cloudflare Access service tokens may be used for trusted uptime/CI systems.
They must be scoped to a dedicated Access application and cannot authorize
human administration.

### Operations access

`opshoidapgiaothong.pqt69.site` is protected by Cloudflare Access with an
explicit owner email allowlist. The application must additionally validate the
`Cf-Access-Jwt-Assertion` signature, issuer, audience, expiry, and allowed
identity using Cloudflare's rotating JWKS.

Operations roles:

```text
viewer:
  health details, safe metrics, queue/quota state, current release

operator:
  viewer permissions plus pause/resume candidate traffic

owner:
  operator permissions plus rollout promotion and rollback
```

Operations rules:

- default deny when the Access header is missing or invalid;
- never authorize from an email/header without a valid Access JWT;
- state-changing actions use POST, require a reason and idempotency key, and
  write a safe audit event;
- only the owner role may approve 100% promotion or execute rollback;
- no endpoint exposes raw keys, prompts, user queries, provider payloads,
  tunnel credentials, Telegram credentials, or environment dumps;
- Telegram bot remains notification-only and cannot authorize operations;
- detailed metrics and API documentation are not exposed on the public API
  hostname;
- failed public auth returns controlled `401/403`; saturation remains `429`;
  provider/runtime unavailability remains controlled `503`.

### Header and origin trust

- bind the origin to `127.0.0.1` so it cannot be reached around the tunnel;
- accept `CF-Connecting-IP`, `CF-Ray`, and Access headers only on requests
  arriving through the local `cloudflared` origin path;
- use an exact CORS allowlist, permit credentials only for the selected web
  hostname, and reject wildcard origin with credentials;
- discard client-supplied forwarding/Access headers before constructing audit
  identity;
- log only IP/session hashes and safe IDs, not raw authentication material.

## Agent-style chat experience

The public product should feel like a modern ChatGPT/Gemini-style chat
application while remaining a source-grounded legal RAG system.

Frontend stack:

```text
React + Vite + TypeScript
Tailwind CSS
shadcn/ui
Lucide icons
assistant-ui React primitives
Static production build served by FastAPI
```

Do not deploy a separate Next.js or Express server. Do not replace the existing
Python retrieval/runtime with a template RAG backend.

Selected frontend foundation:

```text
Upstream: https://github.com/assistant-ui/assistant-ui
License:  MIT
Usage:    install React packages into this repository's own Vite frontend
Backend:  custom runtime adapter targeting the FastAPI SSE contract
```

Do not deploy or fork the entire assistant-ui monorepo. Do not enable
Assistant Cloud, Vercel AI server routes, provider SDK calls from the browser,
or upstream persistence. The project owns its local thread storage, API
contract, source/citation components, Turnstile session, and safety states.

Reference repositories:

```text
assistant-ui/assistant-ui:
  implementation primitives and custom-runtime integration

vercel/ai-chatbot:
  visual/interaction benchmark for sidebar, composer, messages, responsive
  layout, loading states, message actions, and polished chat behavior

render-examples/RAG-chatbot-template:
  reference for end-to-end RAG request flow, conversation boundaries, source
  citation presentation, and frontend/backend contract examples
```

Reuse policy:

- inspect and adapt behavior/components only after checking the source file's
  license and dependency implications;
- do not import the Vercel template's Next.js server, AI SDK provider path,
  Neon database, authentication, or deployment assumptions;
- do not import the Render template's Express backend, PostgreSQL/pgvector,
  ingestion pipeline, or RAG implementation;
- preserve this project's FastAPI runtime, verified source/citation schema,
  SQLite state, Gemini key pool, queue, tracing, and safety gates;
- record upstream file attribution when code is directly adapted rather than
  independently implemented.

Primary experience:

- full-height responsive chat workspace;
- collapsible conversation sidebar;
- new chat, rename, delete, and local history search;
- user and assistant message timeline;
- multiline composer with send and cancel controls;
- suggested follow-up questions derived without an extra Gemini call;
- copy, retry, accept, and report-answer actions;
- clear refusal, queue, offline, `429`, and `503` states;
- citation markers in answers and an inspectable source panel;
- document title, legal provision, effective-date metadata, and source
  verification status where available;
- mobile layout with the conversation list in a drawer;
- accessible keyboard navigation and focus management.

Visual quality rules:

- build the first frontend release as a light theme only; dark/auto themes are
  deferred until the light theme passes responsive, accessibility, and visual QA;
- avoid cheap, generic template icons for primary UI personality; icons must
  clarify a concrete action or state, not decorate;
- keep one icon family, one stroke weight, and stable icon button dimensions
  across the app;
- prefer strong typography, spacing, labels, state chips, and source metadata
  over redundant icons when the icon would make the interface feel less
  trustworthy;
- do not use novelty icons, emoji-like glyphs, or repeated generic symbols for
  legal/source states; citation, verification, queue, refusal, and error states
  require deliberate state-specific treatment.

Conversation policy:

```text
Anonymous history storage: browser IndexedDB
Server raw-history storage: disabled at launch
Context sent per request:   latest 6 messages
Maximum context characters: 4,000
Thread title:               deterministic first-question truncation
LLM call for thread title:  prohibited
```

The browser sends only the bounded recent context needed for the current turn.
The server validates size and roles, treats prior assistant text as untrusted
conversation context, and does not write raw history to runtime traces.

Response transport:

```text
Protocol: SSE
Progress events:
  accepted
  queued
  retrieving
  verifying_sources
  generating
  verifying_answer
  completed | refused | failed
```

Gemini token output must not be streamed directly to the user. The backend
first completes generation, source/citation verification, and safety checks.
After verification, it may reveal the approved answer progressively through
SSE for smooth presentation. This preserves the agent-style experience without
showing unsupported partial claims.

The first production version is conversational RAG, not an autonomous agent:

- no arbitrary tool execution;
- no shell, browser, deployment, or file-system actions;
- no self-directed multi-step legal decisions;
- no hidden web search or unapproved source fallback;
- no production actions from chat or Telegram.

Future agent tools require a separate owner-approved campaign with explicit
tool allowlists, confirmation steps, source policy, budgets, traces, and
rollback.

## Backup and artifact storage

Measured repository data:

```text
Raw legal PDFs:             461.70 MiB
Preprocessed legal text:      1.40 MiB
Runtime chunks/BM25 index:   21.98 MiB
Research evaluation data:    69.56 MiB
Canonical eval definitions:  21.99 MiB
Generated E5 vectors:        11.07 MiB
Downloaded E5 model cache: 1,060.68 MiB
```

There is currently no custom-trained model. The 1.06 GiB E5 file is a
downloaded `intfloat/multilingual-e5-base` cache, not a project-trained
artifact. Production BM25/routed retrieval does not require this weight file.

Storage policy:

```text
GitHub private repository:
  source code, tests, docs, deployment config templates, eval definitions,
  model/corpus manifests and checksums

Cloudflare R2 private bucket:
  authoritative raw legal PDFs, preprocessed corpus, runtime corpus/index,
  release bundles, selected evaluation evidence and generated vectors

External local copy:
  periodic second copy of authoritative PDFs and release manifests

Do not back up:
  .venv, pip/apt caches, Hugging Face cache, pytest cache, temporary logs,
  downloaded model weights that can be reproduced from a pinned revision
```

Recommended private R2 bucket layout:

```text
traffic-rag-private/
  sources/raw/<source-version>/
  corpus/preprocessed/<corpus-version>/
  runtime/<release-id>/
  eval/<campaign-id>/
  vectors/<embedding-version>/
  manifests/
```

Backup rules:

- keep the R2 bucket private with a bucket-scoped read/write token;
- never upload Gemini keys, Cloudflare tunnel credentials, `.env` files, or
  unredacted user queries;
- upload raw legal sources once as immutable versioned objects;
- upload one runtime bundle and checksum for every promoted corpus release;
- retain the current and previous runtime release for fast recovery;
- keep model ID, exact upstream revision, file checksum, embedding config, and
  corpus fingerprint in a GitHub-tracked manifest;
- regenerate downloadable model weights instead of consuming backup storage;
- verify restore and checksums after the first upload and quarterly thereafter;
- keep at least one additional copy outside the VPS and outside R2 for
  authoritative legal source files.

## Backend and corpus separation

Backend code and legal corpus are separated by release lifecycle, but the
corpus is not deployed as a separate network service.

```text
GitHub:
  backend/frontend source and corpus schema/manifest definitions

Cloudflare R2:
  immutable versioned corpus bundles and checksums

Daytona local disk:
  active and previous corpus bundles, loaded read-only by FastAPI
```

Recommended filesystem layout:

```text
/home/daytona/traffic-rag/
  app/releases/<git-sha>/
  app/current -> releases/<git-sha>/
  corpus/releases/<corpus-version>/
  corpus/current -> releases/<corpus-version>/
  state/runtime.sqlite3
  secrets/production.env
  logs/
```

Rules:

- backend releases contain no raw PDFs, generated eval artifacts, model cache,
  or embedded secrets;
- production corpus bundles contain only required chunks, lookup/index,
  provenance, source manifest, schema version, and checksums;
- each backend release declares supported corpus schema versions;
- startup verifies corpus manifest, fingerprints, source provenance, required
  files, and checksums before becoming ready;
- load the active corpus from an environment-configured path rather than a
  repository-relative implicit path;
- switch `corpus/current` atomically only after the new bundle passes validation
  and warm-up;
- retain exactly the current and previous corpus bundle for rollback;
- backend rollback and corpus rollback remain independently executable;
- invalidate retrieval and answer caches when corpus fingerprint changes;
- never download corpus files during a user request;
- never serve a partially extracted or partially uploaded corpus;
- keep corpus local/read-only during runtime; do not add PostgreSQL, pgvector,
  an object-storage request per query, or a separate corpus API initially.

This separation allows code releases without rebuilding legal data and corpus
updates without replacing application code, while preserving low-latency local
retrieval on the single VPS.

## Required verification

The remaining infrastructure uncertainty is whether the overlay filesystem is
persistent across a real Daytona stop/start and how recovery behaves after
recreation.

Before production rollout:

1. Write a non-secret marker to the intended persistent path.
2. Stop and start the Daytona sandbox.
3. Confirm the marker and runtime corpus remain available.
4. If they do not, mount persistent storage for corpus/configuration and send
   logs/backups to external storage.
5. Verify the selected supervisor restarts both API and `cloudflared`.
6. Confirm ports `8000`, `80`, and `443` are not publicly reachable directly.
7. Confirm the API is reachable only through its Cloudflare hostname.
8. Confirm tunnel logs report `http2` and do not repeatedly attempt QUIC.
9. Block or simulate loss of TCP `7844` and verify external monitoring raises
   an alert when the tunnel becomes unavailable.
10. Confirm no deployment command depends on Docker or systemd.
11. Stop and start the Daytona sandbox, then confirm the marker file remains,
    the entrypoint reruns, Supervisor reports both processes healthy, and the
    public API recovers without a manual shell login.

Production data, secrets, and the only copy of the legal corpus must never
depend on an unverified ephemeral overlay.
