# BE local production-like deployment run - 2026-07-03

Status: `l2_pqt69_cloudflare_edge_health_pass / l2_security_controls_pending`

Scope: backend local production-like rehearsal on the current Windows machine,
with BE non-Docker. Docker is allowed only for DB tooling or isolated database
drills.

## Result

Prepared the local WSL deployment layout:

```text
/home/tuan/traffic-rag-local
```

Created release/corpus/current symlinks, local secret template, local
Supervisor config, and corpus checksums.

Runtime bootstrap later succeeded with user-space Python `3.12.13` installed
through `uv`. Exact production-port start is blocked because port `8000` is
already owned by an existing WSL Nginx process.

A local-only origin smoke was first run on port `18000` while port `8000` was
blocked. After stopping the conflicting WSL Docker `fix4home-docs` container,
the backend was started on the production contract port `127.0.0.1:8000` under
Supervisor.

## Files added in the repo

```text
deploy/local-production-like/README.md
deploy/local-production-like/prepare-layout.sh
deploy/local-production-like/bootstrap-runtime.sh
deploy/local-production-like/make-l1-env.py
deploy/local-production-like/start-origin.sh
```

These are local-only wrappers. They do not modify the Daytona production
scripts.

## Local WSL state created

```text
/home/tuan/traffic-rag-local/
  app/releases/local-20260703T130612Z/
  app/current -> app/releases/local-20260703T130612Z
  corpus/releases/corpus-current-local-20260703T130612Z/
  corpus/current -> corpus/releases/corpus-current-local-20260703T130612Z
  secrets/production.env
  supervisor/supervisord.conf
  supervisor/cloudflared-config.yml
  state/corpus-sha256.txt
  state/local-layout-manifest.txt
  logs/
  tmp/
```

The generated secret file has mode `600` and still contains placeholders. Do
not copy it back into the repository.

## Evidence collected

Layout:

```text
/home/tuan/traffic-rag-local/app/current -> /home/tuan/traffic-rag-local/app/releases/local-20260703T130612Z
/home/tuan/traffic-rag-local/corpus/current -> /home/tuan/traffic-rag-local/corpus/releases/corpus-current-local-20260703T130612Z
secret file mode: 600
```

Corpus files:

```text
corpus_v1_chunks.jsonl: present
corpus-manifest.json: present
```

Corpus checksums:

```text
5883af57092ccb9dc91e6ae0650eaf4ab1ce82aa1a4b1611dfadac8e8408e297  corpus-manifest.json
27df439013abb60497f98e4e0ff50113800ebcc85427f1814cde33ace7ba9342  corpus_v1_chunks.jsonl
```

Supervisor local config:

```text
API autostart: true
API bind: 127.0.0.1:8000
cloudflared protocol: http2
cloudflared autostart: false
backup loop autostart: false
```

`cloudflared` is disabled for L1 origin rehearsal because the Linux WSL binary
is not installed. Enable it only for L2 edge rehearsal after installing
`cloudflared` in WSL and adding real staging tunnel credentials.

Baseline checks on Windows Python `3.12.10`:

```text
py -3.12 -m compileall -q traffic_rag tools tests
py -3.12 -m pytest tests/test_traffic_rag_config.py tests/test_traffic_rag_runtime_api.py tests/test_traffic_rag_state_queue.py
```

Result:

```text
18 passed
git diff --check: pass
```

Initial bootstrap attempt in WSL:

```text
Python >=3.11 is required, got 3.10.12.
```

Follow-up action:

```text
Installed uv 0.11.26 under /home/tuan/.local/bin.
Installed CPython 3.12.13 under /home/tuan/.local/share/uv/python.
Generated a local-only L1 env with dummy external-provider values.
Ran bootstrap-runtime.sh with TRAFFIC_RAG_PYTHON pointing to Python 3.12.13.
Result: local production-like runtime bootstrapped.
```

Port check after bootstrap:

```text
127.0.0.1:8000 is already served by Nginx, not Traffic-RAG.
Windows owner: wslrelay.exe
WSL process: nginx -g daemon off;
```

Root cause of the port conflict:

```text
Ubuntu WSL Docker daemon auto-started:
fix4home-docs nginx:alpine 0.0.0.0:8000->80 restart_policy=unless-stopped
```

The container was stopped. `fix4home-mysql` and `fix4home-redis` were not
required by this BE L1 smoke.

Local-only alternate port smoke:

```text
Uvicorn: http://127.0.0.1:18000
/health/live:  {"ok": true}
/health/ready: {"ok": true, "warmed": true, ...}
runtime version: traffic-rag-production-runtime-v3
retriever_variant: bm25_safe_router
candidate_retriever_variant: routed_intent_rerank
rollback_retriever_variant: bm25_safe_router
corpus_fingerprint: 9cf6254f9c971c3724811e24901394748eb587b6fc6a725c50b756e35fabbb02
```

Supervisor-managed production-port smoke:

```text
supervisord pid: 2615
traffic-rag-api: RUNNING pid 2639
bind: 127.0.0.1:8000
/health/live with Host local-apihoidapgiaothong.example.test: pass
/health/ready with Host local-apihoidapgiaothong.example.test: pass
```

