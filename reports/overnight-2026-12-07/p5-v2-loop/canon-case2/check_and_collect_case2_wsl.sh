#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/canon2-sessions.json"
SESS="p5-case2"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/canon-case2"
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
pid = open("/content/case2_driver.pid").read().strip() if os.path.exists("/content/case2_driver.pid") else ""
rc = open("/content/case2_driver.rc").read().strip() if os.path.exists("/content/case2_driver.rc") else ""
alive = False
if pid.isdigit():
    alive = subprocess.run(["kill", "-0", pid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
has_manifest = os.path.isfile("/content/canon2/export_parts/export_manifest.json")
print(f"STATUS_SUMMARY pid={pid} alive={alive} rc={rc!r} has_manifest={has_manifest}")
if os.path.isfile("/content/case2_driver.log"):
    lines = open("/content/case2_driver.log", encoding="utf-8", errors="replace").read().splitlines()
    print("--- LOG TAIL (last 30 lines) ---")
    for line in lines[-30:]:
        print(line)
PYEOF
)
echo "$STATE_OUT" | grep -v '^\[colab\] A new version' | grep -v '^\[colab\] Run ' | grep -v '^\[colab\] To silence' || true

if echo "$STATE_OUT" | grep -q "alive=False rc='0' has_manifest=True"; then
  echo "[p5-canon-case2] Driver finished rc=0! Downloading reports..."
  retry_download() {
    local src="$1"
    local dst="$2"
    local attempt
    for attempt in 1 2 3 4; do
      if timeout 300 colab --config "$CFG" download -s "$SESS" "$src" "$dst"; then
        return 0
      fi
      echo "[p5-canon-case2] download attempt $attempt failed for $src -> $dst, retrying..."
      sleep 3
    done
    echo "[p5-canon-case2] ERROR: download failed after 4 attempts: $src -> $dst"
    return 1
  }

  retry_download "/content/canon2/export_parts/export_manifest.json" "$DL_DIR/export_manifest.json"
  retry_download "/content/canon2/export_parts/case2_reports.zip" "$DL_DIR/case2_reports.zip"
  retry_download "/content/case2_driver.log" "$DL_DIR/case2_driver.log"

  WIN_FILES=$(python3 -c '
import json, sys
m = json.load(open(sys.argv[1]))
for w in m.get("winners", []):
    if w.get("gate1_pass") and w.get("gate2_pass"):
        vid = w["variant_id"]
        print(f"{vid}_onnx_int8.parts.json")
        for p in w.get("parts", []):
            print(p)
' "$DL_DIR/export_manifest.json")

  if [ -n "$WIN_FILES" ]; then
    for wf in $WIN_FILES; do
      echo "[p5-canon-case2] Downloading Gate1+Gate2 winning ONNX artifact: $wf"
      retry_download "/content/canon2/export_parts/$wf" "$DL_DIR/$wf"
    done
    echo "[p5-canon-case2] Stopping Colab VM $SESS..."
    colab --config "$CFG" stop -s "$SESS" || true
    echo "[p5-canon-case2] Local canon2-sessions.json count:"
    python3 -c 'import json, os; p=os.path.expanduser("'"$CFG"'"); d=json.load(open(p)) if os.path.exists(p) else {}; print("canon2_sessions=", len(d))'
    echo "[p5-canon-case2] CU AFTER:"
    colab usage | tee "$DL_DIR/cu_after.txt" || true
    echo "STATE=ALL_COMPLETE"
  else
    echo "[p5-canon-case2] No export_manifest winners yet (check T4 latency/rounding in case2_reports.zip before stopping VM)."
    echo "STATE=COMPLETE_NO_AUTO_PACK_VM_KEPT_ALIVE"
  fi
elif echo "$STATE_OUT" | grep -q "alive=False rc='[1-9]"; then
  echo "[p5-canon-case2] Driver failed! Downloading log and stopping VM..."
  timeout 120 colab --config "$CFG" download -s "$SESS" "/content/case2_driver.log" "$DL_DIR/case2_driver.log" || true
  colab --config "$CFG" stop -s "$SESS" || true
  echo "STATE=DRIVER_FAILED"
  exit 2
else
  echo "STATE=RUNNING"
fi
