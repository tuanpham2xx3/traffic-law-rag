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

- `traffic_rag/runtime.py`
- `research/source_verification.py`
- `research/phase8_router.py`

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
- [ ] Keep conversation history local-only unless a future backend storage design
      has explicit security review.

Relevant files:

- `frontend/src/lib/api.ts`
- `frontend/src/lib/history.ts`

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

- `ingestion/cli.py`
- `chunking/__main__.py`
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

- `traffic_rag/runtime.py`
- `research/source_verification.py`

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

- `research/phase8_router.py`
- `research/retriever_runtime.py`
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

- `traffic_rag/runtime.py`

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

- `traffic_rag/runtime.py`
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
10. Expand deployment preflight/smoke checks for the above.

## 7. Core Rule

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
