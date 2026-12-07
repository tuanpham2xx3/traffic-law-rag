#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/iter3-sessions.json"
SESS="p5-iter3"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab"
DL_DIR="$BASE/extracted"

mkdir -p "$(dirname "$CFG")" "$DL_DIR"

echo "=== [iter3] CU BEFORE ==="
colab usage || true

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

echo "[iter3] Uploading p5_iter3_eval.zip and driver scripts..."
retry_upload "$BASE/upload_parts/p5_iter3_eval.zip" "/content/p5_iter3_eval.zip"
retry_upload "$BASE/colab_iter3_score_replay.py" "/content/colab_iter3_score_replay.py"
retry_upload "$BASE/colab_iter3_train.py" "/content/colab_iter3_train.py"
retry_upload "$BASE/colab_iter3_driver.py" "/content/colab_iter3_driver.py"

echo "[iter3] Launching colab_iter3_driver.py detached on Colab VM..."
colab --config "$CFG" exec -s "$SESS" <<'PYEOF'
import os
import subprocess

for p in ("/content/iter3_driver.rc", "/content/iter3_driver.pid"):
    if os.path.exists(p):
        os.remove(p)

cmd = "python3 -u -B /content/colab_iter3_driver.py > /content/iter3_driver.log 2>&1; echo $? > /content/iter3_driver.rc"
proc = subprocess.Popen(
    ["bash", "-c", cmd],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    start_new_session=True,
)
with open("/content/iter3_driver.pid", "w", encoding="utf-8") as f:
    f.write(str(proc.pid))
print("DETACHED_PID", proc.pid, flush=True)
PYEOF

echo "[iter3] Detached launch complete. Kernel remains IDLE and safe to poll."
