#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
RELEASE="${1:-$ROOT/app/current}"
UV_BIN="$(command -v uv 2>/dev/null || true)"
if [ -z "$UV_BIN" ] && [ -x "$HOME/.local/bin/uv" ]; then
  UV_BIN="$HOME/.local/bin/uv"
fi

test -f "$RELEASE/pyproject.toml"
if [ ! -x "$ROOT/venv/bin/python" ]; then
  if [ -n "$UV_BIN" ]; then
    "$UV_BIN" venv --python python3 "$ROOT/venv"
  else
    python3 -m venv "$ROOT/venv"
  fi
fi

if [ -n "$UV_BIN" ]; then
  "$UV_BIN" pip install --python "$ROOT/venv/bin/python" "$RELEASE[production]" supervisor
else
  "$ROOT/venv/bin/python" -m pip install --upgrade pip
  "$ROOT/venv/bin/python" -m pip install "$RELEASE[production]" supervisor
fi

echo "demo runtime installed from $RELEASE"
