#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
REPO="${1:-$(pwd)}"

case "$ROOT" in
  /home/*/traffic-rag-demo) ;;
  *) echo "refusing unexpected demo root: $ROOT" >&2; exit 2 ;;
esac

install -d -m 0750 \
  "$ROOT/app/releases" \
  "$ROOT/corpus/releases" \
  "$ROOT/secrets" \
  "$ROOT/state" \
  "$ROOT/logs" \
  "$ROOT/supervisor" \
  "$ROOT/cloudflared" \
  "$ROOT/tmp"

if [ ! -f "$ROOT/secrets/demo.env" ]; then
  install -m 0600 "$REPO/config/env-templates/demo-local.env.template" "$ROOT/secrets/demo.env"
  echo "created $ROOT/secrets/demo.env; replace every placeholder before preflight"
fi

install -m 0640 "$REPO/deploy/demo-local/supervisord.conf" "$ROOT/supervisor/supervisord.conf"
if [ ! -f "$ROOT/cloudflared/config.yml" ]; then
  install -m 0600 "$REPO/deploy/demo-local/cloudflared-config.example.yml" "$ROOT/cloudflared/config.yml"
  echo "created Cloudflare example config; insert the real demo tunnel UUID and credential path"
fi

echo "demo layout prepared at $ROOT"
