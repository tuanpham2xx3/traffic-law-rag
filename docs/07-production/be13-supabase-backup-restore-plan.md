# BE-13 Supabase Backup and Restore Drill Plan

Date: 2026-06-30

Status: implemented locally and committed pending production credential run.

Owner: backend / operations.

Implementation note, 2026-06-30:

- Local implementation shipped in `traffic_rag/backup/`, `tools/ops/`, and
  `deploy/backup/`.
- The checked-in local/drill path uses deterministic gzip plus AES-256-GCM with
  a 32-byte base64 `TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY`; the original plan's
  `age` option remains a future deploy hardening alternative. The implemented
  shell wrappers call the Python ops tools and currently use the AES-GCM path.
- Production preflight enforces backup health only when
  `TRAFFIC_RAG_BACKUP_ENABLED=true`.
- Live R2/Supabase credentials are intentionally not committed; owner still
  needs to run the first managed Supabase/R2 backup on Daytona.

## Goal

BE-13 makes the Supabase product database recoverable without trusting the
Supabase project as the only copy. The release is complete only when an
encrypted off-site backup is produced automatically, uploaded to private
Cloudflare R2, verified by manifest checksums, restored into an isolated target,
and surfaced through safe production health signals.

This task is intentionally operational. A script that uploads a dump is not
enough; the system must prove that the dump can restore the BE-11, BE-12,
BE-14, and BE-15 data model.

## Scope

In scope:

- logical Supabase database backup for roles, schema, and data;
- compression, authenticated encryption, checksums, and a safe manifest;
- R2 upload to a private, versioned backup prefix;
- idempotent daily execution and duplicate-run protection;
- weekly restore drill into an isolated PostgreSQL/Supabase-compatible target;
- retention pruning plan for `7 daily / 4 weekly / 6 monthly`;
- safe backup-health metrics and production preflight gates;
- local deterministic tests with fake dump/encryption/R2 clients;
- live runbook for Daytona plus owner-provided credentials.

Out of scope:

- storing live credentials in git;
- backing up raw Supabase Storage object bytes unless Storage is introduced;
- replacing Supabase dashboard backups or point-in-time recovery;
- restoring into production automatically;
- keeping decrypted dumps after the job exits.

## Current repo surface

Existing assets:

- `deploy/r2/README.md` documents the private R2 corpus release layout and
  restore smoke.
- `tools/ops/test_r2_backup.py` proves the project already uses R2 through the
  S3-compatible API.
- `config/r2.test.env.example`, `deploy/r2/r2.test.env.example`,
  `config/production.daytona.env.example`, and
  `deploy/daytona/production.env.example` already define R2 bucket, endpoint,
  and AWS-compatible credentials.
- `deploy/daytona/preflight.sh` already calls `traffic_rag.deploy_check` and
  validates release/corpus shape.
- `traffic_rag/monitoring/__init__.py` already owns safe production health
  concepts and should be extended rather than bypassed.
- BE-14 and BE-15 Docker gates already proved the local PostgreSQL bootstrap
  must create Supabase-compatible roles such as `anon`, `authenticated`, and
  `service_role`; the restore drill should reuse that lesson.

Missing BE-13 assets:

- `deploy/backup/supabase-backup.sh`
- `deploy/backup/supabase-restore-drill.sh`
- `deploy/backup/README.md`
- backup manifest model/parser
- backup health helper and tests
- Daytona schedule entry
- preflight gate for fresh verified backup / restore drill evidence
- production-safe example env entries for backup-specific credentials
- `tests/production/test_backup_manifest.py`

## External facts checked

- Supabase documents `supabase db dump` as the logical backup path and describes
  separate backup/restore flows for CLI and dashboard backups.
- Supabase's database docs state database backups cover the database itself and
  not Storage API object bytes.
- Supabase CLI commands such as `db dump` may require a linked project and can
  use `SUPABASE_DB_PASSWORD` for non-interactive runs.
- Cloudflare R2 exposes an S3-compatible API endpoint at
  `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`; lifecycle rules are available
  for object management, but BE-13 should still compute retention explicitly so
  restore drill evidence controls deletion.

References:

- <https://supabase.com/docs/guides/platform/backups>
- <https://supabase.com/docs/guides/platform/migrating-within-supabase/backup-restore>
- <https://supabase.com/docs/reference/cli/introduction>
- <https://supabase.com/docs/guides/database/overview>
- <https://developers.cloudflare.com/r2/api/s3/api/>
- <https://developers.cloudflare.com/r2/buckets/object-lifecycles/>

## Required design

### Backup identity

