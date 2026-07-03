# Traffic-RAG Production Launch Campaign Plan

Date: 2026-07-03

Status: `draft_for_execution / vercel_fe_first_candidate / repo_blockers_patched`

Related docs:

- `docs/07-production/traffic-rag-production-deployment-architecture.md`
- `docs/07-production/traffic-rag-phase-10-production-execution-plan.md`
- `docs/07-production/be-live-readiness-blockers-2026-06-30.md`
- `frontend/docs/backend-contract.md`
- `frontend/docs/frontend-requirements.md`
- `deploy/daytona/README.md`
- `config/env-templates/production.env.template`

## 1. Campaign objective

Prepare the system for real production by checking the full backend, frontend,
deployment configuration, third-party resources, admin/ops surfaces, and
security posture before exposing real users.

The current preferred rollout direction is:

1. Deploy the frontend to Vercel with the real custom domain first.
2. Point the Vercel build to a controlled backend API base.
3. Run the backend locally or on a private/pre-production origin for deep
   end-to-end testing.
4. Move the backend to the real VPS only after all FE-BE, security, data,
   backup, and observability gates pass.

This plan intentionally updates the earlier Phase 10 deployment assumption.
Earlier docs selected "FastAPI serves frontend dist through Cloudflare Tunnel".
The new campaign candidate is "Vercel serves frontend; FastAPI serves API and
ops only". Both are viable, but they have different cookie, CORS, Turnstile,
DNS, and rollback implications.

## 2. Current architecture snapshot

Frontend:

- React + Vite + TypeScript under `frontend/`.
- Build command: `npm run build`.
- Test commands: `npm run lint`, `npm run test`, `npm run test:e2e`,
  `npm run test:e2e:auth`, optional `npm run test:e2e:analytics`.
- Main API client: `frontend/src/lib/api.ts`.
- Public routes: `/`, `/chat`, `/chat/:conversationId`,
  `/chat/:conversationId/sources/:citationId`, `/login`, `/history`.
- Ops preview detection exists in `frontend/src/lib/routes.ts`, but `/ops/*`
  is not a public frontend route.

Backend:

- FastAPI app factory: `traffic_rag/api/app.py`.
- Uvicorn entrypoint: `traffic_rag/api/main.py`.
- Production config: `traffic_rag/config.py`.
- Deployment preflight: `traffic_rag/deploy_check.py`.
- Main public API routes:
  - `GET /health/live`
  - `GET /health/ready`
  - `POST /v1/session`
  - `POST /v1/ask`
  - `GET /v1/requests/{request_id}`
  - `GET /v1/requests/{request_id}/events`
  - `POST /v1/feedback`
  - `GET /v1/plans`
  - `GET /v1/account/plan`
  - `POST /v1/promotions/validate`
  - `POST /v1/billing/checkout`
  - `POST /v1/citations/resolve`
  - conversation/history/export/rename/delete endpoints.
- Protected ops routes:
  - `/ops/health`
  - `/ops/metrics`
  - `/ops/api-usage`
  - `/ops/commercial/*`
  - `/ops/reports/summary`

Security already present in code:

- Exact host routing for public/API/ops hostnames.
- CORS with `allow_credentials=true`.
- Exact `Origin` check for state-changing calls.
- Turnstile verification on `/v1/session`.
- HttpOnly Secure `__Host-traffic_rag_session` cookie.
- CSRF token required on state-changing session calls.
- Supabase JWT verification for authenticated user features.
- Cloudflare Access JWT verification for ops.
- Body-size guard, queue limits, quota limits, SSE connection limits.
- Production config fails closed for docs, workers, hostnames, runtime, and
  deployment mode.

## 3. Critical FE-BE contract risks for Vercel-first

### 3.1 Domain and cookie model

Backend currently sets:

```text
cookie: __Host-traffic_rag_session
Secure: true
HttpOnly: true
SameSite: lax
Path: /
```

This is acceptable when the frontend and API are same-site, for example:

