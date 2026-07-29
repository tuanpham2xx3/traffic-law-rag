#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
CONFIG="$ROOT/supervisor/supervisord.conf"
SUPERVISORCTL="$ROOT/venv/bin/supervisorctl"

for program in traffic-rag-demo-api traffic-rag-demo-tunnel; do
  old_pid="$("$SUPERVISORCTL" -c "$CONFIG" pid "$program")"
  test "$old_pid" -gt 1
  kill "$old_pid"
  restarted=0
  for _attempt in $(seq 1 30); do
    status="$("$SUPERVISORCTL" -c "$CONFIG" status "$program" 2>/dev/null || true)"
    new_pid="$("$SUPERVISORCTL" -c "$CONFIG" pid "$program" 2>/dev/null || true)"
    if echo "$status" | grep -q RUNNING &&
       [ "${new_pid:-0}" -gt 1 ] &&
       [ "$new_pid" != "$old_pid" ]; then
      restarted=1
      break
    fi
    sleep 1
  done
  test "$restarted" = 1
done

"$ROOT/app/current/deploy/demo-local/smoke.sh"
echo "supervisor restart drill passed"
