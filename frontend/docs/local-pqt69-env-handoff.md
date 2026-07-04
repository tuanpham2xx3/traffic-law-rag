# Frontend env handoff for local pqt69 backend staging

Date: 2026-07-03
Backend status: local BE is running behind Cloudflare Tunnel on `pqt69.site`.
Frontend status: production FE is deployed on Vercel at
`https://hoidapgiaothong.pqt69.site`.
Frontend target: Vercel production FE calls the local BE through the production
API hostname so browser `Origin` matches the backend production allowlist.

## Active backend URLs

Use these for Vercel-FE-to-local-BE integration:

```text
Public FE host:             https://hoidapgiaothong.pqt69.site
API base:                   https://apihoidapgiaothong.pqt69.site
Ops host:                   https://opshoidapgiaothong.pqt69.site
```

The current Cloudflare Tunnel routes the production API/ops hostnames to the
local backend:

```text
apihoidapgiaothong.pqt69.site         -> http://127.0.0.1:8000  # FastAPI BE
opshoidapgiaothong.pqt69.site         -> http://127.0.0.1:8000  # FastAPI ops
local-apihoidapgiaothong.pqt69.site   -> http://127.0.0.1:8000  # optional local API alias
local-opshoidapgiaothong.pqt69.site   -> http://127.0.0.1:8000  # optional local ops alias
```

Opening `http://localhost:5173` is useful for quick UI work, but it is not the
production smoke path. The deployed browser origin is
`https://hoidapgiaothong.pqt69.site`, and the backend CORS/CSRF allowlist is
configured for that exact origin.

Health checks currently pass:

```text
GET https://apihoidapgiaothong.pqt69.site/health/live
GET https://apihoidapgiaothong.pqt69.site/health/ready
GET https://hoidapgiaothong.pqt69.site/
```

Cloudflare Access currently protects `https://opshoidapgiaothong.pqt69.site`;
unauthenticated ops requests redirect to Access instead of reaching public ops.

## Vercel production FE env

Vercel production must use these public/browser env values:

```env
VITE_TRAFFIC_RAG_API_BASE=https://apihoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_OPS_BASE=https://opshoidapgiaothong.pqt69.site
VITE_TRAFFIC_RAG_MOCK=false
VITE_DEV_AUTH_BYPASS=false

# Public Turnstile site key only. Never put the backend secret here.
VITE_TURNSTILE_SITE_KEY=0x4AAAAAADtvrwEsrWjHkbLx

# Browser-safe Supabase values only.
VITE_SUPABASE_URL=https://hypusejxouztyipzscvo.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=<supabase-publishable-key>

# Optional analytics. Keep disabled unless running BE-12B analytics smoke.
VITE_GA4_ENABLED=false
VITE_GA4_MEASUREMENT_ID=
```

`frontend/.env.local` can use the same values for local checks, but Vercel is
the canonical FE runtime for the production smoke.


## Do not expose these to FE

These are backend/server-only and must never be in `frontend/.env.local`, Vercel
public env, browser bundles, screenshots, or issue comments:

```text
GEMINI_API_KEYS
TRAFFIC_RAG_SESSION_SECRET
TRAFFIC_RAG_TURNSTILE_SECRET
TRAFFIC_RAG_CF_ACCESS_*
TELEGRAM_BOT_TOKEN
TELEGRAM_ALERT_CHAT_ID
TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY
TRAFFIC_RAG_SUPABASE_DB_URL
SUPABASE_DB_PASSWORD
TRAFFIC_RAG_CHAT_ENCRYPTION_KEY
Cloudflare tunnel credentials JSON
R2/AWS secret access keys
```

Gemini is backend-only. FE should call `/v1/session`, `/v1/ask`, request status,
SSE/polling, feedback, citation, and commercial endpoints through the API base.

## Current backend caveats

Backend local runtime now has the real Gemini key pool loaded from
`config/gemini.keys.env` into the WSL secret env. The key pool is not a frontend
setting. The backend Turnstile secret is also loaded in the WSL secret env; FE
uses only the public `VITE_TURNSTILE_SITE_KEY`.

Supabase history is enabled in the backend runtime. Schema verification passed
with `tools/ops/be_live_migration_verify.sql`, and unauthenticated
`/v1/conversations` now returns `401 authentication required` instead of
`503 history unavailable`.

Still needed before full browser/business-flow pass:

- Run a browser Turnstile/session smoke from
  `https://hoidapgiaothong.pqt69.site`.
- Configure Supabase OAuth redirect URLs for the production frontend origin if
  authenticated history is tested:
  - `https://hoidapgiaothong.pqt69.site`
- Cloudflare Access currently protects `opshoidapgiaothong.pqt69.site`; test
  with a valid Access identity before treating ops dashboard smoke as complete.
- Test authenticated history from the production frontend after a real Google
  login. The unauthenticated curl path cannot prove user-scoped history because
  the endpoint correctly requires a Supabase JWT.
- Remove temporary DNS records under `iceteadev.site` if `pqt69.site` is the
  only canonical staging zone.

## Smoke checklist

API edge:

```bash
curl.exe -fsS https://apihoidapgiaothong.pqt69.site/health/live
curl.exe -fsS https://apihoidapgiaothong.pqt69.site/health/ready
```

Frontend production mode:

```bash
cd frontend
npm run test
$env:E2E_BASE_URL='https://hoidapgiaothong.pqt69.site/'; npm run test:e2e
$env:E2E_BASE_URL='https://hoidapgiaothong.pqt69.site/'; npm run test:e2e:auth
```

Expected:

- app badge/status shows the configured API host, not `Local mock`;
- page is opened from `https://hoidapgiaothong.pqt69.site`, not direct
  localhost, when testing session/ask;
- no Gemini, Turnstile secret, Supabase service-role, or DB URL appears in
  browser devtools;
- session creation requires a valid Turnstile token once real Turnstile is
  enabled;
- ask flow uses API credentials/cookies/CSRF, not direct provider keys.
