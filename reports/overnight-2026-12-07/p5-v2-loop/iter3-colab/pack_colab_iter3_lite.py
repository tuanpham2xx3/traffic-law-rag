"""Pack lightweight (<10 MB) Iter 3 payload without 470MB base-model/warmstart weights (fetched/built on Colab)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[4]
BUNDLE = REPO_ROOT / "reports" / "train431-learning-curve-v1" / "01-harness-preflight" / "bundle-v5"
REPLAY_CANON = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter3-colab" / "runtime_replay_920_canon.jsonl"
S431_CACHE = REPO_ROOT / "reports" / "overnight-2026-12-07" / "colab-p5" / "train431_teacher_cache.jsonl"
S431_SUM = REPO_ROOT / "reports" / "overnight-2026-12-07" / "colab-p5" / "step0_summary.json"
ITER2_REPLAY = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter2-replay" / "extracted" / "step0_replay" / "runtime_replay_scored.jsonl"
ITER2_SUM = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter2-replay" / "extracted" / "step0_replay" / "replay_step0_summary.json"
ITER2_TRAIN = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts" / "colab_iter2_train.py"
OUT = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter3-colab" / "upload_lite"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    zip_path = OUT / "p5_iter3_lite.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(BUNDLE.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(BUNDLE).as_posix()
            if rel == "base-model/model.safetensors":
                continue
            zf.write(p, "bundle-v5/" + rel)
        zf.write(REPLAY_CANON, "data/runtime_replay_920_canon.jsonl")
        zf.write(S431_CACHE, "data/train431_teacher_cache.jsonl")
        zf.write(S431_SUM, "data/step0_summary.json")
        zf.write(ITER2_REPLAY, "data/iter2_runtime_replay_scored.jsonl")
        zf.write(ITER2_SUM, "data/iter2_replay_step0_summary.json")
        zf.write(ITER2_TRAIN, "scripts/colab_iter2_train.py")

    data = zip_path.read_bytes()
    chunk_size = 2 * 1024 * 1024
    parts = []
    for idx in range(0, len(data), chunk_size):
        pname = f"p5_iter3_lite.part{len(parts):03d}"
        (OUT / pname).write_bytes(data[idx : idx + chunk_size])
        parts.append(pname)
    meta = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "parts": parts}
    (OUT / "p5_iter3_lite.parts.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    zip_path.unlink()
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
