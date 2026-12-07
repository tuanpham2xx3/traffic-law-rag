#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/canon-sessions.json"
SESS="p5-canon"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/canon-bridge"
ITER3_BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab"
DL_DIR="$BASE/extracted"

mkdir -p "$(dirname "$CFG")" "$DL_DIR"

echo "=== [canon-bridge] CU BEFORE ==="
colab usage || true

PROVISIONED=0
if colab --config "$CFG" status -s "$SESS" 2>&1 | grep -q "^\[$SESS\]"; then
  echo "[canon-bridge] Reusing live session $SESS"
  PROVISIONED=1
else
  for gpu in A100 H100 L4 T4; do
    echo "[canon-bridge] Trying GPU=$gpu (timeout 120s)..."
    set +e
    timeout 120 colab --config "$CFG" new -s "$SESS" --gpu "$gpu"
    rc=$?
    set -e
    if [ "$rc" -eq 0 ]; then
      PROVISIONED=1
      echo "[canon-bridge] Provisioned $SESS on GPU=$gpu"
      break
    fi
    echo "[canon-bridge] GPU=$gpu failed/timed out (rc=$rc), cleaning up and trying next..."
    colab --config "$CFG" stop -s "$SESS" >/dev/null 2>&1 || true
    colab --config "$CFG" sessions >/dev/null 2>&1 || true
  done
fi

if [ "$PROVISIONED" -ne 1 ]; then
  echo "[canon-bridge] ERROR: Could not provision any GPU"
  exit 1
fi

colab --config "$CFG" status -s "$SESS"
echo "print('VM_KERNEL_READY')" | colab --config "$CFG" exec -s "$SESS"

echo "[canon-bridge] Uploading lite payload parts..."
/opt/colab-cli/bin/python -u "$BASE/upload_lite_canon.py"

retry_upload() {
  local src="$1"
  local dst="$2"
  local attempt
  for attempt in 1 2 3 4; do
    if timeout 180 colab --config "$CFG" upload -s "$SESS" "$src" "$dst"; then
      return 0
    fi
    echo "[canon-bridge] upload attempt $attempt failed for $src -> $dst, retrying..."
    sleep 3
  done
  echo "[canon-bridge] ERROR: upload failed after 4 attempts: $src -> $dst"
  return 1
}

echo "[canon-bridge] Uploading p5_iter3_eval.zip and canon-bridge scripts..."
retry_upload "$ITER3_BASE/upload_parts/p5_iter3_eval.zip" "/content/p5_iter3_eval.zip"
retry_upload "$BASE/colab_canon_score_replay.py" "/content/colab_canon_score_replay.py"
retry_upload "$BASE/colab_canon_train.py" "/content/colab_canon_train.py"
retry_upload "$BASE/colab_canon_driver.py" "/content/colab_canon_driver.py"

echo "[canon-bridge] Launching colab_canon_driver.py detached on Colab VM..."
colab --config "$CFG" exec -s "$SESS" <<'PYEOF'
import os
import subprocess

for p in ("/content/canon_driver.rc", "/content/canon_driver.pid"):
    if os.path.exists(p):
        os.remove(p)

cmd = "python3 -u -B /content/colab_canon_driver.py > /content/canon_driver.log 2>&1; echo $? > /content/canon_driver.rc"
proc = subprocess.Popen(
    ["bash", "-c", cmd],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    start_new_session=True,
)
with open("/content/canon_driver.pid", "w", encoding="utf-8") as f:
    f.write(str(proc.pid))
print("DETACHED_PID", proc.pid, flush=True)
PYEOF

echo "[canon-bridge] Detached launch complete. Kernel remains IDLE and safe to poll."
