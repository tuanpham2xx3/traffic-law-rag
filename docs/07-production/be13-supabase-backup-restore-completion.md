# BE-13 Supabase Backup and Restore Drill Completion

Date: 2026-06-30; live drill updated 2026-07-01

Status: implemented, locally verified, and live Supabase/R2 backup-restore
drill completed.

## Delivered

- Encrypted backup core in `traffic_rag/backup/`.
- Ops tools in `tools/ops/supabase_backup.py`,
  `tools/ops/supabase_fetch_backup.py`,
  `tools/ops/supabase_restore_drill.py`, and
  `tools/ops/backup_health_check.py`.
- Daytona/deploy wrappers in `deploy/backup/` and backup health gating in
  `deploy/daytona/preflight.sh`.
- Production config/env examples for backup freshness, restore-drill freshness,
  retention, private R2 prefix, and the base64 AES-GCM key.
- Protected `/ops/metrics` backup health payload and stale/missing backup
  alerts without DB URLs, SQL content, tokens, or keys.
- Private R2 upload/download support for BE-13D: encrypted artifacts are
  uploaded to a versioned prefix, `supabase-backups/latest/manifest.json` is
  updated last, and restore drill can fetch latest backup evidence from R2
  before decrypting locally.

## Verification

Live BE-13D drill, 2026-07-01:

- Source: live Supabase database after BE-11, BE-12A, BE-14/14B/14C, and BE-15
  migrations were applied and verified.
- Dump path: Docker `postgres:17-alpine` `pg_dump` fallback produced
  `roles.sql`, `schema.sql`, and `data.sql`.
- Backup ID: `20260701T070012Z-b19c410`.
- R2 prefix:
  `supabase-backups/2026/07/01/20260701T070012Z-b19c410`.
- Encrypted artifacts uploaded to private R2 and fetched back through
  `supabase-backups/latest`.
- Restore drill decrypted all three artifacts and wrote safe evidence:
  `roles_exists=true`, `schema_exists=true`, `data_exists=true`.
- Additional isolated restore smoke applied restored `schema.sql` and `data.sql`
  into a disposable PostgreSQL 17 container with Supabase-compatible `auth`
  bootstrap and confirmed 12 restored public tables.
- `tools.ops.backup_health_check --health-file state/backup-health.json`
  returned `ok: true`.
- Plaintext dump and decrypted restore directories were removed after the drill;
  local runtime `state/` artifacts are git-ignored.

- Focused BE-13/config/ops metrics after R2 upload/fetch hardening:
  `53 passed`.
- Production suite:
  `233 passed`.
- Compile gate:
  `py -3 -m compileall -q traffic_rag tools tests`.
- Local deterministic backup/restore/health smoke:
  `tools.ops.supabase_backup` encrypted `roles/schema/data`, round-tripped
  versioned artifacts through a fake S3/R2 client, restored them with
  `tools.ops.supabase_restore_drill`, and
  `tools.ops.backup_health_check` returned `ok: true`.

Full-suite and docs-build results are recorded in the final handoff/commit.

## Production handoff

Before enabling the gate on Daytona:

1. Put real values only in `/home/daytona/traffic-rag/secrets/production.env`.
2. Generate `TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY` as base64 for exactly 32 random
   bytes; keep it only in the Daytona secret env.
3. Run `deploy/backup/supabase-backup.sh`.
4. Keep `TRAFFIC_RAG_RESTORE_FROM_R2=true`, then run
   `deploy/backup/supabase-restore-drill.sh`.
5. Run `python -m tools.ops.backup_health_check --env-file /home/daytona/traffic-rag/secrets/production.env`.
6. Set `TRAFFIC_RAG_BACKUP_ENABLED=true` only after the first backup and restore
   drill are fresh.

Rollback is operational only: disable the schedule/preflight gate, keep existing
encrypted backup artifacts, and rotate any exposed backup credential.
