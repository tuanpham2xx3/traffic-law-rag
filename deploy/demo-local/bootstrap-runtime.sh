#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
RELEASE="${1:-$ROOT/app/current}"

test -f "$RELEASE/pyproject.toml"
if [ ! -x "$ROOT/venv/bin/python" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv --python python3 "$ROOT/venv"
  else
    python3 -m venv "$ROOT/venv"
  fi
fi

if command -v uv >/dev/null 2>&1; then
  uv pip install --python "$ROOT/venv/bin/python" "$RELEASE[production]" supervisor
else
  "$ROOT/venv/bin/python" -m pip install --upgrade pip
  "$ROOT/venv/bin/python" -m pip install "$RELEASE[production]" supervisor
fi

echo "demo runtime installed from $RELEASE"
