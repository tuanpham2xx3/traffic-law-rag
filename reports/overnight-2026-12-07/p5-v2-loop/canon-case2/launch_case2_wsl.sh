#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/canon2-sessions.json"
SESS="p5-case2"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/canon-case2"
ITER3_BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab"
DL_DIR="$BASE/extracted"

mkdir -p "$(dirname "$CFG")" "$DL_DIR"

echo "=== [p5-canon-case2] CU BEFORE ==="
colab usage | tee "$DL_DIR/cu_before.txt" || true

PROVISIONED=0
if colab --config "$CFG" status -s "$SESS" 2>&1 | grep -q "^\[$SESS\]"; then
  echo "[p5-canon-case2] Reusing live session $SESS"
  PROVISIONED=1
else
  for gpu in A100 H100 L4 T4; do
    echo "[p5-canon-case2] Trying GPU=$gpu (timeout 120s)..."
    set +e
    timeout 120 colab --config "$CFG" new -s "$SESS" --gpu "$gpu"
    rc=$?
    set -e
    if [ "$rc" -eq 0 ]; then
      PROVISIONED=1
      echo "[p5-canon-case2] Provisioned $SESS on GPU=$gpu"
      break
    fi
    echo "[p5-canon-case2] GPU=$gpu failed/timed out (rc=$rc), cleaning up and trying next..."
    colab --config "$CFG" stop -s "$SESS" >/dev/null 2>&1 || true
    colab --config "$CFG" sessions >/dev/null 2>&1 || true
  done
fi

if [ "$PROVISIONED" -ne 1 ]; then
  echo "[p5-canon-case2] ERROR: Could not provision any GPU"
  exit 1
fi

colab --config "$CFG" status -s "$SESS"
echo "print('VM_KERNEL_READY')" | colab --config "$CFG" exec -s "$SESS"

echo "[p5-canon-case2] Uploading lite payload parts..."
/opt/colab-cli/bin/python -u "$BASE/upload_lite_case2.py"

retry_upload() {
  local src="$1"
  local dst="$2"
  local attempt
  for attempt in 1 2 3 4; do
    if timeout 180 colab --config "$CFG" upload -s "$SESS" "$src" "$dst"; then
      return 0
    fi
    echo "[p5-canon-case2] upload attempt $attempt failed for $src -> $dst, retrying..."
    sleep 3
  done
  echo "[p5-canon-case2] ERROR: upload failed after 4 attempts: $src -> $dst"
  return 1
}

echo "[p5-canon-case2] Uploading p5_iter3_eval.zip and case2 scripts..."
retry_upload "$ITER3_BASE/upload_parts/p5_iter3_eval.zip" "/content/p5_iter3_eval.zip"
retry_upload "$BASE/colab_case2_score_replay.py" "/content/colab_case2_score_replay.py"
retry_upload "$BASE/colab_case2_train.py" "/content/colab_case2_train.py"
retry_upload "$BASE/colab_case2_driver.py" "/content/colab_case2_driver.py"

echo "[p5-canon-case2] Launching colab_case2_driver.py detached on Colab VM..."
colab --config "$CFG" exec -s "$SESS" <<'PYEOF'
import os
import subprocess

for p in ("/content/case2_driver.rc", "/content/case2_driver.pid"):
    if os.path.exists(p):
        os.remove(p)

cmd = "nohup python3 -u -B /content/colab_case2_driver.py > /content/case2_driver.log 2>&1; echo $? > /content/case2_driver.rc"
proc = subprocess.Popen(
    ["bash", "-c", cmd],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    start_new_session=True,
)
with open("/content/case2_driver.pid", "w", encoding="utf-8") as f:
    f.write(str(proc.pid))
print("DETACHED_PID", proc.pid, flush=True)
PYEOF

echo "[p5-canon-case2] Detached launch complete. Kernel remains IDLE and safe to poll."