```text
Frontend: https://hoidapgiaothong.pqt69.site
API:      https://apihoidapgiaothong.pqt69.site
```

This is risky or broken for cross-site preview testing, for example:

```text
Frontend: https://some-preview.vercel.app
API:      https://apihoidapgiaothong.pqt69.site
```

Reason: `SameSite=Lax` cookies are not reliable for cross-site API requests and
SSE. Therefore the first production-like Vercel test should use the real custom
domain, not a random `vercel.app` preview domain, unless backend cookie policy
is deliberately changed and retested.

Decision for this campaign:

- Use a custom FE domain on the same registrable site as the API when possible.
- Keep `SameSite=Lax` for launch if same-site custom domain is used.
- Do not switch to `SameSite=None` casually; it increases CSRF exposure and
  must be paired with the existing strict Origin + CSRF checks and browser
  regression tests.

### 3.2 Required frontend build env on Vercel

Vercel production env should contain only browser-safe values:

```text
VITE_TRAFFIC_RAG_API_BASE=https://apihoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_MOCK=false
VITE_DEV_AUTH_BYPASS=false
VITE_TURNSTILE_SITE_KEY=<public-site-key>
VITE_SUPABASE_URL=https://<project-ref>.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=<publishable-key>
VITE_GA4_ENABLED=false
VITE_GA4_MEASUREMENT_ID=
```

Forbidden in Vercel env:

- Gemini keys.
- Supabase service-role key.
- Supabase DB URL/password.
- R2 secret/access credentials.
- Turnstile secret key.
- session signing secret.
- Telegram token/chat ID.
- Cloudflare Access private values.
- backup encryption key.

### 3.3 Required backend env changes for Vercel-first

If Vercel serves the public frontend host, backend still needs to know that
public host for CORS, Origin, and Turnstile hostname validation:

```text
TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site
TRAFFIC_RAG_API_HOST=apihoidapgiaothong.pqt69.site
TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site
TRAFFIC_RAG_ALLOWED_ORIGIN=https://hoidapgiaothong.pqt69.site
```

Current `ProductionConfig.validate()` requires:

```text
allowed_origin == https://{public_host}
```

That is good for a single production custom domain. It means temporary Vercel
preview domains will fail exact-origin checks unless the backend config is
changed for that environment.

### 3.4 Turnstile hostname

`POST /v1/session` verifies Turnstile with:

```text
expected_action=chat_session
expected_hostname=config.public_host
```

The Cloudflare Turnstile widget and backend must agree on the exact production
frontend hostname. A Vercel preview hostname is a separate hostname and should
not be mixed into production unless explicitly configured as a staging
environment.

### 3.5 API and SSE transport

Frontend uses:

- `fetch(..., credentials: 'include')` for API calls.
- `EventSource(..., { withCredentials: true })` for SSE.
- `PATCH /v1/conversations/{conversation_id}` for rename.
- Bearer Supabase access token in memory for authenticated features.
- CSRF token returned by `/v1/session` for state-changing calls.

Production browser smoke must prove:

- `/v1/session` sets the session cookie.
- `/v1/ask` sends cookie + CSRF and returns `202`.
- `/v1/requests/{id}/events` receives SSE with credentials.
- conversation rename succeeds cross-origin. Current backend CORS allows only
  `GET`, `POST`, and `DELETE`; `PATCH` must be added before Vercel split
  deployment or rename will fail preflight.
- session expiry and recovery do not trap the user.
- 401, 403, 429, and 503 are handled cleanly.

Implementation note, 2026-07-03:

- `traffic_rag/api/app.py` now includes `PATCH` in CORS `allow_methods`.
- `tests/production/test_production_api_security.py` covers `PATCH`
  preflight, allowed origin, allowed method, and required request headers for
  conversation rename.

### 3.6 Ops dashboard split-host risk

`frontend/src/main.tsx` renders `OpsUsageDashboard` when the browser host is
`VITE_TRAFFIC_RAG_OPS_HOST` or when the path is `/ops-preview`.

