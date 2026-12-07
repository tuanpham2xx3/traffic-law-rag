"""Resplit existing 25MB exp2 payload parts into 4MB parts for reliable Colab HTTP upload (stdlib only)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
SRC_DIR = BASE / "upload_parts"
DST_DIR = BASE / "upload_parts_4m"
CHUNK = 4 * 1024 * 1024


def main() -> None:
    src_meta = json.loads((SRC_DIR / "p5_exp2_payload.parts.json").read_text(encoding="utf-8"))
    DST_DIR.mkdir(parents=True, exist_ok=True)
    for old in list(DST_DIR.glob("p5_exp2_payload.part*")) + [DST_DIR / "p5_exp2_payload.parts.json"]:
        if old.exists():
            old.unlink()

    h_verify = hashlib.sha256()
    parts: list[str] = []
    buf = bytearray()
    total_bytes = 0

    def flush_chunk(chunk_bytes: bytes) -> None:
        pname = f"p5_exp2_payload.part{len(parts):03d}"
        (DST_DIR / pname).write_bytes(chunk_bytes)
        parts.append(pname)

    for src_name in src_meta["parts"]:
        data = (SRC_DIR / src_name).read_bytes()
        h_verify.update(data)
        total_bytes += len(data)
        buf.extend(data)
        while len(buf) >= CHUNK:
            flush_chunk(bytes(buf[:CHUNK]))
            del buf[:CHUNK]

    if buf:
        flush_chunk(bytes(buf))

    assert total_bytes == src_meta["zip_bytes"], f"size mismatch: {total_bytes} != {src_meta['zip_bytes']}"
    assert h_verify.hexdigest() == src_meta["sha256"], f"sha mismatch: {h_verify.hexdigest()} != {src_meta['sha256']}"

    dst_meta = dict(src_meta)
    dst_meta["parts"] = parts
    dst_meta["chunk_mb"] = 4
    (DST_DIR / "p5_exp2_payload.parts.json").write_text(json.dumps(dst_meta, indent=2) + "\n", encoding="utf-8")
    print(f"Resplit OK: {len(parts)} parts (4MB max), total={total_bytes} bytes, sha256={dst_meta['sha256']}")


if __name__ == "__main__":
    main()
