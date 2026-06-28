#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
ENV_FILE="${TRAFFIC_RAG_ENV_FILE:-$ROOT/secrets/production.env}"

if [ -f "$ENV_FILE" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
fi

LOCAL_API="${TRAFFIC_RAG_LOCAL_API:-http://127.0.0.1:8000}"
PUBLIC_API="${TRAFFIC_RAG_PUBLIC_API:-https://apihoidapgiaothong.pqt69.site}"
OPS_URL="${TRAFFIC_RAG_OPS_URL:-https://opshoidapgiaothong.pqt69.site/health/live}"

curl --fail --silent --show-error "$LOCAL_API/health/live" >/dev/null
curl --fail --silent --show-error "$LOCAL_API/health/ready" >/dev/null

if [ "${TRAFFIC_RAG_SKIP_PUBLIC_SMOKE:-0}" != "1" ]; then
  curl --fail --silent --show-error "$PUBLIC_API/health/live" >/dev/null
  curl --fail --silent --show-error "$OPS_URL" >/dev/null
fi

echo "daytona smoke passed"
