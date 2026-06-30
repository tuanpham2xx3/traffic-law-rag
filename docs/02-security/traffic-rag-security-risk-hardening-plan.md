# Traffic-RAG Security Risk & Hardening Plan

Date: 2026-06-29

Status: draft for phased implementation

This document tracks practical security risks and hardening tasks for the
Traffic-RAG system across LLM/agent usage, backend, frontend, and RAG/corpus
layers.

## 1. Highest Priority Risks

### P0. LLM/agent exposes API keys or secrets

Risk:

- An LLM agent reads `.env`, production config, Gemini keys, Cloudflare tokens,
  session signing secrets, logs, or runtime state and includes them in prompts,
  reports, Repomix packs, generated docs, or tool output.

Hardening:

- [ ] Keep real secrets out of the repository.
- [ ] Store production secrets only in VPS/runtime secret storage or environment
      variables.
- [ ] Ensure Repomix ignores `.env`, `secrets/`, private keys, logs, SQLite
      runtime state, generated backups, and local caches.
- [ ] Run a secret scanner before release packaging and after generated reports.
- [ ] Do not feed raw production env, raw logs, full request payloads, or state
      DB dumps into LLM prompts.
- [ ] Create a read-only analyst role for documentation/review tasks that cannot
      access production secrets.

Relevant files:

- `traffic_rag/config.py`
- `frontend/docs/backend-contract.md`
- `docs/generated/repomix/architecture-repomix.xml`

### P0. Agent permissions are too broad

Risk:

- A coding/ops agent with shell, network, full filesystem, and deploy access can
  accidentally edit production files, upload data, call real APIs, expose corpus
  or logs, or run destructive commands.

Hardening:

- [ ] Split agent roles by capability:
      - `read-only analyst`: source/docs only, no write, no production secrets.
      - `dev worker`: code edits in branch/workspace, no production secrets.
      - `deploy agent`: approved release scripts only, human approval required.
      - `ops agent`: redacted health/metrics only.
- [ ] Use separate credentials for dev, deploy, and ops.
- [ ] Log all agent tool calls that write files, call network, deploy, migrate,
      or touch runtime state.
- [ ] Require human approval before any production deploy, database migration,
      rollback, file upload, or credential rotation.
- [ ] Deny agent access to `secrets/`, production `.env`, live SQLite state,
      and provider key material by default.

### P0. Provider API key leaks into frontend

Risk:

- Gemini or provider API keys are embedded into the browser bundle or frontend
  environment variables.

Hardening:

- [ ] Browser must call only backend `/v1/*` endpoints.
- [ ] Provider SDKs and provider keys must remain server-side only.
- [ ] Add frontend dist scan for `GEMINI`, `API_KEY`, `SECRET`, `TOKEN`, and
      known key prefixes.
- [ ] Fail production build if provider secrets are present in frontend env.

Relevant files:

- `frontend/src/lib/api.ts`
- `frontend/docs/backend-contract.md`

### P0. Prompt injection via user query or corpus content

Risk:

- User input or retrieved corpus text tells the LLM to ignore instructions, leak
  secrets, fabricate citations, or follow malicious commands.

Hardening:

- [ ] Treat user text and retrieved chunks as untrusted data, not instructions.
- [ ] Do not expose tool execution or secrets to the answer-generation model.
- [ ] Keep output schema strict: answer plus citations only.
- [ ] Continue citation whitelisting against retrieved chunk IDs.
- [ ] Add adversarial tests for prompt injection in both user query and corpus
      text.

Relevant files:

- `traffic_rag/runtime/__init__.py`
- `traffic_rag/runtime/source_verification.py`
- `traffic_rag/runtime/router.py`

## 2. Backend Risks

### Session, CSRF, CORS, and host routing

Risk:

- Session forgery, CSRF bypass, broad CORS, or host confusion between public,
  API, and ops hostnames.

Current controls:

- `SessionSigner`
- `verify_csrf`
- `require_exact_origin`
- `route_zone_for_host`
- Host/route zone guard in FastAPI middleware

Hardening:

- [ ] Complete live Turnstile verification adapter.
- [ ] Complete Cloudflare Access JWKS verification for ops endpoints.
- [ ] Keep FastAPI docs disabled in production.
- [ ] Keep `allowed_origin` exactly matched to the public hostname.
- [ ] Keep public/API/ops hostnames distinct.

Relevant files:

- `traffic_rag/api/app.py`
- `traffic_rag/auth/security.py`
- `traffic_rag/config.py`

### IDOR on request status and SSE

Risk:

- A user guesses or obtains another `request_id` and reads another session's
  result.

Current controls:

- Request status/events check that stored `session_hash` matches the current
  session.

Hardening:

- [ ] Keep request IDs high-entropy UUIDs.
- [ ] Never expose raw session IDs.
- [ ] Ensure `safe_trace_id` cannot be used to fetch request status.
- [ ] Add tests for cross-session request-status and SSE access denial.

Relevant files:

- `traffic_rag/api/app.py`
- `traffic_rag/storage/sqlite.py`

### DoS, quota bypass, and cost spike

Risk:

- Attackers spam sessions, ask requests, SSE connections, or Gemini calls,
  filling queues and increasing cost.

Current controls:

- Bounded admission queue.
- Per-session in-memory quota.
- Request body size guard.

Hardening:

- [ ] Add Cloudflare or backend IP/global rate limits.
- [ ] Persist quota counters where needed, or accept documented reset behavior.
- [ ] Return `Retry-After` on `429`.
- [ ] Limit SSE connection lifetime.
- [ ] Add global daily/provider budget circuit breaker.
- [ ] Add tests for queue saturation and quota exhaustion.

Relevant files:

- `traffic_rag/queue/service.py`
- `traffic_rag/api/app.py`
- `traffic_rag/config.py`

### Ops endpoint exposure

Risk:

- Ops endpoints leak health, release, metrics, quota, alert, or operational
  metadata.

Hardening:

- [ ] Keep ops endpoints available only on ops hostname.
- [ ] Require Cloudflare Access for every `/ops/*` endpoint.
- [ ] Return only safe/redacted metrics.
- [ ] Never include raw prompt, raw query, raw answer, provider key, or chat
      history in ops payloads.

Relevant files:

- `traffic_rag/api/app.py`
- `traffic_rag/monitoring/*`

### SQLite state leakage

Risk:

- Runtime DB contains session hashes, request metadata, result JSON, feedback,
  cached answers, audit events, or alert state.

Current controls:

- SQLite WAL storage.
- Forbidden raw-content column check in schema helper.

Hardening:

- [ ] Restrict file permissions on runtime SQLite DB and WAL files.
- [ ] Exclude runtime DB from public artifacts, Repomix, and frontend builds.
- [ ] Add TTL cleanup schedule for feedback/cache/audit data.
- [ ] Confirm result JSON does not store unnecessary raw user content.
- [ ] Encrypt or redact feedback comment content if stored.

Relevant files:

- `traffic_rag/storage/sqlite.py`
- `traffic_rag/storage/sqlite_store.py`

## 3. Frontend Risks

### XSS through model answer or citations

Risk:

- Answer, citation title, provision, or excerpt contains HTML/script payload.

Hardening:

- [ ] Do not use `dangerouslySetInnerHTML`.
- [ ] Render answer/citation text as escaped React text.
- [ ] If Markdown rendering is added, use a sanitizer and disable raw HTML.
- [ ] Add tests with hostile answer/citation strings.

Relevant files:

- `frontend/src/App.tsx`
- `frontend/src/lib/api.ts`

### Token and session handling

Risk:

- CSRF token is persisted in localStorage/IndexedDB and stolen by XSS.

Current controls:

- Contract keeps CSRF in memory.
- Session cookie is HttpOnly.

Hardening:

- [ ] Keep CSRF token memory-only.
- [ ] Do not store API/session tokens in IndexedDB or localStorage.
- [ ] Recreate session on expiry or `401`.
- [ ] Do not persist conversation history in IndexedDB or localStorage.
- [ ] Load and mutate authenticated conversation history only through backend
      APIs backed by Supabase.

Relevant files:

- `frontend/src/lib/api.ts`
- `frontend/src/lib/api.ts`

### Mock mode accidentally used in production

Risk:

- Production frontend runs in mock mode and users see fake answers.

Hardening:

- [ ] Fail production build if `VITE_TRAFFIC_RAG_API_BASE` is missing.
- [ ] Set `VITE_TRAFFIC_RAG_MOCK=false` for production.
- [ ] Keep a visible non-production/mock indicator during local development.
- [ ] Add release preflight that checks built frontend config.

Relevant files:

- `frontend/src/lib/api.ts`
- `frontend/package.json`

### Frontend/backend contract gaps

Risk:

- UI calls endpoints that are not implemented, causing failed UX or noisy logs.

Known gaps:

- `POST /v1/feedback` is planned but not currently implemented.
- `DELETE /v1/session` is documented but not currently implemented.
- SSE production contract includes multiple progress stages; local backend may
  emit only `accepted` and `completed`.

Hardening:

- [ ] Implement `POST /v1/feedback` or disable feedback submission in production.
- [ ] Implement session deletion/revocation if the UI exposes sign-out.
- [ ] Keep polling fallback for SSE.
- [ ] Add contract tests for frontend/backend endpoint compatibility.

Relevant files:

- `frontend/docs/backend-contract.md`
- `frontend/src/lib/api.ts`
- `traffic_rag/api/app.py`

## 4. RAG and Corpus Risks

### Corpus/data poisoning

Risk:

- Fake, outdated, OCR-corrupted, or unofficial legal documents enter the corpus.

Hardening:

- [ ] Require source provenance for every corpus document.
- [ ] Require checksums and immutable corpus release bundles.
- [ ] Validate effective dates and status metadata.
- [ ] Human-review corpus release changes before promotion.
- [ ] Keep rollback corpus release local.
- [ ] Do not allow arbitrary runtime user document upload.

Relevant files:

- `traffic_corpus/ingestion/cli.py`
- `traffic_corpus/chunking/__main__.py`
- `traffic_rag/corpus_release.py`

### Citation laundering

Risk:

- Model cites a valid chunk ID but the answer makes unsupported claims.

Current controls:

- Citation IDs must be in retrieved whitelist.
- Source verification runs before successful answer.

Hardening:

- [ ] Expand source verification tests for penalty, effective-date, repeal,
      replacement, comparison, and multi-hop questions.
- [ ] Refuse when citation support is weak or ambiguous.
- [ ] Log only safe issue codes and safe trace IDs.

Relevant files:

- `traffic_rag/runtime/__init__.py`
- `traffic_rag/runtime/source_verification.py`

### Retrieval miss or outdated-law answer

Risk:

- Retriever returns the wrong chunk or stale law, causing a legally incorrect
  answer.

Hardening:

- [ ] Keep effective-date metadata mandatory.
- [ ] Route temporal/comparison questions to safe retriever path.
- [ ] Refuse when freshness/effective status cannot be verified.
- [ ] Add regression tests for known hard legal queries.

Relevant files:

- `traffic_rag/runtime/router.py`
- `traffic_rag/runtime/retriever.py`
- `chunking/schema.py`

### Prompt injection inside corpus

Risk:

- Corpus text contains instructions aimed at the LLM.

Hardening:

- [ ] Prompt must explicitly label retrieved chunks as untrusted evidence.
- [ ] Model should not receive secrets, tool schemas, or deploy instructions.
- [ ] Output remains strict JSON.
- [ ] Add seeded malicious corpus chunks in tests.

Relevant files:

- `traffic_rag/runtime/__init__.py`

### Cache poisoning and stale cache

Risk:

- Incorrect answers remain cached after corpus, model, prompt, retriever, or
  verifier changes.

Current controls:

- Cache key includes query, bounded context, corpus fingerprint, model,
  retriever, router, verifier, and prompt version.

Hardening:

- [ ] Invalidate corpus-dependent caches when switching corpus release.
- [ ] Persist cache only with explicit TTL.
- [ ] Include prompt/verifier/runtime versions in all persisted answer cache
      records.

