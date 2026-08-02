#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_LOCAL_ROOT:-$HOME/traffic-rag-local}"
PYTHON="${TRAFFIC_RAG_PYTHON:-}"

if [ -z "$PYTHON" ]; then
  for candidate in python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      PYTHON="$candidate"
      break
    fi
  done
fi

if [ -z "$PYTHON" ]; then
  echo "No Python found in WSL. Install Python >=3.11 or set TRAFFIC_RAG_PYTHON." >&2
  exit 2
fi

"$PYTHON" - <<'PY'
import sys
if sys.version_info < (3, 11):
    raise SystemExit(
        f"Python >=3.11 is required, got {sys.version.split()[0]}. "
        "Install python3.11/python3.12 inside WSL or set TRAFFIC_RAG_PYTHON."
    )
PY

test -d "$ROOT/app/current"
test -d "$ROOT/corpus/current"
test -f "$ROOT/secrets/production.env"
test "$(stat -c '%a' "$ROOT/secrets/production.env")" = "600"

if [ ! -d "$ROOT/venv" ]; then
  "$PYTHON" -m venv "$ROOT/venv"
fi

"$ROOT/venv/bin/python" -m pip install --upgrade pip
"$ROOT/venv/bin/python" -m pip install -e "$ROOT/app/current[production]"
"$ROOT/venv/bin/python" -m pip install supervisor

"$ROOT/venv/bin/python" -m traffic_rag.corpus_release validate "$ROOT/corpus/current" >/dev/null
"$ROOT/venv/bin/python" -m traffic_rag.deploy_check --env-file "$ROOT/secrets/production.env"

echo "local production-like runtime bootstrapped: $ROOT"