`OpsUsageDashboard` calls `getApiUsage()`, and `getApiUsage()` currently fetches
relative path:

```text
/ops/api-usage
```

This is correct only when the ops UI is actually served from the ops host that
is routed to backend/Cloudflare Access. If `/ops-preview` is opened on the
Vercel public frontend domain, the request will hit Vercel's origin instead of
the backend ops host unless a deliberate rewrite/proxy exists.

Decision for this campaign:

- Do not expose `/ops-preview` on the public Vercel domain as a real admin
  surface.
- Prefer serving ops UI from `opshoidapgiaothong.pqt69.site` behind Cloudflare
  Access, or change `getApiUsage()` to explicitly use an ops API base and test
  it as a separate admin release.
- Add a browser smoke that verifies public Vercel `/ops/*` does not bypass
  backend Access controls.

Implementation note, 2026-07-03:

- `frontend/src/lib/routes.ts` now treats `/ops-preview` as an ops surface only
  on local preview hosts: `localhost`, `127.0.0.1`, and `[::1]`.
- `frontend/src/lib/routes.test.ts` covers public/custom/Vercel-like hosts so
  they do not render the ops surface through `/ops-preview`.
- `frontend/src/lib/api.test.ts` verifies `getApiUsage()` remains same-origin
  `/ops/api-usage` even when `VITE_TRAFFIC_RAG_API_BASE` is configured.

### 3.7 Supabase OAuth redirect risk

Frontend uses Supabase PKCE and redirects Google OAuth to:

```text
window.location.origin
```

Before production smoke, Supabase and Google OAuth must allow the exact
production frontend origin. If Vercel preview environments are used, their
origins must be added only to a staging Supabase project or explicitly approved
preview configuration.

## 4. Third-party resources inventory

Mandatory:

- Cloudflare DNS/TLS/WAF for production domains.
- Cloudflare Turnstile for public session creation.
- Cloudflare Access for `opshoidapgiaothong.pqt69.site`.
- Supabase Auth and database for Google login, history, analytics/feedback,
  memory, clarification, and commercial state.
- Gemini API key pool for generation.
- Cloudflare R2 private bucket for corpus release sync and backups.
- Telegram private alert channel.

Optional / controlled:

- GA4 only when `VITE_GA4_ENABLED=true` and user consent is given.
- Commercial billing endpoint exists but provider webhook currently returns
  `billing_provider_unavailable`; real payment provider integration must be
  treated as a separate release gate.

Must not be called by browser:

- Gemini API.
- R2 private objects.
- Supabase service-role/admin APIs.
- official law websites/raw PDFs.
- backup/restore endpoints or scripts.

## 5. Admin and ops summary

Backend ops is the real admin surface. It must be available only on the ops
hostname and behind Cloudflare Access plus origin-side JWT verification.

Ops routes found in backend:

- `/ops/health`
- `/ops/metrics`
- `/ops/api-usage`
- `/ops/commercial/entitlements/{user_id}`
- `/ops/commercial/promotions`
- `/ops/commercial/subscriptions/grant`
- `/ops/commercial/subscriptions/revoke`
- `/ops/reports/summary`

Campaign gates:

- Public host must not serve `/v1/*` or `/ops/*`.
- API host must not serve `/ops/*`.
- Ops host must not serve `/v1/*`.
- Unknown Host must return not found.
- Vercel public origin must not be treated as the ops origin.
- `/ops-preview` must remain a local/dev preview only unless a separate ops
  deployment decision is made.
- Ops requests without valid Cloudflare Access assertion must fail.
- Ops safe metrics must not leak prompts, raw answers, JWTs, provider payloads,
  user text, secrets, or private object paths.
- Any future Vercel admin page must use an explicit ops domain flow and must
  not proxy admin secrets through Vercel.

## 6. Recommended production campaign sequence

### Phase A - repo and contract freeze

- Freeze release branch/commit.
- Record current `git rev-parse HEAD`.
- Record frontend package lock and backend Python dependency state.
- Confirm `frontend/.env.local` and all local secret files are excluded.
- Decide final production domains:
  - frontend custom domain;
  - API domain;
  - ops domain.
