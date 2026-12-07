#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/exp2-sessions.json"
SESS="p5-exp2"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/colab-exp2"
DL_DIR="$BASE/extracted"
mkdir -p "$DL_DIR"

cleanup() {
  echo "=== [exp2-watch] Stopping Colab VM $SESS ==="
  colab --config "$CFG" stop -s "$SESS" || true
  echo "=== [exp2-watch] Sessions after stop ==="
  colab --config "$CFG" sessions || true
  echo "=== [exp2-watch] CU AFTER ==="
  colab usage || true
}
trap cleanup EXIT

echo "=== [exp2-watch] Waiting for running kernel on $SESS ==="
while true; do
  st=$(colab --config "$CFG" status -s "$SESS" 2>&1 || true)
  echo "[$(date +%H:%M:%S)] $st" | grep -E "^\[|Hardware|Status|Last" || true
  if echo "$st" | grep -q "Status: BUSY"; then
    sleep 30
    continue
  fi
  if echo "$st" | grep -q "Status: IDLE"; then
    echo "[exp2-watch] Kernel is IDLE!"
    break
  fi
  echo "[exp2-watch] Unexpected status, checking sessions..."
  colab --config "$CFG" sessions || true
  break
done

retry_download() {
  local src="$1"
  local dst="$2"
  local attempt
  for attempt in 1 2 3 4; do
    if timeout 300 colab --config "$CFG" download -s "$SESS" "$src" "$dst"; then
      return 0
    fi
    echo "[exp2-watch] download attempt $attempt failed for $src -> $dst, retrying..."
    sleep 3
  done
  return 1
}

if ! retry_download "/content/exp2/export_parts/export_manifest.json" "$DL_DIR/export_manifest.json"; then
  echo "[exp2-watch] export_manifest.json not ready yet; inspecting kernel log and resuming driver with --timeout 3600..."
  colab --config "$CFG" log -s "$SESS" -n 25 || true
  colab --config "$CFG" exec --timeout 3600 -s "$SESS" -f "$BASE/colab_exp2_driver.py"
  retry_download "/content/exp2/export_parts/export_manifest.json" "$DL_DIR/export_manifest.json"
fi

echo "[exp2-watch] Downloading exp2_reports.zip..."
retry_download "/content/exp2/export_parts/exp2_reports.zip" "$DL_DIR/exp2_reports.zip"

WIN_PARTS=$(python3 -c '
import json, sys
m = json.load(open(sys.argv[1]))
for w in m.get("winners", []):
    for p in w.get("parts", []):
        print(p)
' "$DL_DIR/export_manifest.json")

for wp in $WIN_PARTS; do
  echo "[exp2-watch] Downloading winning ONNX part: $wp"
  retry_download "/content/exp2/export_parts/$wp" "$DL_DIR/$wp"
done

echo "[exp2-watch] COMPLETE!"