Each backup run receives a stable, non-secret identity:

```text
supabase-backups/YYYY/MM/DD/<UTC timestamp>-<safe release id>/
```

Example:

```text
supabase-backups/2026/06/30/20260630T153012Z-release-40573a8/
```

The identity must not contain:

- project reference;
- database host;
- user ID;
- email;
- DB password;
- Supabase service role key;
- R2 access key;
- encryption key;
- raw chat text.

### Dump files

The backup job should create three logical dump streams:

```text
roles.sql
schema.sql
data.sql
```

Preferred Supabase CLI shape:

```bash
supabase db dump --role-only --file "$WORK/roles.sql"
supabase db dump --schema-only --file "$WORK/schema.sql"
supabase db dump --data-only --file "$WORK/data.sql"
```

If Supabase CLI behavior changes, the wrapper may fall back to a documented
`pg_dump` equivalent, but the output contract remains the same: roles, schema,
and data are separately restorable and separately checksummed.

### Compression and encryption

Required per dump:

1. write plaintext to a `mktemp` directory with `umask 077`;
2. gzip or zstd compress;
3. encrypt with an authenticated cipher;
4. checksum only the encrypted artifact;
5. delete plaintext and unencrypted compressed artifacts before upload returns.

Recommended first implementation:

```text
roles.sql.gz.age
schema.sql.gz.age
data.sql.gz.age
```

Use `age` recipient encryption if available because it keeps the decryption
private key out of the backup job. If `age` is unavailable in the deployment
target, use `openssl enc -aes-256-gcm` only with a versioned key file stored in
Daytona secrets and test the decrypt path in restore drill.

The manifest records `encryption.mode`, not the secret.

### Manifest schema

Write `manifest.json` next to encrypted artifacts and upload it last.

Required fields:

```json
{
  "schema_version": "traffic-rag-supabase-backup-v1",
  "backup_id": "20260630T153012Z-release-40573a8",
  "created_at": "2026-06-30T15:30:12Z",
  "source": {
    "kind": "supabase",
    "release_id": "40573a8",
    "database_major": "15",
    "migration_versions": ["001", "002", "003", "004", "005", "006"]
  },
  "encryption": {
    "mode": "age",
    "recipient_fingerprint": "safe-nonsecret-fingerprint-or-key-label"
  },
  "files": [
    {
      "name": "roles.sql.gz.age",
      "kind": "roles",
      "sha256": "<sha256 of encrypted bytes>",
      "bytes": 1234
    }
  ],
  "verification": {
    "integrity_verified": true,
    "restore_drill_status": "not_run",
    "restore_drill_at": null
  },
  "tool_versions": {
    "supabase_cli": "...",
    "pg_dump": "...",
    "backup_script": "be13-v1"
  }
}
```

Manifest rules:

- no secrets;
- no raw row content;
- no chat/user content;
- no full DB URL;
- all uploaded encrypted files must appear in `files`;
- all `sha256` values are lowercase hex and exactly 64 characters;
- `manifest.json` itself may be public within ops logs only after secret scan.

### R2 layout

Use the same private bucket as corpus backups, but separate database objects:

```text
supabase-backups/YYYY/MM/DD/<backup-id>/manifest.json
supabase-backups/YYYY/MM/DD/<backup-id>/roles.sql.gz.age
supabase-backups/YYYY/MM/DD/<backup-id>/schema.sql.gz.age
supabase-backups/YYYY/MM/DD/<backup-id>/data.sql.gz.age
supabase-backups/latest/manifest.json
supabase-backups/restore-drills/<drill-id>.json
```

Upload order:

1. encrypted dump files;
2. per-file checksum verification after upload if the client can re-read
   object bytes or metadata;
3. immutable run manifest;
4. `latest/manifest.json` pointer only after the run manifest is valid.

### Credential boundary

Required Daytona secrets:

```text
TRAFFIC_RAG_SUPABASE_DB_URL
SUPABASE_DB_PASSWORD
TRAFFIC_RAG_BACKUP_R2_BUCKET
TRAFFIC_RAG_BACKUP_R2_ENDPOINT_URL
TRAFFIC_RAG_BACKUP_AWS_ACCESS_KEY_ID
TRAFFIC_RAG_BACKUP_AWS_SECRET_ACCESS_KEY
TRAFFIC_RAG_BACKUP_AWS_DEFAULT_REGION
TRAFFIC_RAG_BACKUP_R2_PREFIX
TRAFFIC_RAG_BACKUP_AGE_RECIPIENT
TRAFFIC_RAG_RESTORE_AGE_IDENTITY_FILE
```

