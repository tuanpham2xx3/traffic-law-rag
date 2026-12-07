#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/canon-sessions.json"
SESS="p5-canon"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/canon-bridge"
DL_DIR="$BASE/extracted_c4"
mkdir -p "$DL_DIR"

ST=$(colab --config "$CFG" status -s "$SESS" 2>&1 || true)
echo "$ST" | grep -v '^\[colab\] A new version' | grep -v '^\[colab\] Run ' | grep -v '^\[colab\] To silence' || true
if ! echo "$ST" | grep -q "\[$SESS\]"; then
  echo "STATE=SESSION_MISSING"
  exit 3
fi

STATE_OUT=$(timeout 45 colab --config "$CFG" exec -s "$SESS" <<'PYEOF' 2>&1 || true
import os, subprocess
pid = open("/content/c4_driver.pid").read().strip() if os.path.exists("/content/c4_driver.pid") else ""
rc = open("/content/c4_driver.rc").read().strip() if os.path.exists("/content/c4_driver.rc") else ""
alive = False
if not rc and pid.isdigit():
    alive = subprocess.run(["kill", "-0", pid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
has_manifest = os.path.isfile("/content/canon/export_parts/export_manifest.json")
print(f"STATUS_SUMMARY pid={pid} alive={alive} rc={rc!r} has_manifest={has_manifest}")
if os.path.isfile("/content/c4_driver.log"):
    lines = open("/content/c4_driver.log", encoding="utf-8", errors="replace").read().splitlines()
    print("--- C4 LOG TAIL (last 30 lines) ---")
    for line in lines[-30:]:
        print(line)
PYEOF
)
echo "$STATE_OUT" | grep -v '^\[colab\] A new version' | grep -v '^\[colab\] Run ' | grep -v '^\[colab\] To silence' || true
if ! echo "$STATE_OUT" | grep -q "STATUS_SUMMARY"; then
  echo "[canon-c4] exec timed out/dropped; downloading /content/c4_driver.log via HTTP..."
  if timeout 30 colab --config "$CFG" download -s "$SESS" "/content/c4_driver.log" "$DL_DIR/c4_driver.log" >/dev/null 2>&1; then
    tail -n 30 "$DL_DIR/c4_driver.log" || true
  fi
fi

if echo "$STATE_OUT" | grep -q "alive=False rc='0' has_manifest=True"; then
  echo "[canon-c4] C4 finished rc=0! Downloading reports..."
  retry_download() {
    local src="$1"
    local dst="$2"
    local attempt
    for attempt in 1 2 3 4; do
      if timeout 300 colab --config "$CFG" download -s "$SESS" "$src" "$dst"; then
        return 0
      fi
      echo "[canon-c4] download attempt $attempt failed for $src -> $dst, retrying..."
      sleep 3
    done
    return 1
  }

  retry_download "/content/canon/export_parts/export_manifest.json" "$DL_DIR/export_manifest.json"
  retry_download "/content/canon/export_parts/canon_reports.zip" "$DL_DIR/canon_reports.zip"
  retry_download "/content/c4_driver.log" "$DL_DIR/c4_driver.log"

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
      echo "[canon-c4] Downloading Gate1+Gate2 winning ONNX artifact: $wf"
      retry_download "/content/canon/export_parts/$wf" "$DL_DIR/$wf"
    done
    echo "STATE=C4_DUAL_WINNER_DOWNLOADED"
    echo "[canon-c4] Stopping Colab VM $SESS..."
    colab --config "$CFG" stop -s "$SESS" || true
    python3 -c 'import json, os; p=os.path.expanduser("'"$CFG"'"); d=json.load(open(p)) if os.path.exists(p) else {}; print("canon_sessions=", len(d))'
    colab --config "$CFG" sessions || true
    colab usage || true
  else
    echo "STATE=C4_NO_STRICT_THRESHOLD_WINNER_VM_KEPT_ALIVE"
  fi
elif echo "$STATE_OUT" | grep -q "alive=False rc='[1-9]"; then
  timeout 120 colab --config "$CFG" download -s "$SESS" "/content/c4_driver.log" "$DL_DIR/c4_driver.log" || true
  echo "STATE=C4_FAILED"
  exit 2
else
  echo "STATE=RUNNING"
fi
