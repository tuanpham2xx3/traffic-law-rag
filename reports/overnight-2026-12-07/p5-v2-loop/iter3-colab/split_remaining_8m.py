from __future__ import annotations
import hashlib, json
from pathlib import Path

base = Path("reports/overnight-2026-12-07/p5-v2-loop/iter3-colab")
parts_dir = base / "upload_parts"
out_8m = base / "upload_parts_8m"
out_8m.mkdir(parents=True, exist_ok=True)

for idx in range(7):
    p = parts_dir / f"p5_iter3_payload.part{idx:03d}"
    print("LOCAL", p.name, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()[:12])

meta = json.loads((parts_dir / "p5_iter3_payload.parts.json").read_text(encoding="utf-8"))
subparts: list[str] = []
chunk = 8 * 1024 * 1024
for p in meta["parts"][7:]:
    data = (parts_dir / p).read_bytes()
    for si, off in enumerate(range(0, len(data), chunk)):
        sp_name = f"{p}.s{si:02d}"
        (out_8m / sp_name).write_bytes(data[off : off + chunk])
        subparts.append(sp_name)
print("CREATED_8M_SUBPARTS:", len(subparts))
