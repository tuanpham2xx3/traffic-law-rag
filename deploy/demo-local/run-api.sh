#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
ENV_FILE="${TRAFFIC_RAG_ENV_FILE:-$ROOT/secrets/demo.env}"
RELEASE="$ROOT/app/current"

test -f "$ENV_FILE"
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

test -f "$RELEASE/.release-git-commit"
test -f "$RELEASE/.release-id"
TRAFFIC_RAG_RELEASE_GIT_COMMIT="$(tr -d '\r\n' < "$RELEASE/.release-git-commit")"
TRAFFIC_RAG_RELEASE_ID="$(tr -d '\r\n' < "$RELEASE/.release-id")"
[[ "$TRAFFIC_RAG_RELEASE_GIT_COMMIT" =~ ^[0-9a-f]{40}$ ]]
[[ "$TRAFFIC_RAG_RELEASE_ID" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{7,127}$ ]]
export TRAFFIC_RAG_RELEASE_GIT_COMMIT
export TRAFFIC_RAG_RELEASE_ID

cd "$RELEASE"
exec "$ROOT/venv/bin/uvicorn" traffic_rag.api.main:app \
  --host 127.0.0.1 \
  --port 8010 \
  --workers 1 \
  --no-proxy-headers
