#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
ENV_FILE="$ROOT/secrets/production.env"

test -f "$ENV_FILE"
test "$(stat -c '%a' "$ENV_FILE")" = "600"
test -d "$ROOT/app/current"
test -d "$ROOT/corpus/current"
test -f "$ROOT/corpus/current/corpus_v1_chunks.jsonl"
test -f "$ROOT/corpus/current/corpus-manifest.json"
test -f "$ROOT/supervisor/supervisord.conf"
test -f "$ROOT/supervisor/cloudflared-config.yml"

python -m traffic_rag.deploy_check --env-file "$ENV_FILE"
python -m traffic_rag.corpus_release validate "$ROOT/corpus/current" >/dev/null

set -a
. "$ENV_FILE"
set +a

if [ "${TRAFFIC_RAG_BACKUP_ENABLED:-false}" = "true" ] && [ "${TRAFFIC_RAG_BACKUP_PREFLIGHT_REQUIRED:-true}" = "true" ]; then
  python -m tools.ops.backup_health_check --env-file "$ENV_FILE"
fi

grep -q -- "--protocol http2" "$ROOT/supervisor/supervisord.conf"
grep -q "service: http://127.0.0.1:8000" "$ROOT/supervisor/cloudflared-config.yml"

if command -v docker >/dev/null 2>&1; then
  echo "docker CLI may exist, but production preflight does not require Docker"
fi

if command -v systemctl >/dev/null 2>&1; then
  echo "systemd is not part of this deployment contract"
fi

echo "daytona preflight passed"
