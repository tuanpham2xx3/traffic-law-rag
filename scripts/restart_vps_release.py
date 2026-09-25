"""Atomically switch a Daytona demo release while preserving process env."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: restart_vps_release.py PID RELEASE_DIR")
    pid = int(sys.argv[1])
    release = Path(sys.argv[2]).resolve(strict=True)
    root = Path("/home/daytona/traffic-rag/app")
    if root not in release.parents or release.parent.name != "releases":
        raise SystemExit("release must be an immutable app/releases child")
    raw = Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
    env = dict(os.environ)
    for entry in raw:
        if b"=" in entry:
            key, value = entry.split(b"=", 1)
            env[key.decode()] = value.decode()
    current = root / "current"
    previous = root / "previous"
    old = current.resolve(strict=True)
    temporary = root / ".current.next"
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(release)
    temporary.replace(current)
    previous.unlink(missing_ok=True)
    previous.symlink_to(old)
    os.kill(pid, signal.SIGTERM)
    for _ in range(50):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    log_path = Path("/home/daytona/traffic-rag/logs/backend.log")
    with log_path.open("ab", buffering=0) as log:
        process = subprocess.Popen(
            [
                "/home/daytona/traffic-rag/venv/bin/python", "-m", "uvicorn",
                "traffic_rag.api.local_main:app", "--host", "127.0.0.1",
                "--port", "8000", "--workers", "1",
            ],
            cwd=release,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
    print(f"release={release.name} pid={process.pid} previous={old.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
