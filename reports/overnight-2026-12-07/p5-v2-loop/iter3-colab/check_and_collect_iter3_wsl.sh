#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/iter3-sessions.json"
SESS="p5-iter3"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab"
DL_DIR="$BASE/extracted"
mkdir -p "$DL_DIR"

ST=$(colab --config "$CFG" status -s "$SESS" 2>&1 || true)
echo "$ST" | grep -v '^\[colab\] A new version' | grep -v '^\[colab\] Run ' | grep -v '^\[colab\] To silence' || true
if ! echo "$ST" | grep -q "\[$SESS\]"; then
  echo "STATE=SESSION_MISSING"
  exit 3
fi

if echo "$ST" | grep -q "Status: BUSY"; then
  echo "STATE=KERNEL_BUSY"
  exit 0
fi

STATE_OUT=$(colab --config "$CFG" exec -s "$SESS" <<'PYEOF'
import os, subprocess
pid = open("/content/iter3_driver.pid").read().strip() if os.path.exists("/content/iter3_driver.pid") else ""
rc = open("/content/iter3_driver.rc").read().strip() if os.path.exists("/content/iter3_driver.rc") else ""
alive = False
if pid.isdigit():
    alive = subprocess.run(["kill", "-0", pid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
has_manifest = os.path.isfile("/content/iter3/export_parts/export_manifest.json")
print(f"STATUS_SUMMARY pid={pid} alive={alive} rc={rc!r} has_manifest={has_manifest}")
if os.path.isfile("/content/iter3_driver.log"):
    lines = open("/content/iter3_driver.log", encoding="utf-8", errors="replace").read().splitlines()
    print("--- LOG TAIL (last 25 lines) ---")
    for line in lines[-25:]:
        print(line)
PYEOF
)
echo "$STATE_OUT" | grep -v '^\[colab\] A new version' | grep -v '^\[colab\] Run ' | grep -v '^\[colab\] To silence' || true

if echo "$STATE_OUT" | grep -q "rc='0' has_manifest=True"; then
  echo "[iter3] Driver finished rc=0! Downloading reports..."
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

  retry_download "/content/iter3/export_parts/export_manifest.json" "$DL_DIR/export_manifest.json"
  retry_download "/content/iter3/export_parts/iter3_reports.zip" "$DL_DIR/iter3_reports.zip"
  retry_download "/content/iter3_driver.log" "$DL_DIR/iter3_driver.log"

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

  echo "[iter3] Stopping Colab VM $SESS..."
  colab --config "$CFG" stop -s "$SESS" || true
  echo "[iter3] Sessions after stop:"
  colab --config "$CFG" sessions || true
  echo "[iter3] CU AFTER:"
  colab usage || true
  echo "STATE=ALL_COMPLETE"
elif echo "$STATE_OUT" | grep -q "alive=False rc='[1-9]"; then
  echo "STATE=DRIVER_FAILED"
  exit 2
else
  echo "STATE=RUNNING"
fi
