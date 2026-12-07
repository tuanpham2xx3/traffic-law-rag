import hashlib
import json
from pathlib import Path

src = Path("reports/overnight-2026-12-07/colab-p5/bundle-v5.zip")
parts_dir = Path("reports/overnight-2026-12-07/colab-p5/parts")
parts_dir.mkdir(parents=True, exist_ok=True)
data = src.read_bytes()
chunk_size = 25 * 1024 * 1024
parts = []
for idx in range(0, len(data), chunk_size):
    part_name = f"bundle-v5.part{len(parts):03d}"
    (parts_dir / part_name).write_bytes(data[idx : idx + chunk_size])
    parts.append(part_name)
meta = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "parts": parts}
(parts_dir / "bundle-v5.parts.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
print("Split into", len(parts), "parts; sha256=", meta["sha256"])
