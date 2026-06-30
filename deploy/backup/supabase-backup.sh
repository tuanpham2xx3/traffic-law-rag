#!/usr/bin/env bash
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${TRAFFIC_RAG_ROOT:-$(cd "$SCRIPT_DIR/../.." && pwd)}"
ENV_FILE="${TRAFFIC_RAG_PRODUCTION_ENV_FILE:-$ROOT/secrets/production.env}"

test -f "$ENV_FILE"
test "$(stat -c '%a' "$ENV_FILE")" = "600"
set -a
. "$ENV_FILE"
set +a

BACKUP_ROOT="${TRAFFIC_RAG_BACKUP_STATE_DIR:-$ROOT/state/backup}"
OUTPUT_DIR="$BACKUP_ROOT/latest"
HEALTH_FILE="${TRAFFIC_RAG_BACKUP_HEALTH_PATH:-$ROOT/state/backup-health.json}"
PREFIX="${TRAFFIC_RAG_BACKUP_R2_PREFIX:-supabase-backups}"
RELEASE_ID="${TRAFFIC_RAG_RELEASE_ID:-local}"

mkdir -p "$BACKUP_ROOT"

args=(
  --env-file "$ENV_FILE"
  --output-dir "$OUTPUT_DIR"
  --release-id "$RELEASE_ID"
  --r2-prefix "$PREFIX"
  --health-file "$HEALTH_FILE"
)

if [ -n "${TRAFFIC_RAG_BACKUP_LOCAL_R2_DIR:-}" ]; then
  args+=(--local-r2-dir "$TRAFFIC_RAG_BACKUP_LOCAL_R2_DIR")
fi
if [ -n "${TRAFFIC_RAG_BACKUP_DUMP_DIR:-}" ]; then
  args+=(--dump-dir "$TRAFFIC_RAG_BACKUP_DUMP_DIR")
else
  args+=(--execute-dump)
fi
if [ "${TRAFFIC_RAG_BACKUP_UPLOAD_R2:-true}" = "true" ]; then
  args+=(--upload-r2)
fi

python -m tools.ops.supabase_backup "${args[@]}"
