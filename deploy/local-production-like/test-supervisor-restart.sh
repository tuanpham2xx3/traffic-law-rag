#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_LOCAL_ROOT:-$HOME/traffic-rag-local}"
CTL="$ROOT/venv/bin/supervisorctl"
CONF="$ROOT/supervisor/supervisord.conf"
HOST_HEADER="${TRAFFIC_RAG_LOCAL_API_HOST:-local-apihoidapgiaothong.example.test}"

old_pid="$("$CTL" -c "$CONF" pid traffic-rag-api)"
echo "old_pid=$old_pid"

kill "$old_pid"
sleep 8

"$CTL" -c "$CONF" status traffic-rag-api
new_pid="$("$CTL" -c "$CONF" pid traffic-rag-api)"
echo "new_pid=$new_pid"

if [ "$old_pid" = "$new_pid" ]; then
  echo "traffic-rag-api pid did not change after kill" >&2
  exit 1
fi

curl -fsS -H "host: $HOST_HEADER" "http://127.0.0.1:8000/health/live" >/dev/null
curl -fsS -H "host: $HOST_HEADER" "http://127.0.0.1:8000/health/ready" >/dev/null

echo "supervisor restart smoke passed"
