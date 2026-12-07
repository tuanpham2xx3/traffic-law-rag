#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
REPO="${TRAFFIC_RAG_REPO:-$ROOT/app/current}"

mkdir -p "$ROOT"/{app/releases,corpus/releases,models,secrets,state,logs,supervisor,tmp}

PYTHON_BIN="${TRAFFIC_RAG_PYTHON:-}"
if [ -z "$PYTHON_BIN" ]; then
  if command -v python3.12 >/dev/null 2>&1; then
    PYTHON_BIN="python3.12"
  elif command -v python3.11 >/dev/null 2>&1; then
    PYTHON_BIN="python3.11"
  else
    PYTHON_BIN="python3"
  fi
fi

if [ ! -d "$ROOT/venv" ]; then
  "$PYTHON_BIN" -m venv "$ROOT/venv"
fi

"$ROOT/venv/bin/python" -m pip install --upgrade pip
"$ROOT/venv/bin/python" -m pip install -e "$REPO[production]"

install -m 0644 "$REPO/deploy/daytona/supervisord.conf" "$ROOT/supervisor/supervisord.conf"
install -m 0644 "$REPO/deploy/daytona/cloudflared-config.example.yml" "$ROOT/supervisor/cloudflared-config.yml"

if [ ! -f "$ROOT/secrets/production.env" ]; then
  install -m 0600 "$REPO/deploy/daytona/production.env.example" "$ROOT/secrets/production.env"
fi

if ! command -v supervisord >/dev/null 2>&1; then
  "$ROOT/venv/bin/python" -m pip install supervisor
fi

if ! command -v cloudflared >/dev/null 2>&1 && [ ! -x /usr/local/bin/cloudflared ]; then
  echo "cloudflared is missing; install it before live tunnel smoke" >&2
fi

echo "bootstrap complete: $ROOT"
