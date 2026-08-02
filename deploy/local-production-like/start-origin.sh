#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_LOCAL_ROOT:-$HOME/traffic-rag-local}"
export PATH="$ROOT/venv/bin:$PATH"

test -x "$ROOT/venv/bin/python"
test -x "$ROOT/venv/bin/supervisord"

TRAFFIC_RAG_ROOT="$ROOT" "$ROOT/app/current/deploy/daytona/preflight.sh"
exec "$ROOT/venv/bin/supervisord" -c "$ROOT/supervisor/supervisord.conf"
