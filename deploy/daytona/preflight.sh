#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
ENV_FILE="$ROOT/secrets/production.env"

test -f "$ENV_FILE"
test "$(stat -c '%a' "$ENV_FILE")" = "600"
test -d "$ROOT/app/current"
test -d "$ROOT/corpus/current"
test -f "$ROOT/corpus/current/corpus_v1_chunks.jsonl"

python -m traffic_rag.deploy_check --env-file "$ENV_FILE"

if command -v docker >/dev/null 2>&1; then
  echo "docker CLI may exist, but production preflight does not require Docker"
fi

if command -v systemctl >/dev/null 2>&1; then
  echo "systemd is not part of this deployment contract"
fi

