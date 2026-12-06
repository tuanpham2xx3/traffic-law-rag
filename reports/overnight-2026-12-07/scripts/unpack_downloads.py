import hashlib
import json
import zipfile
from pathlib import Path

dl = Path("reports/overnight-2026-12-07/colab-p5/downloads")
runs_out = Path("reports/overnight-2026-12-07/colab-p5/runs_extracted")
runs_out.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(dl / "all_runs_reports.zip", "r") as zf:
    zf.extractall(runs_out)
print("Extracted all_runs_reports.zip to", runs_out)

for ep in ("A1_3_sharper_distill-epoch1", "A1_3_sharper_distill-epoch2"):
    meta = json.loads((dl / f"{ep}.parts.json").read_text(encoding="utf-8"))
    zpath = dl / f"{ep}.zip"
    with zpath.open("wb") as out:
        for pname in meta["parts"]:
            out.write((dl / pname).read_bytes())
    actual_sha = hashlib.sha256(zpath.read_bytes()).hexdigest()
    assert actual_sha == meta["sha256"], f"SHA mismatch for {ep}: {actual_sha} != {meta['sha256']}"
    ckpt_out = Path("reports/overnight-2026-12-07/colab-p5/checkpoints") / ep
    ckpt_out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath, "r") as zf:
        zf.extractall(ckpt_out)
    zpath.unlink()
    print("Verified & extracted", ep, "->", ckpt_out)