- Decide whether launch uses Vercel FE or FastAPI-served FE.

Exit gate:

- One written domain map.
- One written env map.
- No mixed preview/production hostname assumptions.

### Phase B - backend local/pre-prod hardening

Run backend checks:

```bash
py -3 -m pytest tests/production
py -3 -m pytest tests/test_traffic_rag_config.py tests/test_traffic_rag_runtime_api.py tests/test_traffic_rag_state_queue.py
py -3 -m compileall -q traffic_rag tools tests
```

Run config/preflight checks with a non-secret staging env:

```bash
python -m traffic_rag.deploy_check --env-file <staging-production.env>
```

Run local app:

```bash
uvicorn traffic_rag.api.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Exit gate:

- readiness returns ok after runtime warmup;
- corpus validates;
- API security tests pass;
- no public docs exposed;
- no unsafe env values in public config;
- SQLite path, corpus path, backup path are correct for the target machine.

### Phase C - frontend local build and real API smoke

Run frontend checks:

```bash
cd frontend
npm run lint
npm run test
npm run build
npm run test:e2e
npm run test:e2e:auth
```

Run with real API env:

```text
VITE_TRAFFIC_RAG_MOCK=false
VITE_TRAFFIC_RAG_API_BASE=<api-base>
VITE_TURNSTILE_SITE_KEY=<site-key>
```

Exit gate:

- frontend build passes;
- mock E2E passes;
- real API mode fails safely when Turnstile is missing;
- real API mode succeeds with valid Turnstile/session;
- SSE final answer and citation source panel work;
- Google login only appears when Supabase browser env is configured;
- no service keys appear in built assets.

### Phase D - deploy FE to Vercel custom domain

Vercel settings:

- Framework: Vite.
- Build command: `npm run build`.
- Output directory: `dist`.
- Root directory: `frontend`.
- Production env: only `VITE_*` browser-safe values.
- Custom domain: production frontend domain.

DNS:

- Frontend custom domain points to Vercel.
- API and ops domains continue to point to Cloudflare Tunnel/VPS path.

Exit gate:

- `https://<frontend-domain>` loads Vercel build.
- direct SPA routes work after refresh:
  - `/chat`
  - `/history`
  - `/chat/<id>`
  - `/chat/<id>/sources/<citation_id>`
- frontend uses the intended `VITE_TRAFFIC_RAG_API_BASE`.
- browser devtools show no secret values in JS bundles or network payloads.

### Phase E - Vercel FE plus local/private BE test

This phase is valuable but has one trap: a public Vercel page cannot call a
pure `localhost` backend in another user's browser. For owner testing, the
local backend must be exposed through a temporary HTTPS tunnel or private API
hostname that matches backend config.

Safe options:

1. Use a temporary Cloudflare Tunnel to local `127.0.0.1:8000`.
2. Use a staging API subdomain and staging Turnstile/Supabase config.
3. Use Vercel production frontend only for static UI validation, and run full
   FE-BE real smoke against a staging/custom domain pair.

Avoid:

- pointing production Vercel frontend at `http://localhost:8000`;
- disabling CORS/CSRF/Turnstile to make testing easier;
- adding broad wildcard origins;
- using production user data in a throwaway tunnel without Access controls.

Exit gate:

- same-site or explicitly approved cross-site cookie model works;
- `/v1/session`, `/v1/ask`, SSE, feedback, history, plans, promotions, and
  citation resolve all pass;
- `PATCH /v1/conversations/{id}` passes CORS preflight and rename smoke;
- 401/403/429/503 recovery flows pass;
- no browser call reaches R2, Gemini, Supabase service role, raw PDFs, or ops
  endpoints.

### Phase F - VPS backend deployment rehearsal

Use existing direct-Python/Supervisor deployment scripts first:

```bash
deploy/daytona/bootstrap.sh
deploy/daytona/preflight.sh
TRAFFIC_RAG_SKIP_PUBLIC_SMOKE=1 deploy/daytona/smoke.sh
deploy/daytona/rollback-app.sh
deploy/daytona/rollback-corpus.sh
```

