#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/tuan/traffic-rag-demo}"
RELEASE="${1:-$ROOT/app/current}"
ENV_FILE="${TRAFFIC_RAG_ENV_FILE:-$ROOT/secrets/demo.env}"
CF_CONFIG="$ROOT/cloudflared/config.yml"
CF_BIN="${TRAFFIC_RAG_CLOUDFLARED_BIN:-/home/tuan/.local/bin/cloudflared}"

test -f "$ENV_FILE"
test "$(stat -c '%a' "$ENV_FILE")" = "600"
test -d "$RELEASE"
test -f "$RELEASE/pyproject.toml"
test -f "$RELEASE/.release-git-commit"
test -f "$RELEASE/.release-id"
grep -Eq '^[0-9a-f]{40}$' "$RELEASE/.release-git-commit"
grep -Eq '^[A-Za-z0-9][A-Za-z0-9._-]{7,127}$' "$RELEASE/.release-id"
METADATA_RELEASE_GIT_COMMIT="$(tr -d '\r\n' < "$RELEASE/.release-git-commit")"
if [ -n "${TRAFFIC_RAG_RELEASE_GIT_COMMIT:-}" ]; then
  test "$TRAFFIC_RAG_RELEASE_GIT_COMMIT" = "$METADATA_RELEASE_GIT_COMMIT"
fi
export TRAFFIC_RAG_RELEASE_GIT_COMMIT="$METADATA_RELEASE_GIT_COMMIT"
export TRAFFIC_RAG_RELEASE_ID="$(tr -d '\r\n' < "$RELEASE/.release-id")"
test -d "$ROOT/corpus/current"
test -f "$ROOT/corpus/current/corpus_v1_chunks.jsonl"
test -f "$ROOT/corpus/current/corpus-manifest.json"
test -f "$ROOT/supervisor/supervisord.conf"
test -f "$CF_CONFIG"
test "$(stat -c '%a' "$CF_CONFIG")" = "600"
test -x "$CF_BIN"

"$ROOT/venv/bin/python" -m traffic_rag.deploy_check --env-file "$ENV_FILE"
"$ROOT/venv/bin/python" -m traffic_rag.corpus_release validate "$ROOT/corpus/current" >/dev/null

grep -q -- "--no-proxy-headers" "$RELEASE/deploy/demo-local/run-api.sh"
grep -q -- "--port 8010" "$RELEASE/deploy/demo-local/run-api.sh"
grep -q "protocol: http2" "$CF_CONFIG"
grep -q "service: http://127.0.0.1:8010" "$CF_CONFIG"
grep -q "service: http_status:404" "$CF_CONFIG"
! grep -Eq '<[^>]+>|CHANGE_ME|REPLACE_ME|TODO' "$ENV_FILE" "$CF_CONFIG"

"$CF_BIN" --config="$CF_CONFIG" tunnel ingress validate
"$CF_BIN" --config="$CF_CONFIG" tunnel ingress rule \
  https://apihoidapgiaothong.pqt69.site/v1/session | grep -q "http://127.0.0.1:8010"
"$CF_BIN" --config="$CF_CONFIG" tunnel ingress rule \
  https://opshoidapgiaothong.pqt69.site/ops/health | grep -q "http://127.0.0.1:8010"
"$CF_BIN" --config="$CF_CONFIG" tunnel ingress rule \
  https://unknown.example.test/ | grep -q "http_status:404"

echo "demo preflight passed"
