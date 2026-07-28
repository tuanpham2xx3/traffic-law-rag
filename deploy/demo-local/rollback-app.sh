#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
PREVIOUS="$(readlink -f "$ROOT/app/previous")"
test -d "$PREVIOUS"

ln -sfn "$PREVIOUS" "$ROOT/app/current.next"
mv -Tf "$ROOT/app/current.next" "$ROOT/app/current"
"$ROOT/venv/bin/supervisorctl" -c "$ROOT/supervisor/supervisord.conf" restart traffic-rag-demo-api
TRAFFIC_RAG_SKIP_PUBLIC_SMOKE="${TRAFFIC_RAG_SKIP_PUBLIC_SMOKE:-0}" \
  "$ROOT/app/current/deploy/demo-local/smoke.sh"

echo "demo app rollback passed: $PREVIOUS"