Required VPS state:

- Python 3.11+ virtualenv.
- `pip install -e .[production]`.
- corpus bundle under `/home/daytona/traffic-rag/corpus/current`.
- secrets at `/home/daytona/traffic-rag/secrets/production.env` with mode
  `600`.
- Uvicorn bound to `127.0.0.1:8000`.
- Cloudflare Tunnel routes API and ops hosts to the backend.
- Supervisor owns Uvicorn and cloudflared.

Exit gate:

- local health and ready pass;
- public API health passes;
- ops health passes only with Access;
- stop/start recovery passes;
- logs rotate and do not leak secrets;
- rollback completes under five minutes.

### Phase G - third-party live drills

Run or verify:

- Supabase migrations applied and verified.
- BE-11 history smoke with two users.
- BE-12A product analytics/feedback smoke.
- BE-13 backup and restore drill to private R2.
- R2 corpus sync/restore smoke.
- Telegram test alert and dead-man Worker alert/recovery.
- Cloudflare Access JWT live validation.
- Turnstile live token validation for production hostname.
- Gemini real smoke and all-keys-exhausted behavior.

Exit gate:

- backup health fresh;
- restore drill fresh;
- ops metrics safe;
- alerts deliver and recover;
- no third-party dashboard uses overly broad keys.

### Phase H - production promotion

Use the existing Phase 10 promotion evidence flow:

```bash
python -m traffic_eval.gates.phase10_production_gate --deployment-evidence deploy/promotion/deployment-evidence.json --out-dir data/laws/eval/research/phase10_runtime_promotion/live
python -m tools.ops.phase10_validate_closeout --evidence deploy/promotion/closeout-evidence.json --out data/laws/eval/research/phase10_runtime_promotion/live/phase10-closeout.json
```

Promotion ladder:

- shadow observation;
- limited owner traffic;
- 1%;
- 5%;
- 10%;
- 25%;
- 50%;
- 100% only with owner approval.

Rollback triggers:

- source/citation verification regression;
- raw prompt/query/secret leak;
- p95 latency outside target;
- queue saturation outside controlled load test;
- Turnstile/session/CSRF failures for valid users;
- ops Access bypass;
- Supabase ownership violation;
- backup/restore freshness failure;
- billing/commercial state mismatch.

## 7. Backend deployment choice: direct Python vs Docker

### Option 1 - direct Python virtualenv with Supervisor

This is the current repo-approved path.

Pros:

- Already encoded in `deploy/daytona/*`.
- `ProductionConfig.validate()` currently requires:
  - `TRAFFIC_RAG_DEPLOYMENT_RUNTIME=direct_python`
  - `TRAFFIC_RAG_PROCESS_SUPERVISOR=supervisor_daytona_entrypoint`
  - `TRAFFIC_RAG_UVICORN_WORKERS=1`
  - `TRAFFIC_RAG_BIND_HOST=127.0.0.1`
- Less moving parts for first launch.
- Easier to inspect logs, files, corpus, SQLite, and secrets on the VPS.
- Matches current preflight and smoke scripts.
- No image registry, Docker volume, or container networking complexity.
- Better fit for the current singleton queue/quota/runtime design.

Cons:

- Environment drift can happen if Python/system packages are changed manually.
- Rollback relies on disciplined release directories and virtualenv state.
- Reproducing the exact runtime on another machine is weaker than a pinned
  image.
- Host-level dependency installation must be documented and repeated carefully.

Best use:

- First production launch.
- Single VPS.
- Manual deploy.
- Fast debugging and low operational complexity.

### Option 2 - Docker deployment

Pros:

- More reproducible runtime image.
- Easier to move to another VPS later.
- Cleaner dependency boundary.
- Natural path toward Compose, blue/green containers, or managed container
  platforms.
- Can package system tools consistently when backup/restore tooling grows.

Cons:

