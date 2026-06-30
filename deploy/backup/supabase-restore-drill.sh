#!/usr/bin/env bash
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${TRAFFIC_RAG_ROOT:-$(cd "$SCRIPT_DIR/../.." && pwd)}"
ENV_FILE="${TRAFFIC_RAG_PRODUCTION_ENV_FILE:-$ROOT/secrets/production.env}"
BACKUP_DIR="${TRAFFIC_RAG_BACKUP_DIR:-$ROOT/state/backup/latest}"
RESTORE_DIR="${TRAFFIC_RAG_RESTORE_DRILL_DIR:-$ROOT/state/backup/restore-drill}"
EVIDENCE_FILE="${TRAFFIC_RAG_RESTORE_EVIDENCE_FILE:-$ROOT/state/backup/evidence/latest-restore-drill.json}"
HEALTH_FILE="${TRAFFIC_RAG_BACKUP_HEALTH_PATH:-$ROOT/state/backup-health.json}"

test -f "$ENV_FILE"
test "$(stat -c '%a' "$ENV_FILE")" = "600"
rm -rf "$RESTORE_DIR"

python -m tools.ops.supabase_restore_drill \
  --env-file "$ENV_FILE" \
  --backup-dir "$BACKUP_DIR" \
  --restore-dir "$RESTORE_DIR" \
  --evidence-file "$EVIDENCE_FILE" \
  --health-file "$HEALTH_FILE"
