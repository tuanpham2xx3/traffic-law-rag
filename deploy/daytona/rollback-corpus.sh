#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
CORPUS_ROOT="$ROOT/corpus"

"$ROOT/venv/bin/python" -m traffic_rag.corpus_release rollback --corpus-root "$CORPUS_ROOT"
"$ROOT/venv/bin/python" -m traffic_rag.corpus_release validate "$CORPUS_ROOT/current" >/dev/null
supervisorctl -c "$ROOT/supervisor/supervisord.conf" restart traffic-rag-api
curl --fail --silent --show-error http://127.0.0.1:8000/health/ready >/dev/null

echo "corpus rollback passed"
