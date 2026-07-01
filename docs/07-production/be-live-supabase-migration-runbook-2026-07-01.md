# BE live Supabase migration runbook — 2026-07-01

Status: ready for owner-approved live execution.

This runbook applies the already-implemented BE-11, BE-12A, BE-14, and BE-15
Supabase migrations to the managed live Supabase project. It is intentionally
separate from the implementation plans because this is a live database operation.

## Scope

Apply, in order:

1. `supabase/migrations/202606300001_be11_chat_history.sql`
2. `supabase/migrations/202606300002_be12a_product_analytics.sql`
3. `supabase/migrations/202606300003_be14_conversation_memory.sql`
4. `supabase/migrations/202606300004_be14b_memory_lifecycle.sql`
5. `supabase/migrations/202606300005_be14c_memory_trust_lifecycle.sql`
6. `supabase/migrations/202606300006_be15_clarification_gate.sql`

Then verify with:

```text
tools/ops/be_live_migration_verify.sql
```

## Do not continue if

- `TRAFFIC_RAG_SUPABASE_DB_URL` is missing or placeholder.
- `TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY` is missing or placeholder.
- `TRAFFIC_RAG_CHAT_ENCRYPTION_KEY` is missing or does not decode to 32 bytes.
- Docker cannot run a PostgreSQL client container.
- The DB connection preflight fails.
- A current Supabase backup/snapshot is not available and owner does not
  explicitly accept that risk.

## Preflight checklist

- Production env file exists and is ignored by git:
  `config/env-templates/production.env` locally or
  `/home/daytona/traffic-rag/secrets/production.env` on Daytona.
- The env file contains live values for:
  - `TRAFFIC_RAG_SUPABASE_URL`
  - `TRAFFIC_RAG_SUPABASE_JWKS_URL`
  - `TRAFFIC_RAG_SUPABASE_JWT_ISSUER`
  - `TRAFFIC_RAG_SUPABASE_JWT_AUDIENCE`
  - `TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY`
  - `TRAFFIC_RAG_SUPABASE_DB_URL`
  - `SUPABASE_DB_PASSWORD`
  - `TRAFFIC_RAG_CHAT_ENCRYPTION_KEY`
- Run production config validation without printing secrets.
- Run a read-only PostgreSQL connection check.

Read-only connection check from this workstation:

```powershell
$vars = @{}
Get-Content config/env-templates/production.env | ForEach-Object {
  if ($_ -match '^\s*([^#][^=]+)=(.*)$') { $vars[$Matches[1].Trim()] = $Matches[2].Trim() }
}
$db = $vars['TRAFFIC_RAG_SUPABASE_DB_URL']
docker run --rm -e "PGURI=$db" postgres:16-alpine `
  sh -lc 'psql "$PGURI" --set=ON_ERROR_STOP=1 --tuples-only --no-align --command "select current_database(), current_user"'
```

The output may show database/user names, but must not show the connection URL or
password.

If this workstation runs `psql` through Docker Desktop and the direct
`db.<project-ref>.supabase.co:5432` host resolves only to IPv6, Docker may fail
with `Network unreachable`. In that case, use the exact pooled/Supavisor
connection string from Supabase Dashboard -> Connect -> Connection string
instead of guessing the pooler host/user. The pooled URL usually uses an
`*.pooler.supabase.com` host and an explicit project-specific user.

## Apply command

Each migration is applied as its own transaction. Stop immediately on the first
failure.

```powershell
$vars = @{}
Get-Content config/env-templates/production.env | ForEach-Object {
  if ($_ -match '^\s*([^#][^=]+)=(.*)$') { $vars[$Matches[1].Trim()] = $Matches[2].Trim() }
}
$db = $vars['TRAFFIC_RAG_SUPABASE_DB_URL']
$migrations = @(
  'supabase/migrations/202606300001_be11_chat_history.sql',
  'supabase/migrations/202606300002_be12a_product_analytics.sql',
  'supabase/migrations/202606300003_be14_conversation_memory.sql',
  'supabase/migrations/202606300004_be14b_memory_lifecycle.sql',
  'supabase/migrations/202606300005_be14c_memory_trust_lifecycle.sql',
  'supabase/migrations/202606300006_be15_clarification_gate.sql'
)
foreach ($m in $migrations) {
  docker run --rm `
    -e "PGURI=$db" `
    -v "${PWD}:/workspace" `
    -w /workspace `
    postgres:16-alpine `
    sh -lc "psql \"`$PGURI\" --set=ON_ERROR_STOP=1 --single-transaction --file '$m'"
}
```

## Post-migration verification

Run:

```powershell
docker run --rm `
  -e "PGURI=$db" `
  -v "${PWD}:/workspace" `
  -w /workspace `
  postgres:16-alpine `
  sh -lc 'psql "$PGURI" --set=ON_ERROR_STOP=1 --file tools/ops/be_live_migration_verify.sql'
```

Expected final row:

```text
be_live_migration_verify_ok
```

## Smoke order after schema verification

1. BE-11 cross-device history ownership smoke.
2. BE-12A usage/feedback analytics ownership smoke.
3. BE-14 server-built memory/context smoke.
4. BE-15 clarification flow before RAG smoke.

Some smoke checks require short-lived Supabase user JWTs, a Turnstile-created
session, CSRF token, and Cloudflare Access JWT for the ops host.

## Rollback / stop policy

These migrations are forward schema changes. The first rollback is operational:

- stop applying further migrations;
- keep `TRAFFIC_RAG_HISTORY_ENABLED=false` or disable the affected feature flag
  if the app has not yet been promoted;
- do not delete live data tables ad hoc;
- restore from Supabase backup/snapshot only if an applied migration breaks live
  service and owner approves restoration.

Feature rollback flags:

- BE-14 memory context/rebuild:
  `TRAFFIC_RAG_MEMORY_CONTEXT_ENABLED=false`,
  `TRAFFIC_RAG_MEMORY_REBUILD_ENABLED=false`
- BE-15 clarification:
  `TRAFFIC_RAG_CLARIFICATION_ENABLED=false`
- BE-13 backup preflight:
  keep `TRAFFIC_RAG_BACKUP_ENABLED=false` until live backup/restore drill passes.

## Evidence to record

- Preflight result.
- Migration apply result per file.
- Verification SQL result.
- Smoke result per BE slice.
- Any owner risk acceptance if no current Supabase backup exists before apply.
