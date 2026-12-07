"""Resumable parallel uploader for 4MB exp2 payload parts via colab CLI inside WSL."""
from __future__ import annotations

import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path

CFG = "/root/.config/colab-cli/exp2-sessions.json"
SESS = "p5-exp2"
PARTS_DIR = Path("/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/colab-exp2/upload_parts_4m")


def run_colab(args: list[str], timeout: int = 90) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["colab", "--config", CFG, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def list_remote() -> set[str]:
    res = run_colab(["ls", "/content", "-s", SESS], timeout=60)
    if res.returncode != 0:
        raise RuntimeError(f"colab ls failed: {res.stdout}\n{res.stderr}")
    names: set[str] = set()
    for line in res.stdout.splitlines():
        s = line.strip().rstrip("/")
        if s and not s.startswith("["):
            names.add(s)
    return names


def upload_one(fname: str) -> str:
    src = str(PARTS_DIR / fname)
    dst = f"/content/{fname}"
    for attempt in range(1, 5):
        try:
            res = run_colab(["upload", "-s", SESS, src, dst], timeout=90)
            if res.returncode == 0:
                return fname
            err = (res.stderr or res.stdout).strip().splitlines()[-1:] or ["unknown"]
        except subprocess.TimeoutExpired:
            err = ["timeout"]
        time.sleep(2 * attempt)
    raise RuntimeError(f"Failed to upload {fname}: {err}")


def main() -> int:
    meta = json.loads((PARTS_DIR / "p5_exp2_payload.parts.json").read_text(encoding="utf-8"))
    # Always upload manifest first so /content has the 4MB parts list
    upload_one("p5_exp2_payload.parts.json")
    print("[upload] Uploaded p5_exp2_payload.parts.json", flush=True)

    existing = list_remote()
    todo = [p for p in meta["parts"] if p not in existing]
    print(f"[upload] Total={len(meta['parts'])}, already_on_vm={len(meta['parts']) - len(todo)}, todo={len(todo)}", flush=True)
    if not todo:
        return 0

    t0 = time.perf_counter()
    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(upload_one, p): p for p in todo}
        for fut in concurrent.futures.as_completed(futs):
            fut.result()
            done += 1
            if done % 20 == 0 or done == len(todo):
                dt = time.perf_counter() - t0
                print(f"[upload] {done}/{len(todo)} uploaded in {dt:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