- Current production config and preflight explicitly reject Docker as the
  launch contract.
- Requires new Dockerfile, `.dockerignore`, compose/run scripts, volume layout,
  health checks, log strategy, and secret mount policy.
- Requires careful persistent volumes for:
  - SQLite runtime state;
  - corpus/current;
  - backup state;
  - logs;
  - production env/secrets.
- Container networking must still keep Uvicorn private and Cloudflare Tunnel
  correct.
- More ways to accidentally bake secrets, local env files, `frontend/dist`
  mistakes, caches, `.git`, node_modules, or data artifacts into the image.
- Rollback now includes image tags plus volume compatibility.
- Docker does not remove the need for Cloudflare Access, Turnstile, CORS,
  CSRF, backups, and smoke tests.

Best use:

- Second production iteration after direct-Python launch stabilizes.
- When moving to multiple environments.
- When a CI image build and registry are available.
- When deployment automation is more important than manual shell inspection.

### Recommendation

Use direct Python for the first real production launch.

Reason:

- The codebase, config validation, deployment docs, preflight, Supervisor setup,
  and rollback scripts are already aligned around direct Python.
- Docker would be a platform migration before first launch, not just a deploy
  wrapper.
- The campaign already has high-risk items: Vercel split hosting, cookies,
  Turnstile, CORS, Supabase, R2, Access, and live smoke. Adding Docker now
  increases blast radius.

Revisit Docker after:

- Vercel FE plus VPS BE passes production smoke.
- At least one rollback drill has been executed.
- backup/restore evidence is fresh.
- logs and metrics have been observed for a real stabilization window.
- a Docker-specific preflight and rollback plan exists.

## 8. Security hardening checklist

Frontend:

- [ ] Only `VITE_*` public values in Vercel.
- [ ] `VITE_TRAFFIC_RAG_MOCK=false` in production.
- [ ] `VITE_DEV_AUTH_BYPASS=false` in production.
- [ ] `VITE_TRAFFIC_RAG_API_BASE` is set; app must not silently run mock mode.
- [ ] No secrets in `dist` after build.
- [ ] No browser calls to R2, Gemini, service-role Supabase, raw PDFs, or ops.
- [x] `/ops-preview` is not exposed as a real production admin entrypoint.
- [ ] Supabase and Google OAuth redirect URLs include the production frontend
      origin.
- [ ] GA4 disabled until consent-gated smoke passes.

Backend:

- [ ] `TRAFFIC_RAG_ENV=production`.
- [ ] `TRAFFIC_RAG_ALLOWED_ORIGIN` exactly matches the frontend custom domain.
- [ ] public/API/ops hosts distinct.
- [x] CORS `allow_methods` includes every cross-origin browser method used by
      FE, including `PATCH`.
- [ ] API docs disabled.
- [ ] Uvicorn bound to `127.0.0.1:8000`.
- [ ] one Uvicorn worker.
- [ ] `cloudflared --protocol http2`.
- [ ] session secret generated as 64 hex chars.
- [ ] Turnstile secret configured server-side only.
- [ ] Cloudflare Access issuer/audience/JWKS configured.
- [ ] Supabase service-role key server-side only.
- [ ] R2 credentials bucket-scoped and server-side only.
- [ ] Telegram token server-side only.
- [ ] production env file mode `600`.
- [ ] logs checked for prompt, JWT, token, key, and provider payload leakage.

Network:

- [ ] no public inbound VPS port for Uvicorn.
- [ ] API and ops only through Cloudflare Tunnel.
- [ ] WAF/rate rules active for session and ask endpoints.
- [ ] ops host protected by Cloudflare Access.
- [ ] dead-man monitor checks public health.

Data:

- [ ] Supabase migrations applied.
- [ ] Supabase RLS/ownership behavior smoke-tested.
- [ ] SQLite WAL state persists across restart.
- [ ] corpus/current validated and read-only.
- [ ] R2 backup and restore drill fresh.
- [ ] no raw chat/provider payload retained beyond approved paths.

## 9. Test matrix

Local backend:

