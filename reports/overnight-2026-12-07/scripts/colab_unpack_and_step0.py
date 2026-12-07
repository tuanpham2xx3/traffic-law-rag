import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["PYTHONUNBUFFERED"] = "1"
sys.dont_write_bytecode = True


def run_streamed(cmd: list[str]) -> None:
    print("RUN:", " ".join(cmd), flush=True)
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"Command exited {rc}: {' '.join(cmd)}")


bundle_dir = Path("/content/bundle-v5")
if not bundle_dir.exists():
    meta = json.loads(Path("/content/bundle-v5.parts.json").read_text(encoding="utf-8"))
    zip_path = Path("/content/bundle-v5.zip")
    with zip_path.open("wb") as out:
        for p in meta["parts"]:
            out.write(Path("/content", p).read_bytes())
    actual_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    assert actual_sha == meta["sha256"], f"zip sha mismatch: {actual_sha} != {meta['sha256']}"
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(bundle_dir)
    print("Reassembled and extracted /content/bundle-v5", flush=True)

preflight_out = Path("/content/gpu-preflight.json")
if not preflight_out.exists():
    run_streamed(
        [
            sys.executable,
            "-B",
            str(bundle_dir / "train431_learning_curve.py"),
            "--bundle",
            str(bundle_dir),
            "--output",
            str(preflight_out),
            "--action",
            "gpu-preflight",
        ]
    )

if not Path("/content/step0/step0_summary.json").exists():
    run_streamed(
        [
            sys.executable,
            "-B",
            "/content/colab_step0_teacher.py",
            "--bundle",
            str(bundle_dir),
            "--grouped-train",
            "/content/train431_grouped_15.jsonl",
            "--output",
            "/content/step0",
            "--teacher-model",
            "BAAI/bge-reranker-v2-m3",
        ]
    )
else:
    print("Step 0 already complete.", flush=True)