Supervisor restart drill:

```text
old_pid=2639
traffic-rag-api RUNNING pid 2987
new_pid=2987
supervisor restart smoke passed
```

Host routing check:

```text
curl http://127.0.0.1:8000/health/live without Host: 404
curl -H 'host: local-apihoidapgiaothong.example.test' .../health/live: 200
```

SQLite runtime state:

```text
/home/tuan/traffic-rag-local/state/runtime.sqlite3
mode: 600
journal_mode: wal
table_count: 22
```

Gemini runtime credential status:

```text
GEMINI_API_KEYS copied from config/gemini.keys.env into WSL runtime env
key_count: 10
deployment check: pass
traffic-rag-api restarted after key update
```

The key values are backend-only and are intentionally not recorded in evidence.

## L2 Cloudflare edge rehearsal

Cloudflare tunnel:

```text
name: traffic-rag-local
id: a2218549-637a-4928-8109-4a532126272f
connector: 1a5c132b-8955-4058-8b4e-44f8fe78150d
cloudflared: linux_amd64 2026.6.1
edge: 2xhkg01, 2xhkg11
protocol: http2
```

After re-running `cloudflared tunnel login` with the Cloudflare account that owns
`pqt69.site`, the active staging hostnames are:

```text
public: local-hoidapgiaothong.pqt69.site
api:    local-apihoidapgiaothong.pqt69.site
ops:    local-opshoidapgiaothong.pqt69.site
```

Runtime config was updated accordingly:

```text
TRAFFIC_RAG_PUBLIC_HOST=local-hoidapgiaothong.pqt69.site
TRAFFIC_RAG_API_HOST=local-apihoidapgiaothong.pqt69.site
TRAFFIC_RAG_OPS_HOST=local-opshoidapgiaothong.pqt69.site
TRAFFIC_RAG_ALLOWED_ORIGIN=https://local-hoidapgiaothong.pqt69.site
```

Supervisor status:

```text
cloudflared              RUNNING
traffic-rag-api          RUNNING
traffic-rag-backup-loop  STOPPED intentionally
```

HTTPS smoke through Cloudflare:

```text
https://local-apihoidapgiaothong.pqt69.site/health/live   -> 200 {"ok":true}
https://local-apihoidapgiaothong.pqt69.site/health/ready  -> 200 ready/warmed
https://local-hoidapgiaothong.pqt69.site/health/live      -> 200 {"ok":true}
https://local-opshoidapgiaothong.pqt69.site/health/live   -> 200 {"ok":true}
```

Transport notes:

```text
QUIC/UDP precheck: failed
HTTP/2 precheck: passed
Cloudflare API: passed
```

This matches the production preference for `cloudflared` HTTP/2.

Accidental DNS records created before identifying the active Cloudflare zone:

```text
local-hoidapgiaothong.pqt69.site.iceteadev.site
local-apihoidapgiaothong.pqt69.site.iceteadev.site
local-opshoidapgiaothong.pqt69.site.iceteadev.site
```

These records point to the same tunnel and should be removed later in the
Cloudflare DNS dashboard if they are not wanted. `cloudflared tunnel route dns`
does not expose a delete subcommand.

Temporary `iceteadev.site` staging records were also created and left working
while the cert was still scoped to that zone:

```text
local-hoidapgiaothong.iceteadev.site
local-apihoidapgiaothong.iceteadev.site
local-opshoidapgiaothong.iceteadev.site
```

They should be removed later if the canonical local staging domain is only
`pqt69.site`.

## Docker / DB observation

Docker Desktop is running, but this Docker context did not show a DB container.

Observed containers:

```text
docs-implementation-plan-1   docs-implementation-plan   Up   0.0.0.0:8088->80/tcp
```

Observed compose projects:

```text
docs   running(1)   C:\PROJECT\GETVIDEO_ANTIDOWNLOADDRIVE\be\docs\compose.plan.yml
```

So the statement "Docker is enabled for DB" is not yet visible from this repo's
current Docker context. If DB is expected to be running, identify the container,
compose file, or Docker context before DB migration rehearsal.

## Current blockers

## Update - 2026-07-03 23:30 local

Frontend handoff was connected to the local L2 edge rehearsal:

```text
traffic-rag-api   RUNNING behind Supervisor on 127.0.0.1:8000
cloudflared       RUNNING
Vite FE           RUNNING on Windows 0.0.0.0:5173
public FE host    https://local-hoidapgiaothong.pqt69.site
API host          https://local-apihoidapgiaothong.pqt69.site
ops host          https://local-opshoidapgiaothong.pqt69.site
```

Tunnel routing currently maps:

```text
local-hoidapgiaothong.pqt69.site      -> http://172.30.16.1:5173
local-apihoidapgiaothong.pqt69.site  -> http://127.0.0.1:8000
local-opshoidapgiaothong.pqt69.site  -> http://127.0.0.1:8000
```

Evidence:

