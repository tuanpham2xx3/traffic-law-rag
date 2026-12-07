#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/exp2-sessions.json"
SESS="p5-exp2"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/colab-exp2"
DL_DIR="$BASE/extracted"

mkdir -p "$(dirname "$CFG")" "$DL_DIR"

echo "=== [exp2] CU BEFORE ==="
colab usage || true

cleanup() {
  echo "=== [exp2] Stopping Colab VM $SESS ==="
  colab --config "$CFG" stop -s "$SESS" || true
  echo "=== [exp2] Sessions after stop ==="
  colab --config "$CFG" sessions || true
  echo "=== [exp2] CU AFTER ==="
  colab usage || true
}
trap cleanup EXIT

PROVISIONED=0
if colab --config "$CFG" status -s "$SESS" 2>&1 | grep -q "^\[$SESS\]"; then
  echo "[exp2] Reusing live session $SESS"
  PROVISIONED=1
else
  for gpu in L4 A100 H100 T4; do
    echo "[exp2] Trying GPU=$gpu (timeout 120s)..."
    set +e
    timeout 120 colab --config "$CFG" new -s "$SESS" --gpu "$gpu"
    rc=$?
    set -e
    if [ "$rc" -eq 0 ]; then
      PROVISIONED=1
      echo "[exp2] Provisioned $SESS on GPU=$gpu"
      break
    fi
    echo "[exp2] GPU=$gpu failed/timed out (rc=$rc), cleaning up and trying next..."
    colab --config "$CFG" stop -s "$SESS" >/dev/null 2>&1 || true
    colab --config "$CFG" sessions >/dev/null 2>&1 || true
  done
fi

if [ "$PROVISIONED" -ne 1 ]; then
  echo "[exp2] ERROR: Could not provision any GPU"
  exit 1
fi

colab --config "$CFG" status -s "$SESS"
echo "print('VM_KERNEL_READY')" | colab --config "$CFG" exec -s "$SESS"

echo "[exp2] Uploading lite payload parts..."
/opt/colab-cli/bin/python -u "$BASE/upload_exp2_lite.py"

echo "[exp2] Executing colab_exp2_driver.py on Colab VM..."
colab --config "$CFG" exec --timeout 3600 -s "$SESS" -f "$BASE/colab_exp2_driver.py"

retry_download() {
  local src="$1"
  local dst="$2"
  local attempt
  for attempt in 1 2 3 4; do
    if timeout 300 colab --config "$CFG" download -s "$SESS" "$src" "$dst"; then
      return 0
    fi
    echo "[exp2] download attempt $attempt failed for $src -> $dst, retrying..."
    sleep 3
  done
  echo "[exp2] ERROR: download failed after 4 attempts: $src -> $dst"
  return 1
}

echo "[exp2] Downloading export_manifest.json and exp2_reports.zip..."
retry_download "/content/exp2/export_parts/export_manifest.json" "$DL_DIR/export_manifest.json"
retry_download "/content/exp2/export_parts/exp2_reports.zip" "$DL_DIR/exp2_reports.zip"

WIN_PARTS=$(python3 -c '
import json, sys
m = json.load(open(sys.argv[1]))
for w in m.get("winners", []):
    for p in w.get("parts", []):
        print(p)
' "$DL_DIR/export_manifest.json")

for wp in $WIN_PARTS; do
  echo "[exp2] Downloading winning ONNX part: $wp"
  retry_download "/content/exp2/export_parts/$wp" "$DL_DIR/$wp"
done

echo "[exp2] COMPLETE!"
