#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
CONFIG="$ROOT/supervisor/supervisord.conf"
SUPERVISORCTL="$ROOT/venv/bin/supervisorctl"

for program in traffic-rag-demo-api traffic-rag-demo-tunnel; do
  pid="$("$SUPERVISORCTL" -c "$CONFIG" pid "$program")"
  test "$pid" -gt 1
  kill "$pid"
  for _attempt in 1 2 3 4 5 6 7 8 9 10; do
    status="$("$SUPERVISORCTL" -c "$CONFIG" status "$program")"
    if echo "$status" | grep -q RUNNING; then
      break
    fi
    sleep 1
  done
  "$SUPERVISORCTL" -c "$CONFIG" status "$program" | grep -q RUNNING
done

"$ROOT/app/current/deploy/demo-local/smoke.sh"
echo "supervisor restart drill passed"