```text
GET https://local-hoidapgiaothong.pqt69.site/       -> 200, Vite app shell
GET https://local-apihoidapgiaothong.pqt69.site/health/live  -> {"ok": true}
GET https://local-apihoidapgiaothong.pqt69.site/health/ready -> ok=true, warmed=true
GET https://local-opshoidapgiaothong.pqt69.site/ops/api-usage -> 403 forbidden
```

Frontend validation:

```text
npm run test       -> 12 files passed, 108 tests passed
npm run build      -> passed
Playwright auth gate against https://local-hoidapgiaothong.pqt69.site/ -> passed
```

Secrets status:

```text
Gemini key pool: real, 10 keys, backend-only
Turnstile secret: real, backend-only
Turnstile site key: public FE key set in frontend/.env.local
Supabase history: enabled in BE runtime after live schema verification
```

See `frontend/docs/local-pqt69-env-handoff.md` for the FE env handoff.

### B0 - Remaining L2 security/business-flow controls

Cloudflare Tunnel and HTTPS edge health checks pass. The remaining L2 work is
full browser/business behavior, not basic connectivity:

- Ops endpoints now return `403 forbidden` without credentials on
  `local-opshoidapgiaothong.pqt69.site`; still test with a valid Cloudflare
  Access identity before calling ops fully proven.
- Turnstile site key and backend secret are real, but a browser
  Turnstile/session smoke still needs to be completed from the public FE host.
- Supabase history is enabled. Unauthenticated history requests now return
  `401 authentication required`; authenticated browser smoke still needs a real
  Supabase user session.
- Ask flow through Gemini from the browser still needs authenticated FE access
  and a successful session/CSRF cookie.

### B1 - Remaining real external integrations

`/home/tuan/traffic-rag-local/secrets/production.env` now has real Gemini keys,
the real backend Turnstile secret, and the Supabase history/service-role/JWKS
settings required by the backend.

Supabase history enablement evidence from 2026-07-04:

```text
TRAFFIC_RAG_HISTORY_ENABLED=true
traffic_rag.deploy_check                    -> pass
tools/ops/be_live_migration_verify.sql       -> be_live_migration_verify_ok
Supabase service-role repository read smoke  -> pass, empty list for synthetic UUID
GET /v1/conversations without Authorization  -> 401 authentication required
OPTIONS /v1/conversations from Vercel origin -> CORS allowed
```

Still not proven in this local browser pass:

- authenticated browser history list/message read with a real Supabase user JWT;
- Telegram alert path;
- backup loop / restore path;
- authenticated Cloudflare Access ops dashboard path.

### B2 - DB container not identified

SQLite runtime state does not need Docker. Supabase/Postgres migration rehearsal
may use Docker, but a plain Postgres container is not a full Supabase runtime
because the app expects HTTPS Supabase URL/JWKS/Auth semantics.

## Runtime commands

From the repo root in WSL, bootstrap/start the backend runtime if it is not
already running:

```bash
bash deploy/local-production-like/bootstrap-runtime.sh
bash deploy/local-production-like/start-origin.sh
```

Health checks:

```bash
curl -fsS -H 'Host: local-apihoidapgiaothong.pqt69.site' \
  http://127.0.0.1:8000/health/live
curl -fsS -H 'Host: local-apihoidapgiaothong.pqt69.site' \
  http://127.0.0.1:8000/health/ready
```

Frontend production is deployed on Vercel. The local BE is currently exposed
through the production API/ops hostnames for Vercel-to-local-BE smoke:

```text
FE Vercel production                     https://hoidapgiaothong.pqt69.site
API production hostname via tunnel       https://apihoidapgiaothong.pqt69.site -> http://127.0.0.1:8000
Ops production hostname via Access/tunnel https://opshoidapgiaothong.pqt69.site -> http://127.0.0.1:8000
```

FE validation completed on 2026-07-03:

```text
npm run lint                         -> pass
npm run test                         -> 108 passed
npm run build                        -> pass
npm run test:e2e                     -> 5 passed against https://hoidapgiaothong.pqt69.site/
npm run test:e2e:auth                -> 1 passed against https://hoidapgiaothong.pqt69.site/
public FE shell on Vercel             -> 200 HTML
API /health/ready over tunnel         -> ok, warmed=true on apihoidapgiaothong.pqt69.site
API CORS preflight from Vercel origin -> allowed origin https://hoidapgiaothong.pqt69.site
ops /ops/api-usage unauthenticated    -> Cloudflare Access 302 redirect
dist secret scan                      -> no Gemini/Turnstile-secret/service-role/OIDC/DB secret pattern matches
```

Supervisor:

```bash
ROOT="${TRAFFIC_RAG_LOCAL_ROOT:-$HOME/traffic-rag-local}"
"$ROOT/venv/bin/supervisorctl" -c "$ROOT/supervisor/supervisord.conf" status
```

## Safety notes

- Do not run `docker compose down -v` or remove Docker volumes unless the target
  DB is explicitly confirmed disposable.
- Do not delete `/home/tuan/traffic-rag-local/state`.
- Do not commit generated env files, runtime SQLite, logs, or evidence.
- Keep BE non-Docker; DB Docker is an auxiliary rehearsal tool only.
