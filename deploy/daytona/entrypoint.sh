#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"

"$ROOT/app/current/deploy/daytona/preflight.sh"
exec supervisord -c "$ROOT/supervisor/supervisord.conf"
