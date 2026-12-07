#!/usr/bin/env bash
set -euo pipefail

CFG="/root/.config/colab-cli/canon-sessions.json"
SESS="p5-canon"
BASE="/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/canon-bridge"

echo "[canon-c4] Checking p5-canon status..."
colab --config "$CFG" status -s "$SESS"

echo "[canon-c4] Uploading colab_canon_c4.py..."
timeout 120 colab --config "$CFG" upload -s "$SESS" "$BASE/colab_canon_c4.py" "/content/colab_canon_c4.py"

echo "[canon-c4] Launching colab_canon_c4.py detached on Colab VM..."
timeout 60 colab --config "$CFG" exec -s "$SESS" <<'PYEOF'
import os
import subprocess

for p in ("/content/c4_driver.rc", "/content/c4_driver.pid", "/content/canon/export_parts/export_manifest.json"):
    if os.path.exists(p):
        os.remove(p)

cmd = "python3 -u -B /content/colab_canon_c4.py > /content/c4_driver.log 2>&1; echo $? > /content/c4_driver.rc"
proc = subprocess.Popen(
    ["bash", "-c", cmd],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    start_new_session=True,
)
with open("/content/c4_driver.pid", "w", encoding="utf-8") as f:
    f.write(str(proc.pid))
print("DETACHED_C4_PID", proc.pid, flush=True)
PYEOF

echo "[canon-c4] Detached launch complete."