- [ ] `py -3 -m pytest tests/production`
- [ ] `py -3 -m pytest tests/test_traffic_rag_config.py tests/test_traffic_rag_runtime_api.py tests/test_traffic_rag_state_queue.py`
- [ ] `py -3 -m compileall -q traffic_rag tools tests`

Local frontend:

- [ ] `npm run lint`
- [ ] `npm run test`
- [ ] `npm run build`
- [ ] `npm run test:e2e`
- [ ] `npm run test:e2e:auth`
- [ ] `npm run test:e2e:analytics` only when GA4 is enabled.

FE-BE browser:

- [ ] create Turnstile-backed session.
- [ ] ask question and receive SSE final answer.
- [ ] citation resolve and source panel.
- [ ] feedback submit.
- [ ] Google login.
- [ ] history list/read/rename/delete.
- [ ] CORS preflight for rename `PATCH` passes.
- [ ] plan catalog.
- [ ] account plan.
- [ ] promotion validate.
- [ ] checkout unavailable state.
- [ ] 401 session recovery.
- [ ] 403 security/config error.
- [ ] 429 queue/rate recovery.
- [ ] 503 provider/unavailable recovery.
- [ ] mobile widths `390`, `430`, `768`, desktop `1440`.

Ops:

- [ ] no Access assertion -> fail.
- [ ] wrong Access assertion -> fail.
- [ ] owner Access assertion -> pass.
- [ ] ops dashboard loads from ops host, not public Vercel origin.
- [ ] `/ops-preview` on public frontend is blocked, hidden, or confirmed
      non-production.
- [ ] safe metrics only.
- [ ] reports summary does not leak prompt text.
- [ ] commercial admin mutation requires owner role and reason.

VPS:

- [ ] preflight.
- [ ] smoke with public checks skipped.
- [ ] smoke with public checks enabled.
- [ ] stop/start recovery.
- [ ] app rollback.
- [ ] corpus rollback.
- [ ] backup and restore drill.
- [ ] Telegram alert and recovery.

## 10. Go/no-go checklist

Go only if:

- [ ] FE custom domain and API domain are final and documented.
- [ ] cookie/CORS/Turnstile flow works from Vercel custom domain.
- [ ] backend tests and frontend tests pass.
- [ ] production env contains no placeholders.
- [ ] preflight passes on VPS.
- [ ] public API health and readiness pass.
- [ ] ops is protected and verified.
- [ ] Supabase ownership smokes pass.
- [ ] R2 backup/restore is fresh.
- [ ] Telegram/dead-man alerts pass.
- [ ] rollback is rehearsed.
- [ ] owner approves promotion.

No-go if:

- [ ] Vercel preview domain is used as if it were production without staging
      config.
- [ ] wildcard CORS or broad origins are introduced.
- [ ] cookies fail for session/SSE.
- [ ] Turnstile hostname mismatches.
- [ ] `PATCH` preflight fails from Vercel custom domain.
- [ ] Vercel public origin can access or mimic the ops dashboard.
- [ ] ops is reachable without Access.
- [ ] raw prompts, JWTs, secrets, or provider payloads appear in logs/metrics.
- [ ] backup or restore cannot be verified.
- [ ] rollback path depends on fresh downloads.
- [ ] billing/commercial state is ambiguous.

## 11. Open decisions

- Final frontend custom domain: `hoidapgiaothong.pqt69.site` or another host?
- Keep API and ops on the same apex site as frontend?
- Is there a separate staging domain, or only production custom domain?
- Will Vercel previews be allowed to call any backend environment?
- Will the first launch keep billing checkout disabled as currently implemented?
- When will Docker be revisited as a second deployment campaign?

## 12. Working decision log

- 2026-07-03: Prefer Vercel frontend first, backend local/private smoke next,
  then backend VPS deployment.
- 2026-07-03: Prefer direct Python backend for first launch because it matches
  current repository deployment contract.
- 2026-07-03: Treat Docker backend deployment as a later migration campaign,
  not part of the first production launch.
