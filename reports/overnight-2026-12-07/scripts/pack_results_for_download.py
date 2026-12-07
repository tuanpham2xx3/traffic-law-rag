import hashlib
import json
import zipfile
from pathlib import Path

out_dir = Path("/content/export_parts")
out_dir.mkdir(parents=True, exist_ok=True)

# 1. Pack all JSON/JSONL run reports (no safetensors)
reports_zip = Path("/content/all_runs_reports.zip")
with zipfile.ZipFile(reports_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for p in sorted(Path("/content/runs").rglob("*")):
        if p.is_file() and p.suffix in {".json", ".jsonl"}:
            zf.write(p, p.relative_to("/content/runs").as_posix())
print("Wrote", reports_zip, "MB=", round(reports_zip.stat().st_size / (1024 * 1024), 2), flush=True)

# 2. Pack A1_3 epoch1 and epoch2 checkpoints into 25MB parts
for ep in ("A1_3_sharper_distill-epoch1", "A1_3_sharper_distill-epoch2"):
    ckpt_dir = Path(f"/content/runs/A1_3_sharper_distill/{ep}/checkpoint")
    zpath = out_dir / f"{ep}.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(ckpt_dir.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(ckpt_dir).as_posix())
    data = zpath.read_bytes()
    parts = []
    chunk = 25 * 1024 * 1024
    for i in range(0, len(data), chunk):
        pname = f"{ep}.part{len(parts):03d}"
        (out_dir / pname).write_bytes(data[i : i + chunk])
        parts.append(pname)
    meta = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "parts": parts}
    (out_dir / f"{ep}.parts.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    zpath.unlink()
    print(f"Packed {ep}: {len(parts)} parts, sha256={meta['sha256']}", flush=True)
