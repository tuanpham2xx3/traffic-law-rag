#!/usr/bin/env bash
set -euo pipefail

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
RELEASE_DIR="${1:?usage: install-release.sh /path/to/app-release-dir}"

test -d "$RELEASE_DIR"
test -f "$RELEASE_DIR/pyproject.toml"

mkdir -p "$ROOT/app/releases"
CURRENT_TARGET="$(readlink -f "$ROOT/app/current" 2>/dev/null || true)"
if [ -n "$CURRENT_TARGET" ] && [ -d "$CURRENT_TARGET" ]; then
  ln -sfn "$CURRENT_TARGET" "$ROOT/app/previous"
fi

ln -sfn "$(readlink -f "$RELEASE_DIR")" "$ROOT/app/current"
"$ROOT/venv/bin/python" -m pip install -e "$ROOT/app/current[production]"

"$ROOT/app/current/deploy/daytona/preflight.sh"
supervisorctl -c "$ROOT/supervisor/supervisord.conf" reread
supervisorctl -c "$ROOT/supervisor/supervisord.conf" update
supervisorctl -c "$ROOT/supervisor/supervisord.conf" restart traffic-rag-api
"$ROOT/app/current/deploy/daytona/smoke.sh"

echo "release installed: $RELEASE_DIR"
