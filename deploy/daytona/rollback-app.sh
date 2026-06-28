#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
PREVIOUS="$(readlink -f "$ROOT/app/previous")"
test -d "$PREVIOUS"
ln -sfn "$PREVIOUS" "$ROOT/app/current"
supervisorctl -c "$ROOT/supervisor/supervisord.conf" restart traffic-rag-api
curl --fail --silent --show-error http://127.0.0.1:8000/health/live
echo "app rollback passed: $PREVIOUS"