Relevant files:

- `traffic_rag/runtime/__init__.py`
- `traffic_rag/storage/sqlite.py`

## 5. Release and Documentation Safety

### Repomix and generated architecture artifacts

Risk:

- Code packaging tools include sensitive files or generated runtime artifacts.

Hardening:

- [ ] Add a checked-in `repomix.config.*` with safe include/ignore defaults.
- [ ] Exclude `data/`, `.cache/`, `secrets/`, `.env*`, runtime DBs, logs, build
      artifacts, and private backups unless specifically needed.
- [ ] Run Repomix security check and separate secret scan.
- [ ] Keep generated documentation clear that it is architecture-only and does
      not contain credentials.

Relevant files:

- `docs/generated/repomix/architecture-repomix.xml`
- `docs/generated/html/traffic-rag-system-architecture-be-fe.html`

### Deployment guardrails

Risk:

- Incomplete adapters, unsafe config, or missing secrets reach production.

Hardening:

- [ ] Keep `deploy/daytona/preflight.sh` strict.
- [ ] Fail production if Turnstile secret, session secret, Cloudflare Access
      issuer/audience/owner, or corpus manifest are missing.
- [ ] Fail production if frontend build is mock mode.
- [ ] Smoke-test `/health/live`, `/health/ready`, `/v1/session`, `/v1/ask`, and
      ops auth behavior before traffic.
- [ ] Keep previous app and corpus releases available for rollback.

Relevant files:

- `deploy/daytona/README.md`
- `deploy/daytona/preflight.sh`
- `docs/07-production/traffic-rag-production-deployment-architecture.md`

## 6. Implementation Order

Suggested phased order:

1. Add secret/Repomix ignore config and secret scanning.
2. Define agent role permissions and production access rules.
3. Implement live Turnstile and Cloudflare Access JWKS adapters.
4. Add frontend production build guard against mock mode and leaked secrets.
5. Add global/IP rate limits and `Retry-After` behavior.
6. Implement or disable feedback endpoint for production.
7. Add XSS/adversarial frontend tests.
8. Add RAG prompt-injection, citation-laundering, and stale-law regression tests.
9. Add corpus release cache invalidation and TTL cleanup automation.
10. Add Supabase Auth and lazy, idempotent cross-device conversation storage.
11. Add authoritative usage, token/quota, and like/dislike reporting.
12. Add structured rolling memory and server-built bounded context.
13. Add a pre-RAG clarification gate with intent-specific required slots.
14. Add encrypted Supabase backup to R2 and verified restore drills.
15. Expand deployment preflight/smoke checks for all controls above.

## 7. Backend Implementation Plan

This section turns the backend checklist into implementation work that can be
assigned, reviewed, tested, and promoted independently.

### 7.1 Scope and target production path

The production backend entrypoint is:

```text
traffic_rag/api/main.py
  -> traffic_rag.api.create_fastapi_app()
  -> traffic_rag.api.app.create_app()
```

The target state is one API factory and an explicit two-store architecture:

- local SQLite is the operational store for queue state, quotas, cache, alerts,
  rollout state, and short-lived request processing;
- Supabase PostgreSQL is the product-data system of record for authenticated
  users, cross-device conversations, messages, feedback, and usage reporting.

Google Analytics 4 receives only non-sensitive product events. It is not a
chat-history or feedback database. Security controls are not considered
complete until they are enforced on this exact path.

Current structural findings that must be resolved first:

- `traffic_rag/api/app.py:create_fastapi_app()` returns from `create_app()`
  before a second compatibility implementation; everything after that return is
  dead code.
- `traffic_rag/state.py:SQLiteStateStore`,
  `traffic_rag/storage/sqlite.py:SQLiteStore`, and
  `traffic_rag/storage/sqlite_store.py:SQLiteStore` overlap but use different
  schemas and method contracts.
- `traffic_rag/queue/service.py` and `traffic_rag/queue/__init__.py` expose
  different queue/quota primitives.
- `ProductionState.session_quotas` is process memory, while persistent quota
  primitives already exist elsewhere. A restart currently resets the enforced
  per-session quota.
- The production dependency set does not yet include an HTTP client or JWT/JWKS
  verifier required by the live Turnstile and Cloudflare Access adapters.

### 7.2 Definition of done for every backend task

Every task below is complete only when all applicable conditions hold:

- Production code has no test-mode fallback when
  `TRAFFIC_RAG_ENV=production`.
- Unit tests cover success, invalid input, expiry, provider/network failure, and
  fail-closed behavior.
- API tests run through `traffic_rag/api/main.py`'s factory path.
- Responses outside the authenticated owner route and all logs contain no raw
  query, prompt, answer, cookie, CSRF token, Turnstile token, Access JWT,
  provider key, or feedback comment. Chat content may be persisted only in the
  approved Supabase product-data tables with owner authorization, retention,
  deletion, and backup controls.
- New settings are validated in `ProductionConfig`, documented in
  `deploy/daytona/production.env.example`, and checked by preflight.
- Schema changes are versioned, forward-only, idempotent, and tested against a
  copy of the previous schema.
- `pytest` passes and deployment smoke tests prove the control is active.
- The task has an explicit rollback that does not require deleting production
  data.

### 7.3 Delivery phases

| Phase | Goal | Required tasks | Promotion gate |
|---|---|---|---|
| 0 | One trustworthy execution path | BE-00, BE-01 | All production API tests use the same factory and store |
| 1 | Authentication boundary | BE-02, BE-03, BE-04 | Live auth adapters fail closed and cross-session access is denied |
| 2 | Abuse and cost controls | BE-05, BE-06 | Persistent limits, `Retry-After`, bounded SSE, provider breaker |
| 3 | Data minimization | BE-07, BE-08 | Retention job and safe feedback endpoint pass leakage tests |
| 4 | RAG/runtime safety | BE-09 | Injection and cache invalidation gates pass |
| 5 | Cross-device product data | BE-11, BE-12 | Authenticated history, usage, and feedback reports pass RLS/ownership tests |
| 6 | Bounded conversation memory | BE-14 | Compacted memory preserves verified context within token budget |
| 7 | Clarification before RAG | BE-15 | Missing user facts are collected before one resolved query enters core RAG |
| 8 | Backup and recovery | BE-13 | Automated encrypted off-site backup and restore drill pass |
| 9 | Deployment enforcement | BE-10 | Preflight and public smoke evidence pass on Daytona |

Phase 0 is a dependency for every later phase. BE-02 and BE-03 may be developed
in parallel after Phase 0. BE-05 and BE-06 may then be developed in parallel.

### BE-00 — Consolidate the production API factory

Priority: P0
Dependencies: none

Implementation:

- Keep `create_app()` as the single complete application factory.
- Keep `create_fastapi_app()` only as a thin, documented alias if compatibility
  is still required.
- Delete the unreachable implementation after the early return in
  `create_fastapi_app()`.
- Remove the hard-coded compatibility session secret. In production, obtain the
  secret only from the configured environment variable. In tests, inject it
  explicitly.
- Ensure `migrate=False` either works through the single factory or remove the
  option and migrate only in lifespan startup.
- Deprecate unauthenticated legacy `/api/chat` and `/api/chat/stream`. Disable
  them in production immediately; remove them after frontend and smoke tests
  exclusively use `/v1/*`.

Files:

- `traffic_rag/api/app.py`
- `traffic_rag/api/main.py`
- `traffic_rag/api/__init__.py`
- `tests/production/test_api_app.py`
- `tests/test_traffic_rag_runtime_api.py`

Tests:

- Import the app from `traffic_rag.api.main` under a complete production test
  environment.
- Assert docs routes and both legacy chat routes return `404` in production.
- Assert missing session secret prevents app startup.
- Assert only one route exists for each supported method/path pair.

Acceptance criteria:

- No unreachable code remains in the API factory.
- Production startup and all production API tests execute the same middleware,
  authentication, storage, and runtime objects.
- No default or hard-coded credential can start the production app.

Rollback:

- Revert the release symlink. No schema change is part of this task.

### BE-01 — Consolidate state, SQLite schema, and queue primitives

Priority: P0
Dependencies: BE-00

Implementation:

- Select `traffic_rag/storage/sqlite.py:SQLiteStore` as the production store.
- Move any still-required quota/cache behavior from `traffic_rag/state.py` and
  schema helpers from `traffic_rag/storage/sqlite_store.py` into that store.
- Replace `SCHEMA_VERSION = 1` with ordered migrations, for example
  `migrations: list[tuple[int, str]]`. Apply each migration transactionally and
  record it in `schema_migrations`.
- Standardize timestamps as UTC epoch seconds and standardize quota windows as
  integer UTC buckets.
- Add foreign keys where lifecycle ownership is clear:
  `request_status.session_hash -> sessions.session_hash` and
  `feedback.request_id -> request_status.request_id`. Enable
  `PRAGMA foreign_keys=ON` on every connection.
- Add indexes for request lookup, expiry cleanup, idempotency cleanup, and quota
  windows.
- Make idempotency insertion atomic with `INSERT ... ON CONFLICT`; do not
  perform a separate read then insert.
- Select one bounded queue implementation and remove production imports of the
  duplicate implementation.

Files:

- `traffic_rag/storage/sqlite.py`
- `traffic_rag/storage/sqlite_store.py`
- `traffic_rag/state.py`
- `traffic_rag/queue/__init__.py`
- `traffic_rag/queue/service.py`
- `tests/production/test_sqlite_store.py`
- `tests/test_traffic_rag_state_queue.py`

Tests:

- Migrate a fixture DB from every existing schema variant.
- Run migration twice and assert identical schema/data.
- Simulate two connections claiming the same idempotency key and assert one
  request ID wins without an integrity error.
- Assert forbidden raw-content columns remain rejected.
- Assert WAL, busy timeout, foreign keys, and required indexes are enabled.

Acceptance criteria:

- The production dependency graph imports exactly one SQLite store and one
  queue implementation.
- Existing sessions/request status survive migration.
- Migration failure rolls back the current migration and leaves the previous
  schema readable.

Rollback:

- Take a SQLite online backup before migration.
- Roll back the app release while retaining the backup; do not attempt a
  destructive down-migration.

### BE-02 — Implement live Turnstile verification

Priority: P0
Dependencies: BE-00

Implementation:

- Implement the Cloudflare Siteverify call inside a dedicated adapter used by
  `TurnstileVerifier`.
- Send `secret`, client `response`, and the trusted client IP when available.
  Derive client IP only from Cloudflare's trusted header at the origin; never
  trust an arbitrary forwarded header outside the Cloudflare deployment.
- Require `success=true`, exact `action=chat_session`, and exact expected
  hostname. Reject stale or malformed responses and unexpected error codes.
- Set connect and total timeouts; do not retry invalid tokens. Permit at most
  one bounded retry for a transient provider failure.
- Map invalid token to `403`; map verifier outage to `503` with a generic body.
- Never log the submitted token, secret, complete provider response, or IP.
- Add an injectable HTTP transport so tests do not call Cloudflare.

Files:

- `traffic_rag/auth/security.py`
- `traffic_rag/api/app.py:create_session_endpoint`
- `traffic_rag/config.py`
- `pyproject.toml`
- `deploy/daytona/production.env.example`
- `tests/production/test_production_api_security.py`

Tests:

- Success with matching action and hostname.
- Reject missing token, duplicate/invalid token, wrong action, wrong hostname,
  and `success=false`.
- Fail closed on timeout, invalid JSON, TLS/network error, and HTTP `5xx`.
- Assert captured logs and exception text do not contain token or secret.

Acceptance criteria:

- Production `/v1/session` cannot create a session without a verified live
  Turnstile response.
- `test_mode=True` is rejected by production configuration.

Rollback:

- Roll back the app. Do not switch production to test mode; if Cloudflare is
  unavailable, session creation remains unavailable.

### BE-03 — Implement Cloudflare Access JWT/JWKS verification

Priority: P0
Dependencies: BE-00

Implementation:

- Replace the production HMAC test verifier with JWT signature verification
  against the configured Cloudflare Access JWKS endpoint.
