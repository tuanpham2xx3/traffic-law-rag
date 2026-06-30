# BE-13 Supabase backup and restore drill runbook

BE-13 creates encrypted logical Supabase/Postgres backups and verifies that a
backup can be decrypted into an isolated restore directory. Evidence files are
secret-safe and are surfaced through protected ops metrics.

## Required private env

Keep these in `/home/daytona/traffic-rag/secrets/production.env` with mode
`600`. Do not expose them to frontend/public config.

```bash
TRAFFIC_RAG_BACKUP_ENABLED=true
TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY= # base64 for exactly 32 random bytes
TRAFFIC_RAG_BACKUP_R2_BUCKET=traffic-rag-private
TRAFFIC_RAG_BACKUP_R2_PREFIX=supabase-backups
TRAFFIC_RAG_BACKUP_R2_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com
TRAFFIC_RAG_BACKUP_HEALTH_PATH=/home/daytona/traffic-rag/state/backup-health.json
TRAFFIC_RAG_BACKUP_MAX_AGE_SECONDS=129600
TRAFFIC_RAG_RESTORE_DRILL_MAX_AGE_SECONDS=691200
```

For local deterministic drills, set `TRAFFIC_RAG_BACKUP_DUMP_DIR` to a
directory containing `roles.sql`, `schema.sql`, and `data.sql`. For live dumps,
the wrapper calls `supabase db dump` and requires a configured Supabase CLI.

## Manual backup

```bash
deploy/backup/supabase-backup.sh
```

The backup directory contains only encrypted `.enc` artifacts and
`manifest.json`. The manifest records checksums, artifact sizes, release id,
and migration labels, but no DB URLs, SQL rows, prompts, answers, tokens, or
R2 credentials.

## Manual restore drill

```bash
deploy/backup/supabase-restore-drill.sh
python -m tools.ops.backup_health_check --env-file /home/daytona/traffic-rag/secrets/production.env
```

The drill decrypts into `state/backup/restore-drill` and writes safe evidence to
`state/backup/evidence/latest-restore-drill.json`.

## Gates

- Latest verified backup must be fresher than 36 hours.
- Latest restore drill must be fresher than 8 days.
- `deploy/daytona/preflight.sh` enforces the health gate only when
  `TRAFFIC_RAG_BACKUP_ENABLED=true`.
