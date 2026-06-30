#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
REPO="${TRAFFIC_RAG_REPO:-$ROOT/app/current}"
ENV_FILE="${TRAFFIC_RAG_ENV_FILE:-$ROOT/secrets/production.env}"
BE11_MIGRATION="${TRAFFIC_RAG_BE11_MIGRATION:-$REPO/supabase/migrations/202606300001_be11_chat_history.sql}"
BE12A_MIGRATION="${TRAFFIC_RAG_BE12A_MIGRATION:-$REPO/supabase/migrations/202606300002_be12a_product_analytics.sql}"

if [ ! -f "$ENV_FILE" ]; then
  echo "missing env file: $ENV_FILE" >&2
  exit 2
fi

if [ ! -f "$BE11_MIGRATION" ]; then
  echo "missing BE-11 migration: $BE11_MIGRATION" >&2
  exit 2
fi

if [ ! -f "$BE12A_MIGRATION" ]; then
  echo "missing BE-12A migration: $BE12A_MIGRATION" >&2
  exit 2
fi

set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

if [ "${TRAFFIC_RAG_HISTORY_ENABLED:-false}" != "true" ]; then
  echo "TRAFFIC_RAG_HISTORY_ENABLED must be true before applying BE-11 migration" >&2
  exit 2
fi

if [ -z "${TRAFFIC_RAG_SUPABASE_DB_URL:-}" ]; then
  echo "missing TRAFFIC_RAG_SUPABASE_DB_URL; use the Supabase pooled/direct Postgres URL for migration only" >&2
  exit 2
fi

if ! command -v psql >/dev/null 2>&1; then
  echo "missing psql CLI" >&2
  exit 2
fi

python -m traffic_rag.deploy_check --env-file "$ENV_FILE"

psql "$TRAFFIC_RAG_SUPABASE_DB_URL" \
  --set=ON_ERROR_STOP=1 \
  --single-transaction \
  --file "$BE11_MIGRATION"

psql "$TRAFFIC_RAG_SUPABASE_DB_URL" \
  --set=ON_ERROR_STOP=1 \
  --single-transaction \
  --file "$BE12A_MIGRATION"

echo "BE-11 and BE-12A Supabase migrations applied"
