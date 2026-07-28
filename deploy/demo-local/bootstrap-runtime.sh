#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
RELEASE="${1:-$ROOT/app/current}"

test -f "$RELEASE/pyproject.toml"
if [ ! -x "$ROOT/venv/bin/python" ]; then
  python3 -m venv "$ROOT/venv"
fi

"$ROOT/venv/bin/python" -m pip install --upgrade pip
"$ROOT/venv/bin/python" -m pip install "$RELEASE[production]"

echo "demo runtime installed from $RELEASE"
