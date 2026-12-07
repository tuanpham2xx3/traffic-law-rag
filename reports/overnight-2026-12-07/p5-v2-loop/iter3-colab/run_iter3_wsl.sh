#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/iter3-sessions.json"
SESS="p5-iter3"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab"
DL_DIR="$BASE/extracted"

mkdir -p "$(dirname "$CFG")" "$DL_DIR"

echo "=== [iter3] CU BEFORE ==="
colab usage || true

cleanup() {
  echo "=== [iter3] Stopping Colab VM $SESS ==="
  colab --config "$CFG" stop -s "$SESS" || true
  echo "=== [iter3] Sessions after stop ==="
  colab --config "$CFG" sessions || true
  echo "=== [iter3] CU AFTER ==="
  colab usage || true
}
trap cleanup EXIT

PROVISIONED=0
if colab --config "$CFG" status -s "$SESS" 2>&1 | grep -q "^\[$SESS\]"; then
  echo "[iter3] Reusing live session $SESS"
  PROVISIONED=1
else
  for gpu in A100 L4 H100 T4; do
    echo "[iter3] Trying GPU=$gpu (timeout 90s)..."
    set +e
    timeout 90 colab --config "$CFG" new -s "$SESS" --gpu "$gpu"
    rc=$?
    set -e
    if [ "$rc" -eq 0 ]; then
      PROVISIONED=1
      echo "[iter3] Provisioned $SESS on GPU=$gpu"
      break
    fi
    echo "[iter3] GPU=$gpu failed/timed out (rc=$rc), cleaning up and trying next..."
    colab --config "$CFG" stop -s "$SESS" >/dev/null 2>&1 || true
    colab --config "$CFG" sessions >/dev/null 2>&1 || true
  done
fi

if [ "$PROVISIONED" -ne 1 ]; then
  echo "[iter3] ERROR: Could not provision any GPU"
  exit 1
fi

colab --config "$CFG" status -s "$SESS"
echo "print('VM_KERNEL_READY')" | colab --config "$CFG" exec -s "$SESS"

echo "[iter3] Uploading lite payload parts..."
/opt/colab-cli/bin/python -u "$BASE/upload_lite.py"

retry_upload() {
  local src="$1"
  local dst="$2"
  local attempt
  for attempt in 1 2 3 4; do
    if timeout 180 colab --config "$CFG" upload -s "$SESS" "$src" "$dst"; then
      return 0
    fi
    echo "[iter3] upload attempt $attempt failed for $src -> $dst, retrying..."
    sleep 3
  done
  echo "[iter3] ERROR: upload failed after 4 attempts: $src -> $dst"
  return 1
}

echo "[iter3] Uploading p5_iter3_eval.zip and driver helper scripts..."
retry_upload "$BASE/upload_parts/p5_iter3_eval.zip" "/content/p5_iter3_eval.zip"
retry_upload "$BASE/colab_iter3_score_replay.py" "/content/colab_iter3_score_replay.py"
retry_upload "$BASE/colab_iter3_train.py" "/content/colab_iter3_train.py"

echo "[iter3] Executing colab_iter3_driver.py on Colab VM..."
colab --config "$CFG" exec -s "$SESS" --timeout 1800 -f "$BASE/colab_iter3_driver.py"

retry_download() {
  local src="$1"
  local dst="$2"
  local attempt
  for attempt in 1 2 3 4; do
    if timeout 300 colab --config "$CFG" download -s "$SESS" "$src" "$dst"; then
      return 0
    fi
    echo "[iter3] download attempt $attempt failed for $src -> $dst, retrying..."
    sleep 3
  done
  echo "[iter3] ERROR: download failed after 4 attempts: $src -> $dst"
  return 1
}

echo "[iter3] Downloading export_manifest.json and iter3_reports.zip..."
retry_download "/content/iter3/export_parts/export_manifest.json" "$DL_DIR/export_manifest.json"
retry_download "/content/iter3/export_parts/iter3_reports.zip" "$DL_DIR/iter3_reports.zip"

WIN_FILES=$(python3 -c '
import json, sys
m = json.load(open(sys.argv[1]))
items = m if isinstance(m, list) else m.get("winners", [])
for w in items:
    if w.get("gate1_pass") and w.get("gate2_pass"):
        rid = w["run_id"]
        print(f"{rid}_onnx_int8.parts.json")
        for p in w.get("parts", []):
            print(p)
' "$DL_DIR/export_manifest.json")

if [ -n "$WIN_FILES" ]; then
  for wf in $WIN_FILES; do
    echo "[iter3] Downloading Gate1+Gate2 winning ONNX artifact: $wf"
    retry_download "/content/iter3/export_parts/$wf" "$DL_DIR/$wf"
  done
else
  echo "[iter3] No candidate passed BOTH Gate 1 and Gate 2; skipping ONNX binary download."
fi

echo "[iter3] COMPLETE!"