Optional destructive/pruning credential:

```text
TRAFFIC_RAG_BACKUP_PRUNE_AWS_ACCESS_KEY_ID
TRAFFIC_RAG_BACKUP_PRUNE_AWS_SECRET_ACCESS_KEY
```

Rules:

- application runtime must not need backup credentials;
- backup job must not need Supabase service-role key;
- prune/delete credentials must be separate from write/list credentials if R2
  permissions make that possible;
- restore drill may need the age identity or symmetric decrypt key, but it must
  run in an isolated environment and never print decrypted content;
- restore drill must reject a target DB URL that equals the production backup
  source URL or looks like the configured production project;
- logs show safe IDs and counts only.

## Slice plan

### BE-13A — Deterministic local backup package

Deliver:

- `traffic_rag/backup/manifest.py`
  - dataclasses or typed dict validators for manifest v1;
  - checksum and size helpers;
  - safe secret scanner for manifest/log strings;
  - retention selection helper.
- `tests/production/test_backup_manifest.py`
  - manifest accepts a complete valid backup;
  - rejects missing required files;
  - rejects invalid checksum/size/schema;
  - rejects secret-looking values;
  - retention keeps 7 daily, 4 weekly, 6 monthly and never prunes the newest
    verified backup.

No credentials needed.

### BE-13B — Backup and restore scripts

Deliver:

- `deploy/backup/supabase-backup.sh`
  - strict shell, `umask 077`, `mktemp`, cleanup trap;
  - preflight required commands: `supabase`, `gzip` or `zstd`, encryption tool,
    `python`, and S3 client;
  - dump roles/schema/data separately;
  - compress/encrypt/checksum;
  - upload to R2;
  - write and upload manifest last;
  - emit a local evidence JSON with safe fields only.
- `deploy/backup/supabase-restore-drill.sh`
  - fetch selected/latest manifest;
  - download encrypted artifacts;
  - verify encrypted checksums before decrypt;
  - decrypt in isolated temp dir;
  - restore roles/schema/data into an isolated DB;
  - verify migration table, critical tables, RLS policies, foreign keys, row
    count sanity, and representative owner-scoped queries;
  - write safe drill evidence;
  - destroy temp target.
- `deploy/backup/README.md`
  - install prerequisites;
  - Daytona cron/supervisor contract;
  - manual backup command;
  - manual restore drill;
  - emergency restore checklist;
  - RPO/RTO measurement instructions.

Local tests should mock shell dependencies or run against temporary files, not
real R2.

### BE-13C — Daytona scheduling, preflight, and monitoring

Deliver:

- add a scheduler wrapper if Supervisor is used directly. Supervisor restarts
  long-running programs, but it is not a cron replacement; the backup runner
  should either use a small loop with jitter/lockfile or a Daytona-supported
  external scheduler.
- add backup env examples to:
  - `config/production.daytona.env.example`;
  - `deploy/daytona/production.env.example`.
- extend `deploy/daytona/preflight.sh`:
  - if history is enabled, require backup config or explicit non-production
    skip;
  - check backup evidence file permissions;
  - reject latest verified backup older than 36 hours;
  - reject latest restore drill older than 8 days after the first production
    drill is expected.
- extend `traffic_rag/monitoring/__init__.py`:
  - `backup_health(...)` safe status helper;
  - counters/status fields only: no paths with secrets, no DB URL, no R2 key.
- persist a safe local status/evidence JSON under Daytona state so process
  restart does not erase `last_success_at` and `last_restore_drill_at`.
- update promotion gate/evidence schema if needed.

### BE-13D — Live credential drill

Deliver after owner supplies credentials:

- first encrypted backup uploaded to private R2;
- restore drill into isolated temporary PostgreSQL/Supabase-compatible DB;
- evidence committed only as safe doc text or sanitized JSON sample;
- measured RTO recorded;
- confirmation that pausing/deleting Supabase does not delete R2 copy.

This slice may remain operationally pending if live credentials are unavailable,
but code/test implementation should still be complete.

## Critical data to verify in restore drill

The drill must prove the current production product model, not merely that
Postgres accepts SQL.

Minimum checks:

- migration versions `001` through latest are present;
- `auth.users` shape is restorable or represented by Supabase-compatible local
  bootstrap when using plain PostgreSQL;
- BE-11 history tables restore with conversations/messages and RLS policies;
- BE-12 usage/feedback tables restore and aggregate queries run;
- BE-14 memory tables restore active/disputed/rebuilt versions and rebuild jobs;
- BE-15 pending clarification tables restore encrypted pending state;
- foreign keys validate;
- owner-scoped RPCs reject cross-user access when tested with authenticated
  roles or local JWT/RLS equivalent;