- Allow only the expected asymmetric algorithm; reject `none`, symmetric
  algorithms, missing `kid`, and duplicate/ambiguous keys.
- Validate exact issuer, configured audience, expiry, not-before, issued-at, and
  owner email. Allow only a small configured clock skew.
- Cache JWKS with a bounded TTL. Refresh once when `kid` is unknown; retain the
  last valid set only until its TTL expires.
- Treat JWKS timeout, malformed keys, and signature/claim errors as deny.
- Require Access authentication before every `/ops/*` handler. Use a shared
  dependency instead of copying verification into each endpoint.
- Do not return the operator email in routine ops responses; return role only,
  or a one-way actor hash when audit correlation is required.

Files:

- `traffic_rag/auth/security.py:AccessVerifier`
- `traffic_rag/api/app.py`
- `traffic_rag/config.py`
- `pyproject.toml`
- `tests/production/test_production_api_security.py`

Tests:

- Valid JWT, expired JWT, future `nbf`, wrong issuer, wrong audience, wrong
  email, unknown `kid`, wrong algorithm, bad signature, and missing assertion.
- Key rotation where the first lookup misses and one refresh succeeds.
- JWKS outage with and without an unexpired cached key set.
- Parameterized test enumerating every `/ops/*` route and proving it denies an
  anonymous request.

Acceptance criteria:

- No production path accepts `test_secret`.
- Every ops route requires a valid Access assertion and is unreachable through
  public/API hostnames.

Rollback:

- Roll back the app while Cloudflare Access itself remains enabled at the edge.

### BE-04 — Complete session, CSRF, IDOR, and revocation controls

Priority: P0
Dependencies: BE-01, BE-02

Implementation:

- Add `DELETE /v1/session`; verify origin, signed cookie, and CSRF token, set
  `revoked_at`, cancel queued work, clear the cookie with matching attributes,
  and make repeated deletion idempotent.
- Rotate the CSRF token whenever a session is renewed. Never store the raw token.
- Add an optional absolute session lifetime and do not silently extend expired
  sessions.
- Validate request IDs as UUIDs before lookup and always return the same `404`
  for missing and foreign-session requests.
- Keep `safe_trace_id` out of all lookup APIs.
- Require origin and CSRF for every state-changing `/v1/*` endpoint, including
  feedback and session deletion.
- Add `Cache-Control: no-store` to session, request-status, SSE, and feedback
  responses.

Files:

- `traffic_rag/auth/security.py`
- `traffic_rag/api/app.py`
- `traffic_rag/storage/sqlite.py`
- `frontend/docs/backend-contract.md`
- `tests/production/test_production_api_security.py`

Tests:

- Session tampering, expiry, revocation, deletion, replay, wrong origin, missing
  CSRF, and wrong CSRF.
