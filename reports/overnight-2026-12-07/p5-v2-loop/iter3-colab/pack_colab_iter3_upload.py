"""Pack bundle-v5 + R1 warm-start + caches + 920-query Canon-scored replay into <=25MB chunks for wsl colab upload."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[4]
BUNDLE = REPO_ROOT / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"
R1_CKPT = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter2-replay" / "extracted" / "checkpoints" / "R1_teacher_replay-epoch2"
REPLAY_CANON = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter3-colab" / "runtime_replay_920_canon.jsonl"
S431_CACHE = REPO_ROOT / "reports" / "overnight-2026-12-07" / "colab-p5" / "train431_teacher_cache.jsonl"
S431_SUM = REPO_ROOT / "reports" / "overnight-2026-12-07" / "colab-p5" / "step0_summary.json"
OUT = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter3-colab" / "upload_parts"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    zip_path = OUT / "p5_iter3_payload.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(BUNDLE.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                zf.write(p, "bundle-v5/" + p.relative_to(BUNDLE).as_posix())
        for p in sorted(R1_CKPT.rglob("*")):
            if p.is_file():
                zf.write(p, "r1_warmstart/" + p.relative_to(R1_CKPT).as_posix())
        zf.write(REPLAY_CANON, "data/runtime_replay_920_canon.jsonl")
        zf.write(S431_CACHE, "data/train431_teacher_cache.jsonl")
        zf.write(S431_SUM, "data/step0_summary.json")

    data = zip_path.read_bytes()
    chunk_size = 25 * 1024 * 1024
    parts = []
    for idx in range(0, len(data), chunk_size):
        pname = f"p5_iter3_payload.part{len(parts):03d}"
        (OUT / pname).write_bytes(data[idx : idx + chunk_size])
        parts.append(pname)
    meta = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "parts": parts}
    (OUT / "p5_iter3_payload.parts.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    zip_path.unlink()
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
