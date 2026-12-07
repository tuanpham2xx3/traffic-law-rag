from __future__ import annotations
import json
import shutil
from pathlib import Path

base = Path("reports/overnight-2026-12-07/p5-v2-loop/iter3-colab")
parts_dir = base / "upload_parts"
old_8m = base / "upload_parts_8m"
if old_8m.exists():
    shutil.rmtree(old_8m)

out_3m = base / "upload_parts_3m"
out_3m.mkdir(parents=True, exist_ok=True)

meta = json.loads((parts_dir / "p5_iter3_payload.parts.json").read_text(encoding="utf-8"))
subparts: list[str] = []
chunk = 3 * 1024 * 1024
for p in meta["parts"][7:]:
    data = (parts_dir / p).read_bytes()
    for si, off in enumerate(range(0, len(data), chunk)):
        sp_name = f"{p}.s{si:02d}"
        (out_3m / sp_name).write_bytes(data[off : off + chunk])
        subparts.append(sp_name)
print("CREATED_3M_SUBPARTS:", len(subparts))
