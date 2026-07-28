#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
LOCAL_API="${TRAFFIC_RAG_LOCAL_API:-http://127.0.0.1:8010}"
PUBLIC_API="${TRAFFIC_RAG_PUBLIC_API:-https://demo-apihoidapgiaothong.pqt69.site}"

curl --fail --silent --show-error "$LOCAL_API/health/live" >/dev/null
curl --fail --silent --show-error "$LOCAL_API/health/ready" >/dev/null

if [ "${TRAFFIC_RAG_SKIP_PUBLIC_SMOKE:-0}" != "1" ]; then
  headers="$(mktemp)"
  trap 'rm -f "$headers"' EXIT
  curl --fail --silent --show-error --dump-header "$headers" "$PUBLIC_API/health/live" >/dev/null
  grep -qi '^cf-ray:' "$headers"
  code="$(curl --silent --output /dev/null --write-out '%{http_code}' "$PUBLIC_API/ops/health")"
  test "$code" = "404"
fi

echo "demo smoke passed"
