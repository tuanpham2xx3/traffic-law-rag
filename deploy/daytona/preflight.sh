#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="${TRAFFIC_RAG_ROOT:-/home/daytona/traffic-rag}"
ENV_FILE="$ROOT/secrets/production.env"

test -f "$ENV_FILE"
test "$(stat -c '%a' "$ENV_FILE")" = "600"
test -d "$ROOT/app/current"
test -d "$ROOT/corpus/current"
test -f "$ROOT/corpus/current/corpus_v1_chunks.jsonl"
test -f "$ROOT/corpus/current/corpus-manifest.json"
test -f "$ROOT/supervisor/supervisord.conf"
test -f "$ROOT/supervisor/cloudflared-config.yml"

PY_BIN="$ROOT/venv/bin/python"
if [ ! -x "$PY_BIN" ]; then
  if command -v python3 >/dev/null 2>&1; then
    PY_BIN="python3"
  else
    PY_BIN="python"
  fi
fi

"$PY_BIN" -m traffic_rag.deploy_check --env-file "$ENV_FILE"
"$PY_BIN" -m traffic_rag.corpus_release validate "$ROOT/corpus/current" >/dev/null

set -a
. "$ENV_FILE"
set +a

case "${TRAFFIC_RAG_RERANKER_ENABLED:-false}" in
  1|true|TRUE|yes|YES|on|ON)
    RERANKER_MODEL_PATH="${TRAFFIC_RAG_RERANKER_MODEL_PATH:-}"
    test -n "$RERANKER_MODEL_PATH"
    test -f "$RERANKER_MODEL_PATH"
    RERANKER_DIR="$(dirname "$RERANKER_MODEL_PATH")"
    test -f "$RERANKER_DIR/MANIFEST.json"
    "$PY_BIN" - "$RERANKER_DIR" "$RERANKER_MODEL_PATH" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

model_dir = Path(sys.argv[1])
model_path = Path(sys.argv[2])
manifest = json.loads((model_dir / "MANIFEST.json").read_text(encoding="utf-8"))
files = manifest.get("files") or []
if not files:
    raise SystemExit("ONNX MANIFEST.json contains no files")

expected_paths = set()
for entry in files:
    rel = str(entry["path"])
    expected_paths.add(rel)
    target = model_dir / rel
    if not target.is_file():
        raise SystemExit(f"Missing ONNX package file: {target}")
    actual_size = target.stat().st_size
    if actual_size != int(entry["size_bytes"]):
        raise SystemExit(f"Size mismatch for {rel}: {actual_size} != {entry['size_bytes']}")
    digest = hashlib.sha256()
    with target.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    actual_sha = digest.hexdigest()
    if actual_sha.lower() != str(entry["sha256"]).lower():
        raise SystemExit(f"SHA-256 mismatch for {rel}: {actual_sha} != {entry['sha256']}")

if model_path.name not in expected_paths and str(manifest.get("model_file") or "") != model_path.name:
    raise SystemExit(f"TRAFFIC_RAG_RERANKER_MODEL_PATH ({model_path.name}) is not verified in MANIFEST.json")
PY
    ;;
esac

if [ "${TRAFFIC_RAG_BACKUP_ENABLED:-false}" = "true" ] && [ "${TRAFFIC_RAG_BACKUP_PREFLIGHT_REQUIRED:-true}" = "true" ]; then
  "$PY_BIN" -m tools.ops.backup_health_check --env-file "$ENV_FILE"
fi

grep -q -- "--protocol http2" "$ROOT/supervisor/supervisord.conf"
grep -q "service: http://127.0.0.1:8000" "$ROOT/supervisor/cloudflared-config.yml"

if command -v docker >/dev/null 2>&1; then
  echo "docker CLI may exist, but production preflight does not require Docker"
fi

if command -v systemctl >/dev/null 2>&1; then
  echo "systemd is not part of this deployment contract"
fi

echo "daytona preflight passed"