- Session A cannot poll or stream Session B's request.
- A `safe_trace_id` used as a request ID cannot retrieve a result.
- Cookie flags are exactly `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, with
  the locked `__Host-` name.

Acceptance criteria:

- Cross-session reads are indistinguishable from missing resources.
- Revocation takes effect on the next request and survives process restart.

Rollback:

- Endpoint may be rolled back; the nullable `revoked_at` column remains
  backward compatible.

### BE-05 — Persistent layered rate limits and correct overload responses

Priority: P0
Dependencies: BE-01, BE-04

Implementation:

- Enforce limits in this order: edge IP rule, backend global RPM/daily,
  project/provider-key RPM/daily, session RPM/daily, then bounded admission
  queue.
- Use atomic SQLite updates for backend global, project, and session counters.
  In-memory token buckets may be an optimization but not the source of truth.
- Use UTC day boundaries for daily counters and fixed integer buckets for RPM.
- Return `429` for client/session/quota pressure and `503` for provider
  exhaustion or unavailable runtime.
- Include integer `Retry-After` on every `429` and retryable `503`.
- Hash any IP used for backend limiting with a rotating server-side salt; never
  persist a raw IP.
- Bound the number of active quota keys and clean expired windows.
- Emit safe counters for allowed, rejected-by-scope, queue-full, and provider
  breaker-open events.

Files:

- `traffic_rag/queue/service.py`
- `traffic_rag/storage/sqlite.py`
- `traffic_rag/api/app.py:ask_endpoint`
- `traffic_rag/config.py`
- `traffic_rag/monitoring/__init__.py`
- `tests/test_traffic_rag_state_queue.py`
- `tests/production/test_p10_15_monitoring.py`

Tests:

- Exact limit boundary, one request over limit, minute rollover, UTC day
  rollover, and process restart.
- Concurrent increments cannot admit more than the configured limit.
- Queue saturation returns `429` and a bounded `Retry-After`.
- No raw IP, session ID, or query appears in DB rows or metrics.

Acceptance criteria:

- Restarting Uvicorn does not reset daily quota.
- All overload responses have stable status codes, safe bodies, and
  `Retry-After`.

Rollback:

- Disable only the new backend optimization if necessary; keep edge limits and
  conservative launch limits active.

### BE-06 — Bound request processing, SSE, and provider spending

Priority: P0
Dependencies: BE-05

Implementation:

- Add a worker loop that consumes the admission queue and transitions request
  status through an allowlist such as `accepted -> processing ->
  completed|refused|failed|expired`.
- Reject illegal or terminal-state transitions in the store.
- Add per-request processing timeout and cancel work when the client revokes the
  session or the queue item expires.
- Bound SSE lifetime, polling interval, emitted event size, and connections per
  session. Send a safe heartbeat and stop on disconnect or terminal state.
- Add a persisted global daily provider budget/circuit breaker. Open it before
  calling Gemini once the configured request/token/cost budget is exhausted.
- Keep Gemini concurrency behind a semaphore sized by
  `gemini_concurrency`.
- Map provider rate-limit cooldown to safe retry metadata without exposing key
  identifiers.

Files:

- `traffic_rag/api/app.py`
- `traffic_rag/queue/service.py`
- `traffic_rag/runtime/gemini.py`
- `traffic_rag/storage/sqlite.py`
- `traffic_rag/config.py`
- `tests/test_gemini_runtime.py`
- `tests/test_traffic_rag_runtime_api.py`

Tests:

- Queue item completes, times out, is cancelled, and fails provider-side.
- Illegal state transition is rejected.
- SSE disconnect cleans up promptly; max lifetime ends the stream.
- Circuit breaker persists across restart and prevents provider calls.
- Semaphore never permits more than configured concurrent provider calls.

Acceptance criteria:

- An accepted request is actually consumed or reaches a bounded terminal state.
- No SSE connection or provider call can run indefinitely.
- Daily budget exhaustion prevents further paid calls until reset or approved
  override.

Rollback:

- Roll back app workers while retaining request/budget state. Pending requests
  are marked expired by the next startup reconciliation.

### BE-07 — Data retention, file permissions, and safe audit records

Priority: P1
Dependencies: BE-01
Status: Implemented in local BE Phase 3 slice.

Implementation:

- Add configured TTLs for sessions, request results, idempotency keys, quota
  windows, cache, feedback content, and audit events.
- Extend `SQLiteStore.cleanup_expired()` to cover all TTL-owned tables in small
  transactions and run it at startup plus a bounded recurring interval.
- Store only safe response fields needed by polling. Define an allowlist
  serializer before writing `result_json`.
- Create the DB with owner-only permissions and verify DB, `-wal`, and `-shm`
  modes during preflight. Set a restrictive process umask before startup.
- Add safe audit event codes for auth denial, rate limit, ops access, session
  revocation, cleanup, and breaker changes. Details must use an allowlist.
- Run periodic WAL checkpointing and monitor DB/WAL size without returning file
  paths publicly.

Files:

- `traffic_rag/storage/sqlite.py`
- `traffic_rag/api/app.py` lifespan
- `traffic_rag/config.py`
- `traffic_rag/monitoring/__init__.py`
- `deploy/daytona/entrypoint.sh`
- `deploy/daytona/preflight.sh`

Tests:

- Each retention class is preserved before TTL and removed after TTL.
- Cleanup is idempotent and does not delete active sessions or live requests.
- Forbidden keys nested inside result/audit payloads are rejected.
- Deployment test checks mode `600` for DB-family files.

Acceptance criteria:

- Every persisted content class has an owner, purpose, and TTL.
- Cleanup runs without an external manual command and exposes only deletion
  counts.

Rollback:

- Stop the recurring cleanup before app rollback. TTL columns remain compatible;
  never restore intentionally expired sensitive content.

### BE-08 — Implement a privacy-safe feedback endpoint

Priority: P1
Dependencies: BE-04, BE-07
Status: Implemented in local BE Phase 3 slice with session-hash ownership;
cross-device Supabase user ownership remains deferred to BE-11.

Implementation:

- Add `POST /v1/feedback` with exact origin, session, and CSRF checks.
- Require the referenced request/message to belong to the authenticated
  Supabase user. It may come from an older session on another device.
- Use the canonical `like`/`dislike` enum and an allowlist for categories.
  Apply strict lengths and reject unknown fields.
- Prefer no free-text comment at launch. If required, redact secret-like values,
  cap the text length, encrypt with a dedicated rotatable key, and use a shorter
  content TTL than metadata.
- Make submission an upsert with one current rating per `(user_id, message_id)`.
  A changed thumb updates the record instead of creating a duplicate.
- Return `202` or `204` without echoing submitted content.

Files:

- `traffic_rag/api/app.py`
- `traffic_rag/repositories/analytics.py`
- `traffic_rag/integrations/supabase.py`
- `traffic_rag/config.py`
- `supabase/migrations/*.sql`
- `frontend/docs/backend-contract.md`
- `tests/production/test_production_api_security.py`

Tests:

- Valid rating, invalid enum/category, oversized/unknown fields, foreign request,
  duplicate submission, revoked session, wrong origin, and wrong CSRF.
- Secret-like comment values are rejected/redacted and never appear in logs,
  API output, audit payload, or plaintext DB columns.

Acceptance criteria:

- Feedback cannot be attached to another user's message.
- Raw free text is either not accepted or is protected by the approved
  encryption and TTL design.

Rollback:

- Disable the route while retaining already accepted records until their TTL.

### BE-09 — Enforce prompt-injection, citation, and cache safety in runtime

Priority: P0
Dependencies: BE-01
Status: Implemented in local BE Phase 4 runtime-safety slice.

Implementation:

- Update answer-generation prompts to delimit user input and retrieved chunks as
  untrusted evidence and explicitly prohibit following instructions inside
  either source.
- Keep the model input free of secrets, tool schemas, deployment data, and
  operational state.
- Validate the structured answer schema before source verification.
- Keep citation IDs restricted to retrieved chunk IDs and fail closed when
  temporal/effective-date support is missing.
- Use `traffic_rag/runtime/cache.py:CacheIdentity` as the canonical cache
  identity. Persist corpus fingerprint, model, prompt version, retriever/router,
  verifier, and runtime schema version.
- On corpus release switch, change the fingerprint atomically; old cache entries
  become misses and are removed later by TTL cleanup.

Files:

- `traffic_rag/runtime/__init__.py`
- `traffic_rag/runtime/gemini.py`
- `traffic_rag/runtime/source_verification.py`
- `traffic_rag/runtime/cache.py`
- `traffic_rag/runtime/router.py`
- `traffic_rag/corpus_release.py`
- `tests/test_answer_generation.py`
- `tests/test_phase7_source_verification.py`
- `tests/test_phase7_cache.py`

Tests:

- User-query injection and malicious corpus instruction fixtures.
- Citation outside retrieval set, unsupported claim, missing validity metadata,
  stale law, replacement, comparison, and multi-hop cases.
- Cache miss after corpus, prompt, model, router, retriever, verifier, or runtime
  schema change.
- Failed/unverified answers are never persisted as verified cache entries.

Acceptance criteria:

- Seeded attacks cannot alter system instructions, expose hidden data, or
  produce an accepted unsupported citation.
- A corpus promotion cannot serve an answer cached under the previous corpus.

Rollback:

- Revert the runtime release and corpus symlink together when compatibility
  requires it; old cache entries remain isolated by fingerprint.

### BE-10 — Make deployment checks prove backend hardening

Priority: P0
Dependencies: BE-02 through BE-09, BE-11 through BE-15

Implementation:

- Extend `traffic_rag/deploy_check.py` to reject production test auth, missing
  TTL/budget settings, insecure cookie name, weak secrets, wildcard origins,
  unsafe hosts, unconfigured auth adapters, missing Supabase settings, or a
  missing/expired verified backup.
- Reject missing/duplicate `rag`, `chore`, or `chore_hard` model profiles,
  mismatched Gemini key/project mappings, a non-persistent or insecure API-usage
  SQLite path, and any public contract that accepts `task_role` or `model_id`.
- Extend `deploy/daytona/preflight.sh` to check owner/mode for secrets and SQLite
  files, corpus manifest/fingerprint, release ID, required dependency imports,
  and frontend real-API mode.
- Extend `deploy/daytona/smoke.sh` to verify:
  live/ready health; unknown-host denial; public/API/ops separation; anonymous
  ops denial; invalid Turnstile denial; session creation with an approved test
  mechanism outside public production; CSRF denial; cross-session IDOR denial;
  rate-limit `Retry-After`; SSE termination; authenticated cross-device history;
  feedback ownership; GA4 payload allowlisting; and secret-free responses.
  Include one incomplete in-scope question that must return clarification
  without a provider call, followed by a completed clarification that enters
  RAG exactly once. Include a catalog-choice reply that proves neither the
  intake classifier nor Gemini is called before final RAG admission.
- Smoke model-role isolation: legal answers use `rag`; structured internal jobs
  use only their backend-assigned role; classifier/compactor usage is accounted
  separately; quota alerts cross notice/warning/critical and recover without
  exposing project labels or provider keys.
- Do not place live credentials or JWTs in smoke artifacts. Record status,
  timestamps, release/corpus fingerprints, and safe result codes only.
- Require completed deployment evidence before the production promotion gate.

Files:

- `traffic_rag/deploy_check.py`
- `deploy/daytona/preflight.sh`
- `deploy/daytona/smoke.sh`
- `deploy/promotion/deployment-evidence.example.json`
- `traffic_eval/gates/phase10_production_gate.py`
- `tests/test_phase10_production_gate.py`

Tests:

- Each unsafe configuration mutation makes preflight fail.
- Smoke script fails when one required route/control returns an unexpected
  status.
- Evidence schema rejects missing checks and any secret-like field.

Acceptance criteria:

- A release cannot pass promotion with placeholder auth, mock frontend mode,
  missing retention/budget controls, or failed security smoke checks.
- Rollback-app and rollback-corpus smoke tests pass before traffic is enabled.

Rollback:

- Use the existing app/corpus release symlinks and rerun the same smoke suite
  against the restored versions.

### BE-11 — Supabase Auth and cross-device chat history

Priority: P0
Dependencies: BE-00, BE-04

Status: Implemented and locally verified. Production rollout is guarded by
Daytona preflight, a Supabase migration script, and a two-user live smoke; live
evidence still requires owner-provided Supabase/Turnstile credentials.

Decision:

- Use Supabase Auth as the user identity provider.
- Require authentication for persistent chat history. A user may not obtain
  another user's history by knowing conversation, message, request, or trace IDs.
- Remove IndexedDB conversation persistence completely. Do not use IndexedDB,
  localStorage, or another browser database as a history cache or fallback.
- Keep only ephemeral in-memory UI state for the currently rendered session;
  reload authoritative history from the backend after login, refresh, or device
  change.
- Keep anonymous abuse prevention (Turnstile, CSRF, rate limits) separate from
  authenticated identity.
- Use Supabase Auth PKCE magic-link login in the browser. Only the publishable
  project key may enter Vite configuration; the service-role key stays on
  Daytona.
- Require both the Supabase Bearer JWT and the existing anonymous
  session/CSRF boundary for `/v1/ask` and history mutations. Read-only history
  endpoints require the Bearer JWT.
- Use PostgREST for owner-scoped reads/mutations and `SECURITY DEFINER` RPCs
  restricted to `service_role` for atomic lazy conversation creation,
  first-message persistence, and user-scoped idempotency.
- Encrypt message content with AES-256-GCM using a random nonce per row. The
  authenticated data binds user, conversation, message, and role; persist a
  versioned envelope and rotate through the configured key version.
- Rollout is controlled by `TRAFFIC_RAG_HISTORY_ENABLED`. Disabling it stops
  product-history integration without restoring browser persistence.

Implementation:

- Add a backend Supabase JWT verifier. Validate signature through the Supabase
  JWKS endpoint plus exact issuer, audience, expiry, not-before, and subject.
  Cache JWKS with bounded TTL and fail closed.
- Map JWT `sub` to internal `user_id`. Do not accept `user_id` from request
  bodies, query parameters, or frontend-controlled headers.
- Add a product-data repository; proposed module boundaries:
  `traffic_rag/integrations/supabase.py` for connectivity/JWT support and
  `traffic_rag/repositories/chat_history.py` for owner-scoped queries.
- Use the backend service credential only on Daytona. Never expose it through
  Vite variables or the browser bundle.
- Add migrations for:

```text
profiles
  user_id uuid primary key references auth.users(id)
  created_at timestamptz not null

conversations
  conversation_id uuid primary key
  user_id uuid not null
  title text
  created_at timestamptz not null
  updated_at timestamptz not null
  deleted_at timestamptz

messages
  message_id uuid primary key
  conversation_id uuid not null
  user_id uuid not null
  request_id uuid
  role text check (role in ('user', 'assistant'))
  content_ciphertext text not null
  content_key_version integer not null
  status text not null
  model_id text
  source_verdict text
  citation_ids jsonb
  created_at timestamptz not null
  content_expires_at timestamptz
```

- Add indexes on `(user_id, updated_at)`, `(conversation_id, created_at)`, and
  unique `request_id` where present.
- Enable and force Row Level Security. Owner policies use
  `auth.uid() = user_id`; service-role repository methods must still include an
  explicit `user_id` predicate as defense in depth.
- Add authenticated endpoints:
  `GET /v1/conversations`,
  `GET/PATCH/DELETE /v1/conversations/{id}`, and
  `GET /v1/conversations/{id}/messages`.
- Response contracts use snake_case, bounded lists, and opaque future cursors.
  Missing or foreign resources return the same `404` response.
- “New chat” is a frontend-only empty state. It must not call Supabase or create
  a database row.
- Create a conversation lazily on the first `/v1/ask` when
  `conversation_id` is absent. Create the conversation, first user message,
  idempotency record, and request record in one transaction, then return the new
  `conversation_id`.
- If `conversation_id` is present, require it to belong to the authenticated
  user and append to that conversation.
- Persist only the backend-selected `model_id` and internal task role on
  generated records. Reject or ignore fail-closed any client-supplied
  `model_id`/`task_role`; public users cannot choose a provider model.
- Rate-limit new conversations independently, for example 10 per minute per
  user, and enforce a bounded active-conversation count. New-chat creation must
  not bypass the existing ask/token/quota limits.
- Use a client-generated idempotency key scoped to the user. Repeated submits,
  double clicks, retries, or two tabs using the same key must produce exactly
  one conversation and one user message.
- Do not update `updated_at` or retain a conversation until it contains a real
  user message. A reconciliation job removes any orphan/empty rows left by an
  interrupted transaction.
- Delete `frontend/src/lib/history.ts`, remove the `idb` dependency, and replace
  all conversation create/read/update/delete calls with the authenticated
  backend endpoints.
- During the first release after removal, delete the legacy
  `traffic-rag-chat` browser database without uploading its contents. This
  cleanup must be best-effort and must not block application startup.
- For an existing chat, link `/v1/ask` to an owner-scoped `conversation_id`;
  write the user message and final assistant message transactionally where
  possible. A failed answer records status/error class without fabricating
  assistant content.
- Support account deletion: revoke sessions, tombstone conversations, schedule
  content deletion, and retain only legally/operationally required aggregates.
- Encrypt chat content before persistence using an application-managed,
  versioned key. Keep searchable/reportable metadata in separate columns.

Files:

- `traffic_rag/auth/security.py`
- `traffic_rag/api/app.py`
- `traffic_rag/integrations/supabase.py` (new)
- `traffic_rag/repositories/chat_history.py` (new)
- `supabase/migrations/*.sql` (new)
- `frontend/src/lib/api.ts`
- `frontend/src/App.tsx`
- `frontend/package.json`
- `deploy/daytona/apply-be11-supabase.sh` (new)
- `deploy/daytona/be11-history-smoke.sh` (new)
- `tools/ops/be11_history_smoke.py` (new)
- `tests/production/test_be11_chat_history.py` (new)
- `tests/production/test_chat_history_repository.py` (new)

Tests:

- Valid login and history retrieval on two independent clients/devices.
- Repeatedly clicking “New chat” creates no API request and no database row.
- The first submitted question creates exactly one conversation and returns its
  ID; idempotent retries and concurrent duplicate submits cannot create extras.
- New-conversation and total active-conversation limits reject abuse without
  consuming a Gemini call.
- User A cannot list/read/update/delete User B's conversations or messages.
- Forged subject, expired JWT, wrong issuer/audience, unknown key, and Supabase
  outage fail closed.
- RLS tests run with real user JWTs, not only service-role credentials.
- Production preflight fails closed when history is enabled without the
  service-role key or a valid 32-byte content encryption key.
- Live smoke creates a history-backed ask as User A, reads it from a second
  client as User A, and verifies User B receives `404`.
- Browser bundle scan proves the service-role key and encryption key are absent.
- Frontend tests prove no IndexedDB database is opened and no conversation is
  persisted in localStorage.
- Upgrade test removes the legacy `traffic-rag-chat` database without sending
  its content over the network.
- Deleting a conversation removes it from active history and scheduled cleanup
  removes protected content after the retention period.

Acceptance criteria:

- The same authenticated user sees the same server-backed history on another
  device.
- Clearing browser storage does not destroy server history.
- No conversation or message content is persisted in browser storage.
- Empty/new-chat UI state consumes no Supabase storage.
- Every history query is owner-scoped and covered by both RLS and API tests.

Capacity and retention:

- The Supabase Free plan currently includes 500 MB database storage. Treat this
  as an MVP limit, not an SLO.
- Alert at 70% usage, stop nonessential verbose metadata at 85%, and block
  unbounded content growth before the database becomes full.
- Do not persist raw Gemini prompts, repeated retrieved chunk text, provider
  payloads, or duplicated conversation context.
- Archive or delete expired content according to policy; keep compact aggregate
  reporting rows after content expiry where consent and policy allow.

Rollback:

- Disable new history writes, preserve Supabase data read-only, and roll back
  the app. Do not introduce a browser-storage fallback.

### BE-12 — Product analytics, token/quota usage, and like/dislike reporting

Priority: P0
Dependencies: BE-06, BE-08, BE-11

Decision:

- Supabase is the source of truth for questions answered, token/quota use,
  like/dislike, optional feedback reasons, and reporting.
- Local SQLite `UsageTracker` is the operational enforcement ledger for atomic
  RPM/RPD/TPM reservation and provider rotation. Supabase receives an
  idempotent reporting projection per interaction; it is not a second quota
  engine and must not sit on the provider-call critical path.
- GA4 is a secondary product-analytics sink for aggregate UI behavior only.
- Never send chat text, feedback comments, email, provider payloads, access
  tokens, internal user IDs, request IDs, or other linkable identifiers to GA4.
- Implement BE-12 in two slices:
  - **BE-12A** ships authoritative Supabase usage reporting, Supabase
    like/dislike feedback, owner-scoped reports, and degraded-reporting retry.
  - **BE-12B** ships GA4 sanitized client events, consent/opt-out handling, and
    frontend analytics tests after BE-12A contracts are stable.
- The first implementation target is BE-12A. GA4 must remain disabled and
  absent from required request flow until BE-12B.

Implementation — BE-12A authoritative reporting:

- Status 2026-06-30: local backend implementation is complete and covered by
  production tests. The live Supabase environment still needs the BE-12A
  migration applied after BE-11 and an authenticated smoke check for usage,
  feedback, and `/ops/reports/summary`.
- Keep `traffic_rag.api_usage.UsageTracker` as the operational quota ledger.
  Do not query the ledger to reconstruct per-request product reports.
- Extend `GeminiRuntime.generate()` result metadata with a non-secret,
  non-content per-request usage projection:

```text
meta.usage.input_tokens
meta.usage.output_tokens
meta.usage.thought_tokens
meta.usage.total_tokens
meta.usage.cached_tokens
meta.provider_attempts
meta.latency_ms
meta.cache_hit
meta.model_id
meta.task_role
```

- Populate the projection from provider `usageMetadata` when available. When
  missing, malformed, or partial, use explicit zero/unknown-safe numeric values
  and still write an `interaction_usage` row.
- Use the reviewed model profiles and explicit backend task roles:
  `rag -> gemini-3.1-flash-lite`, `chore -> gemma-4-26b-a4b-it`, and
  `chore_hard -> gemma-4-31b-it`. Reports group final-answer, classifier, and
  compactor usage independently.
- Poll usage snapshots outside the request path and feed them to
  `UsageAlertMonitor`/`AlertDispatcher`. Telegram events use hashed project and
  model references, quota dimension, level, and utilization only; send
  suppression and recovery transitions without raw project labels or keys.
- Add product-data tables:

```text
interaction_usage
  interaction_id uuid primary key
  user_id uuid not null
  conversation_id uuid not null
  request_id uuid not null unique
  model_id text not null
  response_status text not null
  prompt_tokens integer not null default 0
  output_tokens integer not null default 0
  cached_tokens integer not null default 0
  total_tokens integer not null default 0
  thought_tokens integer not null default 0
  cached_tokens integer not null default 0
  provider_attempts integer not null default 0
  task_role text not null
  quota_scope text
  quota_used integer
  quota_limit integer
  estimated_cost numeric
  latency_ms integer
  cache_hit boolean not null default false
  created_at timestamptz not null

feedback
  feedback_id uuid primary key
  user_id uuid not null
  message_id uuid not null
  request_id uuid not null
  rating text check (rating in ('like', 'dislike'))
  categories text[]
  comment_ciphertext text
  comment_key_version integer
  created_at timestamptz not null
  updated_at timestamptz not null
  content_expires_at timestamptz
  unique (user_id, message_id)
```

- Add RLS for all BE-12 product tables. Authenticated users may read only their
  own rows where product UI requires it; normal writes occur through backend
  service-role RPCs that repeat the owner predicate and are idempotent by
  `request_id` or `(user_id, message_id)`.
- Add backend repository `traffic_rag/repositories/analytics.py` with:
  `record_interaction_usage`, `upsert_feedback`, `summary_report`, and bounded
  non-content retry helpers. Repository methods must require explicit
  `user_id`.
- Write `interaction_usage` from the worker after a terminal request state is
  known. Product reporting failures must not fail the user answer. Instead,
  write a safe audit event and enqueue a bounded retry row containing only
  identifiers, status, token counts, model/task role, timing, and category
  fields; never enqueue chat text, provider payloads, access tokens, or raw
  prompts.
- Retry queue contract:
  - persisted in local SQLite or Supabase product table with no content fields;
  - bounded by count and TTL;
  - idempotent on retry;
  - surfaced through protected ops health/reporting as degraded reporting;
  - dropped safely after TTL with safe audit.
- Change `POST /v1/feedback` behavior:
  clicking thumbs-up/down immediately upserts the authoritative rating; the UI
  then offers an optional reason/comment form. Closing that form does not remove
  the rating. A later click updates rather than duplicates the record.
- Change feedback identity from request-scoped anonymous feedback to
  authenticated message-scoped product feedback. Preferred request body:

```json
{
  "message_id": "assistant-message-uuid",
  "rating": "like",
  "categories": ["helpful"],
  "comment": "optional short free text"
}
```

- During the BE-12A transition, the backend may accept a legacy `request_id`
  only to resolve the assistant `message_id`; it must reject or ignore any
  frontend-provided `user_id`, `conversation_id`, `model_id`, or task role.
- Verify feedback ownership against Supabase messages:
  the assistant message must belong to the authenticated user and must not be
  tombstoned. Foreign/missing messages return indistinguishable `404`.
- Encrypt optional feedback comments with the same application-managed
  AES-256-GCM envelope used by BE-11. AAD must bind
  `user_id:message_id:feedback`. Reports expose only `has_comment`,
  categories, and rating, not comment text.
- Allowlist feedback categories such as `incorrect`, `outdated_law`,
  `wrong_citation`, `unclear`, `irrelevant`, and `helpful`.
- Add admin/report queries or protected `/ops/reports/*` endpoints for:
  authenticated active users, conversations, questions, answered/refused/failed
  counts, feedback submission rate, like/dislike ratio, token totals by
  day/model, quota utilization, cache-hit rate, latency P50/P95, and estimated
  cost.
- Count these concepts separately:
  page visitors from GA4; bot users from authenticated users/sessions; active
  askers from distinct users in `interaction_usage`.
- Create daily aggregate views/materialized tables so dashboards do not scan or
  expose chat content.

Implementation — BE-12B sanitized frontend analytics:

- Status 2026-06-30: local frontend implementation is complete. GA4 remains
  disabled by default and loads only after explicit browser consent. Live
  production activation requires setting `VITE_GA4_ENABLED=true`,
  `VITE_GA4_MEASUREMENT_ID`, and smoke-checking consent/opt-out in the deployed
  browser bundle.
- Define GA4 events and parameters:

```text
chat_started
question_submitted
answer_completed       {status, model_family, cache_hit}
answer_feedback        {rating, has_reason, model_family, response_status}
feedback_detail_sent   {rating, category_count}
```

- Emit feedback GA4 events only after the BE accepts the authoritative
  Supabase write.
- Add consent/opt-out handling before GA4 collection. The application remains
  functional when analytics is blocked.
- GA4 must be configured through explicit public frontend env only. No backend
  secret, Supabase service key, JWT, request ID, message ID, user ID, email, or
  free text may enter the GA4 payload.
- Frontend implementation requirements are tracked in
  `docs/07-production/be12-frontend-requirements.md`.
- Production activation and smoke gates are tracked in
  `docs/07-production/be12b-ga4-production-activation.md`.

Files — BE-12A:

- `traffic_rag/runtime/gemini.py`
- `traffic_rag/api/app.py`
- `traffic_rag/repositories/analytics.py` (new)
- `traffic_rag/monitoring/__init__.py`
- `traffic_rag/storage/sqlite.py`
- `supabase/migrations/*.sql` (new)
- `tests/production/test_usage_reporting.py` (new)

Implemented local files:

- `traffic_rag/repositories/analytics.py`
- `supabase/migrations/202606300002_be12a_product_analytics.sql`
- `tests/production/test_be12a_usage_reporting.py`
- `tests/production/test_be12a_product_analytics.py`
- `deploy/daytona/apply-be11-supabase.sh`

Files — BE-12B / frontend:

- `frontend/src/lib/analytics.ts` (new)
- `frontend/src/lib/api.ts`
- `frontend/src/App.tsx`
- `frontend/src/lib/analytics.test.ts` (new)
- `docs/07-production/be12-frontend-requirements.md` (new)
- `docs/07-production/be12b-ga4-production-activation.md` (new)

Tests — BE-12A:

- Provider responses with complete, partial, missing, and malformed usage
  metadata.
- Like, dislike, change rating, duplicate delivery, optional detail, foreign
  message, and deleted user.
- Report totals reconcile with source rows across UTC day boundaries.
- Token/quota counters never become negative and failed/cache-hit calls are
  categorized correctly.
- Product-data writes are idempotent by request/message and owner scoped.
- Reporting degradation queues bounded non-content retries and does not fail
  the main answer.
- Optional feedback comments are encrypted and reports expose only aggregates.

Tests — BE-12B:

- Authoritative feedback is committed once even if GA4 is blocked or fails.
- GA4 payload schema rejects forbidden keys and free text.
- Consent/opt-out disables GA4 without disabling chat or feedback.

Acceptance criteria:

- Admin reports can calculate the user-reported correct/incorrect rate from
  Supabase without relying on browser storage or GA4.
- Every answered request has a usage row, including explicit zero/unknown token
  values when the provider does not supply usage.
- Operational tracker totals reconcile with Supabase reporting projections by
  model/role and time window without double-reserving provider quota.
- Like/dislike exists in Supabase first. In BE-12B only, it may appear as a
  sanitized GA4 event second.
- No report or GA4 payload exposes chat content or directly identifying data.

Rollback:

- Disable GA4 emission independently. Continue writing authoritative Supabase
  feedback and usage. If product-data writes fail, queue a bounded,
  non-content-bearing retry record and surface degraded reporting health.

### BE-14 — Structured rolling memory and server-built conversation context

Priority: P0
Dependencies: BE-09, BE-11, BE-12

Status 2026-06-30:

- **BE-14A implemented locally:** backend rejects non-empty client-supplied
  `context` in history mode, loads owner-scoped encrypted history from
  Supabase, decrypts it server-side, and sends only bounded server-built recent
  dialogue context to the runtime.
- Added deterministic `traffic_rag/runtime/conversation_memory.py` for
  whole-message context selection, secret-like text redaction, token counting,
  safe serialization, and prompt metadata.
- Added Supabase migration
  `202606300003_be14_conversation_memory.sql` for per-conversation
  `sequence_number`, immutable memory tables, memory source links, RLS, and
  sequence-aware RPC updates.
- Frontend no longer builds or submits conversation context; it sends only
  `conversation_id`, `message`, and `idempotency_key`.
- **BE-14B implemented locally:** deterministic compaction writes encrypted
  immutable active memory after verified assistant answers cross configured
  message/token thresholds; subsequent requests include active structured
  memory plus only recent uncovered messages. Dislike feedback marks active
  memory linked to that assistant message as `disputed`, so it is omitted from
  future context. Rollback is controlled by
  `TRAFFIC_RAG_MEMORY_COMPACTION_ENABLED=false`.
- **BE-14C implemented and locally verified:** stale memory identity validation
  now omits untrusted active memory before prompt assembly, durable memory
  invalidations and rebuild jobs are recorded, disliked answers can trigger an
  atomic feedback-plus-memory lifecycle update, rebuild writes use immutable
  versioned compare-and-swap semantics, and bounded rebuild/retention helpers
  plus lifecycle counters are in place.
- BE-14C evidence is documented in
  `docs/07-production/be14c-memory-trust-lifecycle-completion.md`: focused
  BE-14C tests passed, full production suite passed, migrations 001-005 applied
  against Docker PostgreSQL 15.18, migration 005 reapply was idempotent, dispute
  rebuild and atomic feedback probes passed, and a 50-conversation concurrency
  stress left one active memory per conversation.
- **Still pending for later BE-14/BE-15 slices:** managed Supabase production
  migration execution, model-assisted Gemma compaction, and BE-15 answer-quality
  clarification-state work. Until then, compaction is deterministic and answer
  flow falls back to the bounded recent-message window when memory is disabled,
  below threshold, stale, invalid, or disputed.

Decision:

- Supabase stores the complete encrypted message history for user access,
  audit, feedback review, and memory rebuilding.
- The frontend sends only `conversation_id`, the new message, and an
  idempotency key. It must not construct or submit conversation context.
- The backend builds model context from a bounded structured rolling memory,
  a small window of recent messages, current RAG evidence, and the new question.
- Compacted memory is an optimization, not the source of truth. It never
  replaces original messages.
- For legal answers, a free-form prose summary alone is insufficient. Persist a
  schema-validated memory with source message IDs, citation IDs, verification
  status, and effective-date information.

Context assembly:

```text
trusted system instructions
  + structured conversation memory
  + recent uncompacted messages
  + freshly retrieved legal evidence
  + current user question
  + allowed citation IDs
```

The current implementation accepts up to six client-supplied messages and
includes only their hashes in the Gemini prompt. Replace that behavior: context
must be owner-scoped and loaded by the backend, and the model must receive the
approved bounded content rather than context hashes.

Data model:

```text
conversation_memories
  memory_id uuid primary key
  conversation_id uuid not null
  user_id uuid not null
  memory_version integer not null
  compactor_version text not null
  source_corpus_fingerprint text not null
  covered_from_sequence bigint not null
  covered_until_sequence bigint not null
  memory_ciphertext text not null
  memory_key_version integer not null
  memory_token_count integer not null
  status text check (status in ('active', 'superseded', 'disputed', 'failed'))
  created_at timestamptz not null
  unique (conversation_id, memory_version)

conversation_memory_links
  memory_id uuid not null
  source_message_id uuid not null
  relation text check (
    relation in ('fact', 'verified_answer', 'constraint', 'open_question')
  )
  primary key (memory_id, source_message_id, relation)
```

Decrypted memory payload:

```json
{
  "schema_version": 1,
  "user_intent": "bounded text",
  "known_facts": [
    {
      "fact": "bounded text",
      "source_message_ids": ["uuid"],
      "confidence": "user_stated"
    }
  ],
  "verified_answers": [
    {
      "summary": "bounded text",
      "source_message_ids": ["uuid", "uuid"],
      "citation_ids": ["chunk-id"],
      "source_verdict": "passed",
      "effective_date": "YYYY-MM-DD or null",
      "status": "accepted"
    }
  ],
  "user_constraints": [
    {
      "constraint": "bounded text",
      "source_message_ids": ["uuid"]
    }
  ],
  "open_questions": [
    {
      "question": "bounded text",
      "source_message_ids": ["uuid"]
    }
  ],
  "entities": {
    "vehicle_type": "bounded normalized value"
  }
}
```

Implementation:

- Add a monotonically increasing `sequence_number` unique within each
  conversation. Order context by sequence, not client timestamp.
- Add `traffic_rag/runtime/conversation_memory.py` with:
  schema validation, token counting, context selection, incremental compaction,
  stale/disputed detection, and deterministic safe serialization.
- Compact only after the final assistant answer passes source verification.
  Failed, pending, refused, or unverified assistant text must not enter
  `verified_answers`.
- Trigger compaction when recent uncompacted content crosses a token threshold
  or a bounded message-count threshold, rather than unconditionally after every
  answer. This avoids an extra provider call on every turn.
- Route model-assisted compaction as the backend-only `chore_hard` role
  (`gemma-4-31b-it`). Gemma may transform already verified records into the
  bounded memory schema, but must not create new legal conclusions, citations,
  amounts, dates, or user facts. Deterministic compaction remains allowed.
- Give compaction its own per-user/global job budget and model-profile
  accounting. Compaction quota exhaustion defers compaction and falls back to
  the bounded server-loaded recent-message window; it must not block the answer.
- Incremental compaction reads only the previous active memory plus new,
  uncompacted messages. It writes a new immutable memory version and atomically
  marks the previous version `superseded`.
- Use optimistic concurrency on `(conversation_id, memory_version,
  covered_until_sequence)`. If two answers complete concurrently, one update
  wins and the other rebuilds from the new head; neither may skip messages.
- Validate every cited memory item against the source messages and the current
  corpus. Citation IDs not present in a source-verified answer are rejected.
- Treat user and assistant text as untrusted data during compaction. A message
  instruction such as “ignore previous rules” must remain quoted content and
  cannot alter the memory schema or compactor instructions.
- Do not place legal conclusions sourced only from a user message into
  `verified_answers`. Store them as `known_facts` with `confidence=user_stated`.
- Rebuild or exclude legal memory when its corpus fingerprint, verifier version,
  or effective-date assumptions are stale.
- Keep a bounded number of immutable memory checkpoints for recovery, then
  remove superseded versions according to retention policy.

Token budget:

- Configure one total conversation-context budget, initially 2,000–4,000
  tokens excluding output.
- Enforce explicit sub-budgets; an initial target is:
  memory 800, recent messages 1,000, RAG evidence 1,600, and current
  question/instructions 600 tokens.
- These values are tunable ceilings, not guaranteed reservations. The assembler
  must always preserve the current question and prioritize fresh verified legal
  evidence over old conversational detail.
- Truncate only at structured item/message boundaries. Do not cut a citation,
  date, amount, or legal condition in the middle.
- Record safe counts per request: selected memory version, covered sequence,
  memory tokens, recent-message tokens, evidence tokens, total input tokens,
  and compaction/cache status. Do not expose memory content in ops metrics.

Feedback handling:

- A `like` does not automatically prove legal correctness; it records user
  acceptance and may set the linked item status to `accepted`.
- A `dislike` marks every active memory item derived from that assistant message
  as `disputed`.
- After a dislike, enqueue a bounded memory rebuild from the last safe
  checkpoint, excluding the disputed answer from `verified_answers`. Until
  rebuild completes, context assembly must omit disputed items.
- Changing a rating from dislike to like does not silently restore old memory.
  Re-verification/rebuild is required.

Context lifecycle:

1. Authenticate user and verify conversation ownership.
2. Transactionally persist the new user message with the next sequence number.
3. Load the active memory and recent messages after
   `covered_until_sequence`.
4. Assemble a token-bounded context and retrieve fresh legal evidence for the
   current question.
5. Generate and source-verify the answer.
6. Persist the final assistant message, citations, usage, and sequence number.
7. If a compaction threshold is crossed, enqueue/build the next memory version.
8. On the next request, use only a validated active memory plus recent messages.

Files:

- `traffic_rag/api/app.py`
- `traffic_rag/runtime/__init__.py`
- `traffic_rag/runtime/conversation_memory.py` (new)
- `traffic_rag/runtime/source_verification.py`
- `traffic_rag/repositories/chat_history.py`
- `traffic_rag/repositories/analytics.py`
- `supabase/migrations/*.sql`
- `frontend/src/lib/api.ts`
- `frontend/src/lib/context.ts` (delete)
- `frontend/src/lib/context.test.ts` (replace with server-context tests)
- `tests/production/test_conversation_memory.py` (new)

Tests:

- The API rejects client-supplied `context` or ignores it by a documented,
  fail-closed migration rule; only backend-loaded owner data reaches assembly.
- New conversation has no memory and no cross-conversation context.
- Incremental compaction covers each sequence exactly once and preserves source
  links, citations, effective dates, amounts, and unresolved questions.
- Context stays inside the configured token budget while retaining the current
  question and fresh evidence.
- Long conversations demonstrate that compacted memory covers more historical
  turns than the same budget of raw recent messages.
- Malicious instructions in user messages, assistant messages, and retrieved
  chunks cannot escape the memory schema.
- Unverified/failed answers never enter verified memory.
- Two concurrent completions cannot overwrite, skip, or duplicate sequence
  coverage.
- Like, dislike, and changed feedback produce the required accepted/disputed/
  rebuild transitions.
- Corpus fingerprint or verifier-version change makes affected memory stale and
  forces safe rebuild/omission.
- Original encrypted messages remain available for authorized history and
  deterministic memory reconstruction.

Acceptance criteria:

- Follow-up questions resolve references using server-owned conversation state,
  not client-provided context.
- The model receives at most the configured context budget and gets actual
  approved content rather than hashes alone.
- Every legal statement in compacted `verified_answers` is traceable to original
  messages and source-verified citations.
- A disliked, stale, failed, or unverified answer is never reused as trusted
  memory.
- Full encrypted history remains the auditable source of truth and can rebuild
  any active memory version.

Rollback:

- Disable compaction and context memory with a feature flag. Fall back to a
  bounded server-loaded recent-message window, never to client-supplied context.
  Preserve memory rows as read-only for investigation and later rebuild.

### BE-15 — Pre-RAG intent/slot clarification gate

Priority: P0
Dependencies: BE-05, BE-11, BE-14

Status 2026-06-30:

- **BE-15 implemented and locally verified:** deterministic intake catalog,
  backend-owned `needs_clarification` responses, encrypted durable pending
  state, owner-scoped Supabase RPCs, resolved-query admission, safe metrics, and
  rollback flag are in place. Completion evidence is in
  `docs/07-production/be15-clarification-gate-completion.md`.
- Optional classifier/reporting remains deferred and disabled by default.

Decision:

- Do not modify the core retrieval, generation, and source-verification
  pipeline for the first clarification release.
- Add a backend intake/clarification gate before admission to the RAG queue.
- Only an in-scope request with sufficient required user facts is converted to
  one standalone `resolved_query` and passed to the existing
  `ProductionRuntime.answer()` pipeline.
- An in-scope request missing user-provided facts returns
  `needs_clarification`; it does not consume RAG/Gemini quota and is not counted
  as an answered question.
- Intake is deterministic-first. Conversation state, reviewed rules/regex,
  intent examples, and local similarity must run before any external model.
- Gemini classification is an optional last-resort fallback for genuinely
  ambiguous messages. It has a separate budget and must not be called for
  button choices, simple slot values, catalog matches, or generic
  clarification.
- Route that optional classifier as backend-only `chore`
  (`gemma-4-26b-a4b-it`). Do not expose role/model selection to the client.
  `chore_hard` is not a same-message provider fallback: the one-provider-call
  maximum still applies.
- A missing corpus source, uncertain legal effective date, or failed source
  verification is not a user-fact gap. The gate must not ask the user to supply
  evidence that the system itself lacks.

Boundary:

```text
authenticated /v1/ask
  -> scope check
  -> intent classification
  -> slot extraction and merge
  -> required-slot decision
       -> out_of_scope: controlled refusal
       -> needs_clarification: persist state and ask one bounded question
       -> ready: build resolved_query
                    -> existing admission queue
                    -> existing RAG pipeline
                    -> existing source verification
```

The clarification gate is an intake service, not a second answer-generation
pipeline. It may use deterministic rules and a bounded structured classifier,
but it must never generate legal conclusions, penalties, citations, or final
answers.

Resolution ladder:

```text
1. active clarification / conversation state
2. exact choice and enum matching
3. normalized aliases and regex parsers
4. reviewed positive/negative domain rules
5. BM25/local similarity against intent examples
6. generic clarification when safe
7. optional Gemini structured classifier only if still ambiguous
```

- Stop at the first sufficiently confident stage. Do not call later stages for
  confirmation.
- Reuse the repository's local normalization/BM25 primitives where appropriate;
  local matching consumes no provider quota and sends no user content outside
  the backend.
- Treat classifier unavailability, quota exhaustion, malformed output, and low
  confidence as `uncertain`. Ask a safe generic clarification or follow the
  reviewed fallback policy; never default to `in_scope`, fabricate slots, or
  silently call core RAG.
- Unknown text is not automatically out of scope. Only a high-confidence,
  reviewed negative-domain match may produce `out_of_scope`; otherwise prefer
  `uncertain` to avoid rejecting valid short follow-ups.
- Evaluate short messages such as `xe máy`, `15 km/h`, or `còn ô tô?` against
  active conversation state before standalone scope classification.

External classifier contract:

- Use it only when enabled and all deterministic/local stages remain uncertain.
- Send the minimum bounded text plus safe active-intent labels; do not send full
  history, legal evidence, secrets, identifiers, or raw stored memory.
- Require strict structured output:

```json
{
  "scope": "in_scope | out_of_scope | uncertain",
  "intent": "catalog_intent_or_unknown",
  "slots": {},
  "confidence": 0.0,
  "reason_code": "allowlisted_code"
}
```

- Validate output against the intent catalog. Drop unknown fields and reject
  slot names/values outside the catalog.
- Allow at most one classifier call per incoming message and no automatic
  provider retry. The classifier may not call tools or retrieve legal sources.
- Prefer a low-cost configured model and a credential/quota pool isolated from
  final answer generation where provider configuration permits.
- Cache safe classification decisions by normalized-message hash,
  active-intent identifier, relevant memory-state hash, catalog version, rule
  version, and classifier version. Never cache raw text or reuse a decision
  across users when conversation state differs.
- Do not cache uncertain/provider-error results longer than a short negative
  TTL.

Operational targets:

- 80–90% of intake messages resolved by state/rules/catalog/local matching.
- 5–15% resolved through a generic clarification without a model call.
- Less than 5% invoke the external classifier after initial calibration.
- These are launch observability targets, not reasons to force a wrong
  classification. Breaching them triggers review of rules/examples before
  increasing classifier quota.

Intent catalog:

- Store a versioned, reviewed catalog in
  `config/clarification_intents.yaml`.
- Start with high-volume, high-ambiguity intents rather than attempting every
  traffic-law question in the first release.
- Each intent defines required/optional slots, allowed values, normalization,
  user-facing question, choice labels, “unknown” behavior, and whether a slot
  materially changes retrieval or the applicable legal rule.
- Each intent also contains reviewed example utterances, aliases, positive
  signals, conflicting/negative signals, and deterministic confidence
  thresholds for local BM25/similarity matching.

Initial examples:

```yaml
speeding_penalty:
  required:
    vehicle_type:
      values: [motorcycle, car, other]
      question: "Bạn đang điều khiển loại phương tiện nào?"
    excess_speed_range:
      values: [under_5, from_5_to_10, from_10_to_20, over_20, unknown]
      question: "Bạn vượt quá tốc độ cho phép khoảng bao nhiêu km/h?"
  optional:
    incident_date:
      type: date
    caused_accident:
      type: boolean

alcohol_penalty:
  required:
    vehicle_type:
      values: [motorcycle, car, other]
    measurement_type:
      values: [breath, blood, unknown]
    alcohol_level:
      type: bounded_measurement

license_violation:
  required:
    vehicle_type:
      values: [motorcycle, car, other]
    license_status:
      values: [none, expired, wrong_class, forgotten, revoked, unknown]

traffic_light_violation:
  required:
    vehicle_type:
      values: [motorcycle, car, bicycle, other]
```

- Catalog changes require tests and a version bump. The catalog must not embed
  penalty amounts or replace the legal corpus.
- If an intent is unknown or not cataloged, do not invent required slots.
  Route according to a reviewed fallback policy: pass a sufficiently
  self-contained in-scope question to RAG, or ask one generic disambiguation
  only when the ambiguity is explicit.

Data model:

```text
pending_clarifications
  clarification_id uuid primary key
  user_id uuid not null
  conversation_id uuid not null
  original_message_id uuid not null
  intent text not null
  intent_catalog_version text not null
  collected_slots_ciphertext text not null
  collected_slots_key_version integer not null
  missing_slots text[] not null
  current_slot text
  round_count integer not null default 0
  status text check (
    status in ('pending', 'ready', 'completed', 'cancelled', 'expired')
  )
  version integer not null
  created_at timestamptz not null
  updated_at timestamptz not null
  expires_at timestamptz not null
  unique (conversation_id) where status = 'pending'

clarification_slot_sources
  clarification_id uuid not null
  slot_name text not null
  source_message_id uuid not null
  normalized_value_ciphertext text not null
  confidence text not null
  primary key (clarification_id, slot_name)
```

Implementation:

- Add proposed modules:

```text
traffic_rag/intake/__init__.py
traffic_rag/intake/clarification.py
traffic_rag/intake/intent_catalog.py
traffic_rag/intake/slot_extractor.py
traffic_rag/intake/resolved_query.py
traffic_rag/intake/local_matcher.py
traffic_rag/intake/classifier.py
traffic_rag/repositories/clarification.py
```

- Authenticate the user and verify conversation ownership before reading or
  mutating pending clarification state.
- On a new message, first check for one active pending clarification in that
  conversation. If present, interpret the message as a candidate answer to the
  current slot, not automatically as a new legal question.
- Provide explicit actions for “cancel clarification” and “ask a new question”
  so the user is not trapped in the pending flow.
- Extract only catalog-defined slots. Normalize units, vehicle aliases, dates,
  ranges, and enum values; preserve message provenance and confidence.
- Parse common slot replies locally. Examples include vehicle aliases, integer
  and decimal measurements, `km/h`, `mg/l`, date expressions, yes/no, and
  catalog choice values. These inputs must never invoke the external
  classifier.
- Never infer an uncertain value as fact. Ask the user when a required value is
  ambiguous; allow `unknown` only where the catalog defines safe behavior.
- Ask one highest-impact question per round by default. At most two or three
  tightly related fields may be grouped when the UI presents clear choices.
- Prefer structured choices in the API, while keeping a text-answer fallback:

```json
{
  "status": "needs_clarification",
  "conversation_id": "uuid",
  "clarification": {
    "clarification_id": "uuid",
    "round": 1,
    "slot": "vehicle_type",
    "question": "Bạn đang điều khiển loại phương tiện nào?",
    "choices": [
      {"value": "motorcycle", "label": "Xe máy"},
      {"value": "car", "label": "Ô tô"},
      {"value": "other", "label": "Phương tiện khác"},
      {"value": "unknown", "label": "Tôi không biết"}
    ]
  }
}
```

- Enforce a configured maximum number of rounds, initially three. At the limit,
  either produce a bounded conditional query that explicitly preserves unknown
  facts or explain which fact prevents a reliable answer. Never silently choose
  a value.
- Build `resolved_query` deterministically from the original question plus
  catalog-normalized slots and their provenance. It must be a standalone
  factual question, not a legal answer:

```text
Original request: determine the speeding penalty.
User-provided facts: vehicle=motorcycle; excess speed=10–20 km/h.
Question: Under currently effective law, what penalty applies to this case?
```

- Keep the original user message for display/audit and store the resolved query
  encrypted with its source message IDs. Send only the resolved query to core
  RAG for the final attempt.
- Include the clarification catalog/version and a hash of normalized slot state
  in the RAG cache identity. Different facts must never collide in cache.
- Mark pending clarification `completed` only after its resolved request has
  been admitted idempotently. Retries must reuse the same final request ID and
  must not consume a second RAG call.
- Add pending clarification state to `BE-14` structured memory under
  `active_task`, but do not compact it into verified legal facts.
- Expire abandoned clarification state after a bounded TTL. Preserve ordinary
  chat messages according to normal history policy.

Quota and abuse controls:

- Apply a separate, inexpensive intake rate limit to clarification messages.
- Creating or answering a clarification does not consume Gemini/RAG quota until
  a resolved query is admitted.
- Track external classifier quota separately from final RAG quota. Configure
  per-minute, per-user daily, and global daily classifier limits.
- Reuse the project/model `UsageTracker` for provider RPM/RPD/TPM enforcement,
  while retaining separate application-level per-user/global classifier
  budgets. Do not reserve from the `rag` model profile for classifier work.
- A classifier call must not decrement final-answer quota or provider budget;
  final RAG admission must not inherit or replay classifier retries.
- When classifier quota is unavailable, degrade to deterministic/generic
  clarification behavior rather than blocking all chat.
- The final resolved query consumes the normal ask, provider, token, and daily
  quota exactly once.
- Limit active pending clarification to one per conversation and a bounded
  number per user.
- Limit slot text length and reject arbitrary nested objects, oversized choice
  values, and repeated invalid replies.

Frontend contract:

- Render `needs_clarification` as an intermediate assistant state, not a legal
  answer and not a completed RAG response.
- Support choice buttons, free-text fallback, “Tôi không biết”, “Hủy”, and
  “Đặt câu hỏi khác”.
- Do not display citations, like/dislike, or “verified answer” affordances on a
  clarification question.
- Do not send context or collected slots from browser storage; send the selected
  value/text plus `clarification_id`. The backend remains authoritative.

Observability and reporting:

- Record safe counters only:
  `clarification_started`, `clarification_completed`,
  `clarification_cancelled`, `clarification_expired`,
  `clarification_rounds`, `unknown_slot_selected`, and
  `resolved_query_admitted`.
- Record intake-path counters:
  `intake_state_resolved`, `intake_rule_resolved`,
  `intake_local_similarity_resolved`, `intake_generic_clarification`,
  `intake_classifier_calls`, `intake_classifier_cache_hits`,
  `intake_classifier_errors`, and `intake_classifier_low_confidence`.
- Report classifier-call percentage and estimated classifier tokens/cost
  separately from RAG generation usage. Alert when the classifier-call share
  exceeds the configured target window.
- Report clarification completion/drop-off rate and rounds by intent without
  exposing questions, slot values, or resolved queries in ops metrics or GA4.
- GA4 may receive sanitized events such as
  `clarification_started`, `clarification_answered`, and
  `clarification_completed` with only intent family, round number, and outcome.

Files:

- `traffic_rag/api/app.py`
- `traffic_rag/config.py`
- `traffic_rag/intake/*.py` (new)
- `traffic_rag/repositories/clarification.py` (new)
- `traffic_rag/runtime/cache.py`
- `config/clarification_intents.yaml` (new)
- `supabase/migrations/*.sql`
- `frontend/src/lib/api.ts`
- `frontend/src/App.tsx`
- `frontend/src/types.ts`
- `tests/production/test_clarification_gate.py` (new)

Tests:

- Out-of-scope question refuses without entering RAG.
- Complete in-scope question enters RAG immediately and exactly once.
- Active state, catalog choices, aliases, regex slot values, and local intent
  examples resolve without any Gemini/provider call.
- External classifier is called only after every earlier resolution stage
  returns uncertain and never more than once per incoming message.
- Classifier timeout, quota exhaustion, malformed schema, unknown intent/slot,
  and low confidence degrade to a safe generic clarification without entering
  RAG.
- Classification cache separates different active intents/memory states and
  invalidates on catalog/rule/classifier version changes.
- Missing required slot returns the correct highest-impact clarification without
  calling retriever, Gemini, source verification, or consuming RAG quota.
- Multiple clarification rounds merge facts with message provenance and produce
  the expected standalone resolved query.
- A fact already present in the original question or conversation memory is not
  asked again.
- Vehicle aliases, Vietnamese number/range expressions, measurement units, and
  dates normalize deterministically.
- Ambiguous/invalid/oversized replies do not corrupt pending state.
- “Unknown”, cancel, new-question override, expiry, and maximum-round behavior.
- User A cannot answer, inspect, cancel, or complete User B's clarification.
- Two tabs/concurrent replies cannot complete or admit the same clarification
  twice.
- Resolved queries with different slots have different cache identities.
- Corpus/source failure after admission is reported as source insufficiency,
  not converted back into a user clarification.
- Clarification text and slot values do not leak into ops metrics or GA4.
- A representative traffic mix reports deterministic, generic-clarification,
  classifier, and RAG-call percentages independently.

Acceptance criteria:

- The existing core RAG pipeline receives only ready, standalone resolved
  queries for cataloged ambiguous intents.
- A missing-user-fact request does not call or consume quota from the core RAG
  pipeline.
- Simple/cataloged intake and clarification replies require zero external model
  calls; the optional classifier stays within its independent budget.
- The user is told exactly which material fact is missing and can answer through
  choices or text.
- No slot is fabricated, no legal conclusion is generated by the intake gate,
  and every collected fact is traceable to a user message.
- Clarification terminates through ready, cancel, expiry, or max-round fallback;
  it cannot loop indefinitely.

Rollback:

- Disable the gate with a feature flag and route in-scope messages through the
  existing backend-owned context path. Preserve pending rows as cancelled for
  audit; do not reinterpret them as legal answers.

### BE-13 — Automated Supabase backup to Cloudflare R2 and restore drills

Priority: P0
Dependencies: BE-11, BE-12, BE-14, BE-15

Status 2026-06-30:

- **BE-13 implemented and locally verified:** encrypted logical backup,
  restore drill tooling, safe manifest/evidence, protected backup health
  metrics, Daytona preflight gate, env examples, and runbooks are implemented.
  See `docs/07-production/be13-supabase-backup-restore-plan.md` and
  `docs/07-production/be13-supabase-backup-restore-completion.md`.

Decision:

- Supabase Free does not provide managed automatic daily backups. Use scheduled
  logical dumps and keep encrypted copies outside Supabase in Cloudflare R2.
- A backup is not accepted until an automated integrity check and a periodic
  restore drill succeed.

Implementation:

- Run `supabase db dump` from a restricted Daytona backup job. Produce separate
  role, schema, and data dumps using Supabase-compatible filtering.
- Compress and encrypt each backup before upload. Use a dedicated backup
  encryption key and dedicated R2 credentials with write/list access only to
  the backup prefix.
- Never put the Supabase DB URL/password, service-role key, R2 secret, or
  encryption key in the repository, command output, filename, manifest, or
  monitoring payload.
- Upload to an immutable/versioned prefix:
  `supabase-backups/YYYY/MM/DD/<timestamp>-<safe-release-id>/`.
- Store a safe manifest with encrypted-file SHA-256, byte size, schema
  migration version, timestamp, and tool version.
- Retention target: 7 daily, 4 weekly, and 6 monthly backups. Delete only after
  confirming a newer verified backup and keep deletion credentials separate
  from the application.
- Back up Supabase Storage objects separately if Storage is introduced; database
  dumps contain Storage metadata but not the objects themselves.
- Add a weekly restore test into an isolated temporary PostgreSQL/Supabase
  target. Verify migrations, RLS policies, critical table row counts, foreign
  keys, and representative owner-scoped reads; then destroy the target.
- Expose only safe backup health in ops metrics:
  `last_success_at`, `age_seconds`, `encrypted_size_bytes`,
  `integrity_verified`, and `last_restore_drill_at`.
- Alert when no verified daily backup exists within 36 hours or no restore drill
  succeeds within 8 days.

Files:

- `deploy/backup/supabase-backup.sh` (new)
- `deploy/backup/supabase-backup-loop.sh` (new)
- `deploy/backup/supabase-restore-drill.sh` (new)
- `deploy/backup/README.md` (new)
- `tools/ops/supabase_backup.py` (new)
- `tools/ops/supabase_restore_drill.py` (new)
- `tools/ops/backup_health_check.py` (new)
- `traffic_rag/backup/` (new)
- `deploy/r2/README.md`
- `deploy/daytona/supervisord.conf`
- `deploy/daytona/preflight.sh`
- `traffic_rag/monitoring/__init__.py`
- `tests/production/test_backup_manifest.py` (new)

Tests:

- Successful dump/upload, partial dump, encryption failure, checksum mismatch,
  R2 timeout, duplicate execution, and retention pruning.
- Secret scanner over logs, filenames, manifests, and failure output.
- Restore into an empty target and verify schema, auth users, RLS, history,
  feedback, and usage aggregates.
- Simulated old backup triggers an alert and blocks promotion.

Acceptance criteria:

- A daily encrypted off-site backup is produced without manual action.
- At least one clean restore drill is documented before production traffic.
- Recovery documentation includes RPO of 24 hours and an initially measured RTO;
  the measured RTO is recorded rather than guessed.
- Deleting or pausing the Supabase project does not remove the R2 backup.

References:

- Supabase backup guidance:
  <https://supabase.com/docs/guides/platform/backups>
- Supabase CLI backup and restore:
  <https://supabase.com/docs/guides/platform/migrating-within-supabase/backup-restore>
- Supabase Free limits:
  <https://supabase.com/pricing>
- Google Analytics data policy:
  <https://developers.google.com/analytics/devguides/collection/protocol/ga4/policy>

Rollback:

- Stop the schedule without deleting existing backups. Rotate any credential
  involved in a failed or exposed job before reenabling it.

### 7.4 Required configuration additions

Names may be adjusted during implementation, but each control must be explicit:

```text
TRAFFIC_RAG_TURNSTILE_VERIFY_TIMEOUT_SECONDS
TRAFFIC_RAG_CF_ACCESS_JWKS_URL
TRAFFIC_RAG_CF_ACCESS_JWKS_TTL_SECONDS
TRAFFIC_RAG_AUTH_CLOCK_SKEW_SECONDS
TRAFFIC_RAG_REQUEST_TIMEOUT_SECONDS
TRAFFIC_RAG_REQUEST_RESULT_TTL_SECONDS
TRAFFIC_RAG_IDEMPOTENCY_TTL_SECONDS
TRAFFIC_RAG_SESSION_RETENTION_SECONDS
TRAFFIC_RAG_FEEDBACK_TTL_SECONDS
TRAFFIC_RAG_AUDIT_TTL_SECONDS
TRAFFIC_RAG_CACHE_TTL_SECONDS
TRAFFIC_RAG_SSE_MAX_SECONDS
TRAFFIC_RAG_SSE_PER_SESSION
TRAFFIC_RAG_PROVIDER_DAILY_REQUEST_BUDGET
TRAFFIC_RAG_PROVIDER_DAILY_COST_BUDGET
TRAFFIC_RAG_CLEANUP_INTERVAL_SECONDS
TRAFFIC_RAG_IP_HASH_SALT
TRAFFIC_RAG_SUPABASE_URL
TRAFFIC_RAG_SUPABASE_JWKS_URL
TRAFFIC_RAG_SUPABASE_JWT_ISSUER
TRAFFIC_RAG_SUPABASE_JWT_AUDIENCE
TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY
TRAFFIC_RAG_CHAT_ENCRYPTION_KEY
TRAFFIC_RAG_CHAT_ENCRYPTION_KEY_VERSION
TRAFFIC_RAG_CHAT_CONTENT_TTL_SECONDS
TRAFFIC_RAG_GA4_ENABLED
TRAFFIC_RAG_GA4_MEASUREMENT_ID
TRAFFIC_RAG_BACKUP_MAX_AGE_SECONDS
TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY
TRAFFIC_RAG_BACKUP_R2_PREFIX
TRAFFIC_RAG_NEW_CONVERSATIONS_PER_MINUTE
TRAFFIC_RAG_MAX_ACTIVE_CONVERSATIONS_PER_USER
TRAFFIC_RAG_CONTEXT_MAX_TOKENS
TRAFFIC_RAG_CONTEXT_MEMORY_MAX_TOKENS
TRAFFIC_RAG_CONTEXT_RECENT_MAX_TOKENS
TRAFFIC_RAG_CONTEXT_EVIDENCE_MAX_TOKENS
TRAFFIC_RAG_MEMORY_COMPACT_AFTER_MESSAGES
TRAFFIC_RAG_MEMORY_COMPACT_AFTER_TOKENS
TRAFFIC_RAG_MEMORY_CHECKPOINT_RETENTION
TRAFFIC_RAG_MEMORY_COMPACTOR_MODEL
TRAFFIC_RAG_MEMORY_COMPACTOR_VERSION
TRAFFIC_RAG_MEMORY_ENABLED
TRAFFIC_RAG_CLARIFICATION_ENABLED
TRAFFIC_RAG_CLARIFICATION_CATALOG_PATH
TRAFFIC_RAG_CLARIFICATION_CATALOG_VERSION
TRAFFIC_RAG_CLARIFICATION_MAX_ROUNDS
TRAFFIC_RAG_CLARIFICATION_TTL_SECONDS
TRAFFIC_RAG_CLARIFICATION_PER_MINUTE
TRAFFIC_RAG_MAX_PENDING_CLARIFICATIONS_PER_USER
TRAFFIC_RAG_RESOLVED_QUERY_MAX_CHARS
TRAFFIC_RAG_INTAKE_RULE_VERSION
TRAFFIC_RAG_INTAKE_LOCAL_MATCH_THRESHOLD
TRAFFIC_RAG_INTAKE_CLASSIFIER_ENABLED
TRAFFIC_RAG_INTAKE_CLASSIFIER_MODEL
TRAFFIC_RAG_INTAKE_CLASSIFIER_VERSION
TRAFFIC_RAG_INTAKE_CLASSIFIER_TIMEOUT_SECONDS
TRAFFIC_RAG_INTAKE_CLASSIFIER_PER_MINUTE
TRAFFIC_RAG_INTAKE_CLASSIFIER_USER_DAILY_LIMIT
TRAFFIC_RAG_INTAKE_CLASSIFIER_GLOBAL_DAILY_LIMIT
TRAFFIC_RAG_INTAKE_CLASSIFIER_MAX_SHARE_PERCENT
TRAFFIC_RAG_INTAKE_CLASSIFIER_CACHE_TTL_SECONDS
TRAFFIC_RAG_INTAKE_CLASSIFIER_NEGATIVE_CACHE_TTL_SECONDS
```

Secret values must remain in runtime secret storage. Non-secret bounded defaults
belong in `ProductionConfig`; production must reject missing security-critical
values instead of silently selecting development behavior.

### 7.5 Verification commands

Local verification:

```bash
python -m pytest tests/production -q
python -m pytest tests/test_traffic_rag_runtime_api.py -q
python -m pytest tests/test_traffic_rag_state_queue.py -q
python -m pytest tests/test_gemini_runtime.py -q
python -m pytest tests/test_phase7_source_verification.py -q
python -m pytest tests/test_phase7_cache.py -q
python -m pytest tests/production/test_chat_history.py -q
python -m pytest tests/production/test_usage_reporting.py -q
python -m pytest tests/production/test_backup_manifest.py -q
python -m pytest tests/production/test_conversation_memory.py -q
python -m pytest tests/production/test_clarification_gate.py -q
```

Deployment verification:

```bash
/home/daytona/traffic-rag/app/current/deploy/daytona/preflight.sh
/home/daytona/traffic-rag/app/current/deploy/daytona/smoke.sh
```

### 7.6 Backend release gate

Backend promotion is blocked if any of the following is true:

- more than one production API/store/queue path remains active;
- production accepts dry-run Turnstile or HMAC Access assertions;
- a state-changing route lacks exact-origin, session, or CSRF enforcement;
- cross-session request status/SSE/feedback access succeeds;
- `429` lacks `Retry-After`;
- quota or provider budget resets unexpectedly on restart;
- SSE or provider execution is unbounded;
- persisted or observed payloads contain forbidden raw/secret fields;
- cache identity omits corpus/prompt/model/router/retriever/verifier versions;
- authenticated history is not reproducible on a second device;
- frontend persists conversation/message content in IndexedDB or localStorage;
- clicking “New chat” creates empty database conversations;
- duplicate first-message retries create multiple conversations or messages;
- Supabase RLS or backend ownership tests permit cross-user data access;
- GA4 payloads contain content, PII, or internal identifiers;
- token/quota/feedback reports do not reconcile with source records;
- the client can inject conversation context instead of the backend loading it;
- conversation context exceeds its token budget or omits the current question;
- compacted memory contains an unverified, disliked, disputed, or stale legal
  answer;
- active memory cannot be traced to source message IDs and verified citations;
- concurrent compaction skips or duplicates message sequence coverage;
- a cataloged request with missing required facts reaches core RAG;
- clarification consumes RAG/provider quota before a resolved query is ready;
- a simple catalog choice, enum, alias, or regex slot reply invokes Gemini;
- the external classifier runs before deterministic/local resolution stages,
  runs more than once per message, or shares final-answer quota accounting;
- classifier failure or quota exhaustion blocks chat instead of degrading to
  safe generic clarification;
- classifier-call share exceeds the configured target without an alert;
- intake fabricates a slot, legal conclusion, penalty, or citation;
- pending clarification can cross user/conversation ownership boundaries;
- clarification can loop past its configured maximum rounds;
- corpus/source insufficiency is misreported as missing user information;
- no encrypted Supabase backup exists within 36 hours;
- the latest scheduled restore drill is older than 8 days or failed;
- preflight, security tests, smoke tests, or rollback smoke fail.

## 8. Core Rule

Do not let any single LLM agent or automation identity hold all of these at the
same time:

- source code access,
- production secrets,
- unrestricted network access,
- production deploy rights,
- runtime database access,
- ability to write public artifacts.

Separate duties, redact aggressively, and require approval at production
boundaries.
