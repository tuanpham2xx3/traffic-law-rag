"""Split existing exp2 payload parts into 1MB parts for rock-solid Colab upload (stdlib only)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
SRC_DIR = BASE / "upload_parts"
DST_DIR = BASE / "upload_parts_1m"
CHUNK = 1024 * 1024


def main() -> None:
    meta = json.loads((SRC_DIR / "p5_exp2_payload.parts.json").read_text(encoding="utf-8"))
    DST_DIR.mkdir(parents=True, exist_ok=True)
    for old in DST_DIR.glob("p5_exp2_payload.*"):
        old.unlink()

    parts_1m: list[str] = []
    h = hashlib.sha256()
    buf = bytearray()
    total_bytes = 0

    def flush_chunk(data: bytes) -> None:
        pname = f"p5_exp2_payload.part{len(parts_1m):03d}"
        (DST_DIR / pname).write_bytes(data)
        parts_1m.append(pname)

    for src_part in meta["parts"]:
        raw = (SRC_DIR / src_part).read_bytes()
        h.update(raw)
        total_bytes += len(raw)
        buf.extend(raw)
        while len(buf) >= CHUNK:
            flush_chunk(bytes(buf[:CHUNK]))
            del buf[:CHUNK]

    if buf:
        flush_chunk(bytes(buf))

    actual_sha = h.hexdigest()
    assert actual_sha == meta["sha256"], f"SHA mismatch: {actual_sha} != {meta['sha256']}"
    assert total_bytes == meta["zip_bytes"], f"Size mismatch: {total_bytes} != {meta['zip_bytes']}"

    new_meta = dict(meta)
    new_meta["parts"] = parts_1m
    new_meta["chunk_mb"] = 1
    (DST_DIR / "p5_exp2_payload.parts.json").write_text(json.dumps(new_meta, indent=2) + "\n", encoding="utf-8")
    print(f"Split into {len(parts_1m)} x 1MB parts, sha256={actual_sha}, bytes={total_bytes}")


if __name__ == "__main__":
    main()
