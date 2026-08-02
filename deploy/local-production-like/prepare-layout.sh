#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_LOCAL_ROOT:-$HOME/traffic-rag-local}"
REPO="${TRAFFIC_RAG_REPO:-$(pwd)}"
RUN_ID="${TRAFFIC_RAG_RELEASE_ID:-local-$(date -u +%Y%m%dT%H%M%SZ)}"
APP_RELEASE="$ROOT/app/releases/$RUN_ID"
CORPUS_RELEASE="$ROOT/corpus/releases/corpus-current-$RUN_ID"
TEMPLATE="$REPO/config/env-templates/production.env.template"
CORPUS_SOURCE="${TRAFFIC_RAG_CORPUS_SOURCE:-$REPO/data/laws/runtime/corpus/current}"
CLOUDFLARED_AUTOSTART="${TRAFFIC_RAG_LOCAL_CLOUDFLARED_AUTOSTART:-false}"

if [ ! -f "$REPO/pyproject.toml" ]; then
  echo "Repository root not found: $REPO" >&2
  echo "Run this script from the repository root or set TRAFFIC_RAG_REPO." >&2
  exit 2
fi

if [ ! -f "$TEMPLATE" ]; then
  echo "Missing production env template: $TEMPLATE" >&2
  exit 2
fi

if [ ! -f "$CORPUS_SOURCE/corpus_v1_chunks.jsonl" ] || [ ! -f "$CORPUS_SOURCE/corpus-manifest.json" ]; then
  echo "Missing corpus files under $CORPUS_SOURCE" >&2
  exit 2
fi

mkdir -p \
  "$ROOT/app/releases" \
  "$ROOT/corpus/releases" \
  "$ROOT/secrets" \
  "$ROOT/state/evidence" \
  "$ROOT/logs" \
  "$ROOT/supervisor" \
  "$ROOT/tmp"

if [ -L "$ROOT/app/current" ] || [ -d "$ROOT/app/current" ]; then
  CURRENT_TARGET="$(readlink -f "$ROOT/app/current" 2>/dev/null || true)"
  if [ -n "$CURRENT_TARGET" ] && [ -d "$CURRENT_TARGET" ]; then
    ln -sfn "$CURRENT_TARGET" "$ROOT/app/previous"
  fi
fi

mkdir -p "$APP_RELEASE"
rsync -a --delete \
  --exclude '.git/' \
  --exclude '.venv/' \
  --exclude '.rf14-*/' \
  --exclude '.tmp/' \
  --exclude 'graphify-out/' \
  --exclude 'venv/' \
  --exclude '__pycache__/' \
  --exclude '.pytest_cache/' \
  --exclude '.mypy_cache/' \
  --exclude 'node_modules/' \
  --exclude 'frontend/node_modules/' \
  --exclude 'data/state_store.db' \
  --exclude 'state/*.sqlite3' \
  --exclude '*.env' \
  "$REPO/" "$APP_RELEASE/"
ln -sfn "$APP_RELEASE" "$ROOT/app/current"

mkdir -p "$CORPUS_RELEASE"
rsync -a --delete "$CORPUS_SOURCE/" "$CORPUS_RELEASE/"
ln -sfn "$CORPUS_RELEASE" "$ROOT/corpus/current"

ENV_FILE="$ROOT/secrets/production.env"
if [ ! -f "$ENV_FILE" ]; then
  sed \
    -e "s#/home/daytona/traffic-rag#$ROOT#g" \
    -e "s#TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site#TRAFFIC_RAG_PUBLIC_HOST=local-hoidapgiaothong.example.test#g" \
    -e "s#TRAFFIC_RAG_API_HOST=apihoidapgiaothong.pqt69.site#TRAFFIC_RAG_API_HOST=local-apihoidapgiaothong.example.test#g" \
    -e "s#TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site#TRAFFIC_RAG_OPS_HOST=local-opshoidapgiaothong.example.test#g" \
    -e "s#TRAFFIC_RAG_ALLOWED_ORIGIN=https://hoidapgiaothong.pqt69.site#TRAFFIC_RAG_ALLOWED_ORIGIN=https://local-hoidapgiaothong.example.test#g" \
    "$TEMPLATE" > "$ENV_FILE"
  chmod 600 "$ENV_FILE"
else
  chmod 600 "$ENV_FILE"
fi

sed "s#/home/daytona/traffic-rag#$ROOT#g" \
  "$REPO/deploy/daytona/cloudflared-config.example.yml" \
  > "$ROOT/supervisor/cloudflared-config.yml"

sed "s#/home/daytona/traffic-rag#$ROOT#g" \
  "$REPO/deploy/daytona/supervisord.conf" \
  > "$ROOT/supervisor/supervisord.conf"

cat >> "$ROOT/supervisor/supervisord.conf" <<EOF

[unix_http_server]
file=$ROOT/supervisor/supervisor.sock
chmod=0700

[rpcinterface:supervisor]
supervisor.rpcinterface_factory = supervisor.rpcinterface:make_main_rpcinterface

[supervisorctl]
serverurl=unix://$ROOT/supervisor/supervisor.sock
EOF

if [ "$CLOUDFLARED_AUTOSTART" != "true" ]; then
  python_snippet='
from pathlib import Path
p = Path("'"$ROOT"'/supervisor/supervisord.conf")
text = p.read_text()
section = "[program:cloudflared]\n"
start = text.index(section)
next_section = text.find("\n[program:", start + len(section))
if next_section == -1:
    next_section = len(text)
block = text[start:next_section].replace("autostart=true", "autostart=false", 1)
p.write_text(text[:start] + block + text[next_section:])
'
  if command -v python3 >/dev/null 2>&1; then
    python3 -c "$python_snippet"
  else
    sed -i '/^\[program:cloudflared\]/,/^\[program:/ s/autostart=true/autostart=false/' "$ROOT/supervisor/supervisord.conf"
  fi
fi

cat > "$ROOT/state/local-layout-manifest.txt" <<EOF
run_id=$RUN_ID
root=$ROOT
repo=$REPO
app_current=$(readlink -f "$ROOT/app/current")
corpus_current=$(readlink -f "$ROOT/corpus/current")
cloudflared_autostart=$CLOUDFLARED_AUTOSTART
created_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)
EOF

echo "local production-like layout prepared: $ROOT"
echo "app release: $APP_RELEASE"
echo "corpus release: $CORPUS_RELEASE"
echo "env file: $ENV_FILE"
echo "next: fill env placeholders, install WSL Python >=3.11, then run bootstrap-runtime.sh"
