#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
ENV_FILE="${TRAFFIC_RAG_ENV_FILE:-$ROOT/secrets/demo.env}"

test -f "$ENV_FILE"
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

cd "$ROOT/app/current"
exec "$ROOT/venv/bin/uvicorn" traffic_rag.api.main:app \
  --host 127.0.0.1 \
  --port 8010 \
  --workers 1 \
  --no-proxy-headers
