#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
REPO="${TRAFFIC_RAG_REPO:-$ROOT/app/current}"

mkdir -p "$ROOT"/{app/releases,corpus/releases,secrets,state,logs,supervisor,tmp}

if [ ! -d "$ROOT/venv" ]; then
  python3.11 -m venv "$ROOT/venv"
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
