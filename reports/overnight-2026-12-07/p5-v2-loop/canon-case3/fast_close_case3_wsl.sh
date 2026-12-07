#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/canon3-sessions.json"
SESS="p5-case3"
DL_DIR="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/canon-case3/extracted"
mkdir -p "$DL_DIR"

cleanup() {
  echo "[fast-close] Stopping Colab VM $SESS..."
  timeout -k 5 45 colab --config "$CFG" stop -s "$SESS" || true
  echo "[fast-close] Local canon3-sessions.json count:"
  python3 -c 'import json, os; p=os.path.expanduser("'"$CFG"'"); d=json.load(open(p)) if os.path.exists(p) else {}; print("canon3_sessions=", len(d))'
  echo "[fast-close] Server sessions:"
  timeout -k 5 30 colab --config "$CFG" sessions || true
  echo "[fast-close] CU AFTER:"
  timeout -k 5 30 colab usage || true
}
trap cleanup EXIT

ST=$(timeout -k 5 30 colab --config "$CFG" status -s "$SESS" 2>&1 || true)
echo "$ST" | grep -v '^\[colab\] A new version' | grep -v '^\[colab\] Run ' | grep -v '^\[colab\] To silence' || true
if ! echo "$ST" | grep -q "\[$SESS\]"; then
  echo "STATE=SESSION_MISSING"
  exit 0
fi

# Stop detached background driver/ONNX eval on VM cleanly
timeout -k 5 25 colab --config "$CFG" exec -s "$SESS" <<'PYEOF' || true
import subprocess
subprocess.run(["pkill", "-f", "colab_case3_driver.py"], check=False)
subprocess.run(["pkill", "-f", "quantize_onnx.py"], check=False)
subprocess.run(["pkill", "-f", "eval_gate2.py"], check=False)
print("STOPPED_VM_PROCESSES")
PYEOF

for pair in \
  "/content/case3_driver.log:$DL_DIR/case3_driver.log" \
  "/content/canon3/gpu-preflight.json:$DL_DIR/gpu-preflight.json" \
  "/content/canon3/canonical_fp32/canonical_fp32_meta.json:$DL_DIR/canonical_fp32_meta.json" \
  "/content/canon3/step0/s431_step0_summary.json:$DL_DIR/s431_step0_summary.json" \
  "/content/canon3/step0/replay_step0_summary.json:$DL_DIR/replay_step0_summary.json" \
  "/content/canon3/runs/Case3A_MultiTeacher_Canon65/Case3A_MultiTeacher_Canon65_summary.json:$DL_DIR/Case3A_MultiTeacher_Canon65_summary.json" \
  "/content/canon3/runs/Case3B_MultiTeacher_LowLR_3ep/Case3B_MultiTeacher_LowLR_3ep_summary.json:$DL_DIR/Case3B_MultiTeacher_LowLR_3ep_summary.json" \
  "/content/canon3/soup/soup_val70_results.json:$DL_DIR/soup_val70_results.json" \
  "/content/canon3/eval_onnx/case3_eval_summary.json:$DL_DIR/case3_eval_summary.json"
do
  src="${pair%%:*}"
  dst="${pair##*:}"
  if timeout -k 5 60 colab --config "$CFG" download -s "$SESS" "$src" "$dst" >/dev/null 2>&1; then
    echo "DOWNLOADED: $dst"
  else
    echo "SKIPPED (not present): $src"
  fi
done
