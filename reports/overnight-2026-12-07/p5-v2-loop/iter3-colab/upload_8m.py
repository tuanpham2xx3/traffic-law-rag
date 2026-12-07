from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import subprocess
import time

CFG = "/root/.config/colab-cli/iter3-sessions.json"
DIR_8M = Path("/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/upload_parts_8m")

ls_out = subprocess.check_output(["colab", "--config", CFG, "ls", "/content"], text=True)
existing = {line.strip().rstrip("/") for line in ls_out.splitlines() if line.strip()}

files = sorted(p for p in DIR_8M.iterdir() if p.is_file() and p.name not in existing)
print(f"Remaining 8MB subparts to upload: {len(files)} (skipping {len(list(DIR_8M.iterdir())) - len(files)} existing)", flush=True)


def upload_one(p: Path) -> str:
    remote = f"/content/{p.name}"
    for attempt in range(1, 5):
        try:
            res = subprocess.run(
                ["colab", "--config", CFG, "upload", "-s", "p5-iter3", str(p), remote],
                capture_output=True,
                text=True,
                timeout=90,
            )
            if res.returncode == 0:
                return p.name
            msg = (res.stdout + "\n" + res.stderr).strip().splitlines()[-1:] or ["rc=" + str(res.returncode)]
            print(f"RETRY {p.name} attempt={attempt}: {msg[0]}", flush=True)
        except subprocess.TimeoutExpired:
            print(f"TIMEOUT {p.name} attempt={attempt}", flush=True)
        time.sleep(2 * attempt)
    raise RuntimeError(f"Failed to upload {p.name}")


done = 0
with ThreadPoolExecutor(max_workers=2) as pool:
    futs = [pool.submit(upload_one, f) for f in files]
    for fut in as_completed(futs):
        name = fut.result()
        done += 1
        if done % 10 == 0 or done == len(files):
            print(f"Uploaded {done}/{len(files)} ({name})", flush=True)

print("ALL_8M_UPLOADS_DONE", flush=True)
