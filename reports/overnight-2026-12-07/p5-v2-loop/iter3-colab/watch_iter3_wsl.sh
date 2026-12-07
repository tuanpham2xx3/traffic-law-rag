#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/iter3-sessions.json"
SESS="p5-iter3"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab"
DL_DIR="$BASE/extracted"
mkdir -p "$DL_DIR"

retry_download() {
  local src="$1"
  local dst="$2"
  local attempt
  for attempt in 1 2 3 4; do
    if timeout 300 colab --config "$CFG" download -s "$SESS" "$src" "$dst"; then
      return 0
    fi
    echo "[watch-iter3] download attempt $attempt failed for $src -> $dst, retrying..."
    sleep 3
  done
  echo "[watch-iter3] ERROR: download failed after 4 attempts: $src -> $dst"
  return 1
}

while true; do
  TS=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
  ST=$(colab --config "$CFG" status -s "$SESS" 2>&1 || true)
  echo "=== [$TS] STATUS ==="
  echo "$ST" | grep -v '^\[colab\] A new version' | grep -v '^\[colab\] Run ' | grep -v '^\[colab\] To silence' || true

  if ! echo "$ST" | grep -q "\[$SESS\]"; then
    echo "[watch-iter3] ERROR: Session $SESS is no longer active!"
    exit 3
  fi

  for d in /content/iter3 /content/iter3/r1_warmstart_run /content/iter3/step0_replay /content/iter3/runs /content/iter3/eval_onnx /content/iter3/export_parts; do
    OUT=$(colab --config "$CFG" ls -s "$SESS" "$d" 2>/dev/null | grep -v '^\[colab\]' || true)
    if [ -n "$OUT" ]; then
      echo "-- $d --"
      echo "$OUT"
    fi
  done

  if echo "$ST" | grep -q "Status: IDLE"; then
    echo "[watch-iter3] Kernel is IDLE. Checking for export_manifest.json..."
    if colab --config "$CFG" ls -s "$SESS" /content/iter3/export_parts 2>/dev/null | grep -q "export_manifest.json"; then
      echo "[watch-iter3] export_manifest.json found! Downloading reports..."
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
          echo "[watch-iter3] Downloading Gate1+Gate2 winning ONNX artifact: $wf"
          retry_download "/content/iter3/export_parts/$wf" "$DL_DIR/$wf"
        done
      else
        echo "[watch-iter3] No candidate passed BOTH Gate 1 and Gate 2; skipping ONNX binary download."
      fi

      echo "[watch-iter3] Stopping Colab VM $SESS..."
      colab --config "$CFG" stop -s "$SESS" || true
      echo "[watch-iter3] Sessions after stop:"
      colab --config "$CFG" sessions || true
      echo "[watch-iter3] CU AFTER:"
      colab usage || true
      echo "[watch-iter3] ALL_COMPLETE"
      exit 0
    else
      echo "[watch-iter3] Kernel IDLE without export_manifest.json! Leaving VM alive for inspection."
      exit 2
    fi
  fi

  sleep 60
done
