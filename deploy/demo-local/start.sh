#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
CONFIG="$ROOT/supervisor/supervisord.conf"

test -f "$CONFIG"
if supervisorctl -c "$CONFIG" status >/dev/null 2>&1; then
  supervisorctl -c "$CONFIG" reread
  supervisorctl -c "$CONFIG" update
else
  exec supervisord -n -c "$CONFIG"
fi
