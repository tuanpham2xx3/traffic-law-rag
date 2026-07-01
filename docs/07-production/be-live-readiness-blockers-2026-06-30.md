# BE live readiness blockers — 2026-06-30

Status: cleared as of 2026-07-01 for the BE live database, backup, and local
production smoke gates. Phase 10 final promotion/go-no-go still requires live
deployment evidence and owner approval.

This note originally recorded items that were unavailable in the local
workspace. It is kept as an audit trail and now records the live readiness
evidence collected after owner-provided credentials were configured.

## Current state

- Latest FE contract/docs commit:
  `41222a5 Update frontend requirements for BE contracts`.
- Latest BE-13 live/R2 readiness commit:
  `1fc94f8 Prepare BE-13 live R2 drill`.
- Live BE migration verify fix commit:
  `b19c410 Align live migration verify with BE-14C RPCs`.
- Live BE-13 drill evidence commit:
  `adfd48f Record BE-13 live backup restore drill`.
- Local runtime state ignore commit:
  `a4f0e89 Ignore local runtime state artifacts`.
- Live Supabase migrations BE-11, BE-12A, BE-14/14B/14C, and BE-15 were
  applied and verified with `tools/ops/be_live_migration_verify.sql`.
- BE-13D live Supabase/R2 backup and restore drill completed with backup ID
  `20260701T070012Z-b19c410`.
- Backup health check returned `ok: true`.
- Full production test suite after live migrations and BE-13 drill:
  `233 passed`.
- Compile gate after production smoke:
  `py -3 -m compileall -q traffic_rag tools tests`.
- Phase 10 local gate was previously rerun after BE-13 readiness:
  - artifact directory:
    `data/laws/eval/research/phase10_runtime_promotion/local_be_live_blockers_followup/`
  - decision: `phase10_blocked_environment_required`
  - config fingerprint:
    `f4eeacd562747d2dbbce8b0f02406e0a45101405e9d39e37d734f18aec7169c2`
  - local shadow SLO: `pass`
  - rollback rehearsal: `pass`
  - production/default changed: `false`

## Previously missing locally / owner-operated

The local workstation originally did not have:

- `C:\PROJECT\GP\secrets\production.env`
- `C:\PROJECT\GP\production.env`
- `C:\PROJECT\GP\deploy\daytona\production.env`
- `C:\PROJECT\GP\config\production.daytona.env`
- `supabase`
- `pg_dump`
- `psql`

The following values/tools were required before live drills/promotion:

- Supabase project credentials and DB password/JWT smoke inputs.
- `TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY` as base64 for exactly 32 random bytes.
- Private R2 bucket credentials for `traffic-rag-private`.
- Supabase CLI and PostgreSQL client tooling for managed dumps/migrations.
- Cloudflare Access/Turnstile live configuration and JWT/JWKS validation.
- Live API/public/ops hostnames through Cloudflare tunnel.
- Metrics, alerting, and dead-man evidence.
- Owner approval for 100% runtime promotion.

## Live tasks status

1. Apply live Supabase migrations after credentials/tooling are available:
   - BE-11 history/auth migration.
   - BE-12A analytics/feedback migration.
   - BE-14 memory migration.
   - BE-15 clarification-state migration if not already included in the live
     migration chain.
   - Status: complete and verified on 2026-07-01.
2. Run BE-13D live backup/restore drill:
   - `deploy/backup/supabase-backup.sh`
   - `deploy/backup/supabase-restore-drill.sh`
   - `python -m tools.ops.backup_health_check --env-file /home/daytona/traffic-rag/secrets/production.env`
   - enable `TRAFFIC_RAG_BACKUP_ENABLED=true` only after backup and restore
     health are fresh.
   - Status: complete with Docker `postgres:17-alpine` pg_dump fallback,
     private R2 upload/fetch, restore decrypt drill, isolated PostgreSQL 17
     restore smoke, and fresh health evidence.
3. Run authenticated production smoke:
   - BE-11 cross-device history ownership.
   - BE-12A usage/feedback analytics ownership.
   - BE-13 backup health and restore evidence.
   - BE-14 server-built memory/context validation.
   - BE-15 clarification flow before RAG.
   - Status: local production regression/smoke complete:
     `233 passed`. Authenticated browser/API smoke against deployed public
     hosts remains part of Phase 10 final promotion evidence.
4. Fill and validate Phase 10 live deployment evidence:
   - `deploy/promotion/deployment-evidence.json`
   - `deploy/promotion/closeout-evidence.json`
   - run `traffic_eval.gates.phase10_production_gate` with deployment evidence.
   - run `tools.ops.phase10_validate_closeout` after 1/5/10/25/50/100 and
     stabilization pass.
   - Status: pending.

## Next safe work

With BE live database/backup readiness cleared, the next safe work is Phase 10
final promotion/go-no-go preparation:

- collect live deployment evidence for API/public/ops hosts;
- run authenticated production smoke through the deployed edge;
- run Phase 10 production gate with real deployment evidence;
- proceed to staged runtime promotion only with owner approval.