- representative row counts match manifest/drill expectations;
- encrypted columns remain encrypted at rest and are not printed.

## Debug checklist

When backup fails:

- confirm `supabase` CLI is installed and linked;
- confirm `SUPABASE_DB_PASSWORD` is present only in env/secrets;
- confirm DB URL is direct/pooled form supported by dump command;
- run `supabase db dump --schema-only` first to isolate connectivity from data
  volume;
- inspect temp directory permissions and ensure `umask 077`;
- verify plaintext files are deleted by cleanup trap on both success and error.

When encryption fails:

- verify age recipient or key version is configured;
- verify restore identity is not the same file exposed to the backup job unless
  using symmetric fallback;
- reject zero-byte encrypted artifacts;
- verify decrypt path in restore drill before marking backup verified.

When R2 upload fails:

- confirm endpoint URL includes account ID and no bucket path;
- confirm bucket exists and is private;
- confirm credential can write/list only the backup prefix;
- retry only complete encrypted files, never partial plaintext;
- do not update `latest/manifest.json` until all immutable objects verify.

When restore drill fails:

- verify encrypted checksums before decrypting;
- restore roles before schema and schema before data;
- run restore into an empty target;
- record the failing phase without printing SQL contents;
- keep failed drill evidence safe and mark backup health degraded.

When retention pruning fails:

- dry-run retention selection first;
- never delete the newest verified backup;
- never delete backups newer than the last successful restore drill evidence;
- require separate delete/prune credential;
- emit deleted object counts only.

## Test checklist

Unit/production tests:

- valid manifest parses and round-trips;
- invalid schema version rejected;
- missing roles/schema/data file rejected;
- duplicate file kind rejected;
- checksum mismatch rejected;
- zero-byte encrypted artifact rejected;
- secret-like string rejected in manifest and evidence;
- backup ID rejects DB hosts, URLs, spaces, and path traversal;
- retention selection keeps `7 daily / 4 weekly / 6 monthly`;
- retention dry-run never selects newest verified backup;
- old backup health triggers stale alert after 36 hours;
- old restore drill triggers stale alert after 8 days;
- metrics payload contains only allowlisted safe fields.

Script tests:

- fake dump success produces encrypted artifacts and manifest;
- partial dump exits non-zero and uploads no manifest;
- encryption failure deletes plaintext and uploads nothing;
- R2 timeout exits degraded and leaves no `latest` pointer;
- duplicate execution with same backup ID is idempotent or fails safely;
- restore drill rejects checksum mismatch before decrypt;
- restore drill records measured duration/RTO without guessing;
- retention prune dry-run prints only safe object keys/counts.

Docker/local DB tests:

- create a temporary PostgreSQL 15 container;
- apply current Supabase migrations;
- seed one user, conversation, message, feedback, memory version, and pending
  clarification;
- dump/restore into a second clean container;
- verify critical row counts and owner-scoped queries.

Live smoke, credentials required:

- run one scheduled-style backup from Daytona;
- download and restore latest backup into an isolated target;
- document RPO target `24h`, stale threshold `36h`, restore drill threshold
  `8d`, and measured RTO;
- prove no secrets appear in logs, manifest, or evidence.

## Acceptance criteria

- Daily backup can run unattended without app-runtime credentials.
- Every accepted backup has encrypted artifacts, valid checksums, and a safe
  manifest.
- At least one restore drill succeeds before production traffic relies on
  Supabase-backed history.
- Ops health reports fresh backup and restore-drill status without exposing
  secrets or content.
- Production preflight blocks promotion when no verified backup exists within
  36 hours or the latest restore drill is older than 8 days.
- Retention pruning cannot delete the newest verified backup or backups that
  have not been superseded by a newer verified backup.

## Rollback

Rollback BE-13 by disabling the schedule and preflight gate for backup freshness
only after explicitly marking the environment as non-production. Do not delete
existing R2 backups during rollback.

If a credential or backup artifact is exposed:

1. stop the schedule;
2. rotate affected Supabase/R2/encryption credentials;
3. quarantine any suspect artifacts;
4. run a fresh backup and restore drill;
5. re-enable the schedule only after evidence is clean.

## Implementation order

1. Implement manifest model and tests.
2. Implement local fake-backup pipeline and safe evidence.
3. Add shell scripts and runbook.
4. Add monitoring/preflight gates.
5. Add Docker restore drill test.
6. Run live Daytona/R2 drill when credentials are available.
7. Write BE-13 completion report and commit.
