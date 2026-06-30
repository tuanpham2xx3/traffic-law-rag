#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
REPO="${TRAFFIC_RAG_REPO:-$ROOT/app/current}"
ENV_FILE="${TRAFFIC_RAG_ENV_FILE:-$ROOT/secrets/production.env}"

cd "$REPO"
python -m tools.ops.be12a_product_smoke --env-file "$ENV_FILE" "$@"
