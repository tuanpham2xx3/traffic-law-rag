#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
CONFIG="$ROOT/supervisor/supervisord.conf"
SUPERVISORCTL="$ROOT/venv/bin/supervisorctl"
SUPERVISORD="$ROOT/venv/bin/supervisord"

test -f "$CONFIG"
test -x "$SUPERVISORCTL"
test -x "$SUPERVISORD"
if "$SUPERVISORCTL" -c "$CONFIG" status >/dev/null 2>&1; then
  "$SUPERVISORCTL" -c "$CONFIG" reread
  "$SUPERVISORCTL" -c "$CONFIG" update
else
  exec "$SUPERVISORD" -c "$CONFIG"
fi
