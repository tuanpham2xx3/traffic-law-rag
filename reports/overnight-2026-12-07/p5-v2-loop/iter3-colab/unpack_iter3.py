"""Reassemble and unpack downloaded Iter 3 Colab results."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--downloads-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    rep_zip = args.downloads_dir / "iter3_reports.zip"
    if rep_zip.is_file():
        with zipfile.ZipFile(rep_zip, "r") as zf:
            zf.extractall(args.out_dir)
        print("Extracted iter3_reports.zip ->", args.out_dir)

    manifest_path = args.downloads_dir / "export_manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest:
            rid = entry["run_id"]
            ckpt_dir = args.out_dir / "checkpoints" / rid
            if (ckpt_dir / "model.safetensors").is_file():
                print("Checkpoint already extracted:", rid)
                continue
            if not all((args.downloads_dir / p).is_file() for p in entry["parts"]):
                print("Skipping incomplete checkpoint:", rid)
                continue
            zip_out = args.out_dir / "checkpoints" / f"{rid}.zip"
            zip_out.parent.mkdir(parents=True, exist_ok=True)
            with zip_out.open("wb") as out:
                for p in entry["parts"]:
                    out.write((args.downloads_dir / p).read_bytes())
            actual_sha = hashlib.sha256(zip_out.read_bytes()).hexdigest()
            assert actual_sha == entry["sha256"], f"sha mismatch for {rid}: {actual_sha} != {entry['sha256']}"
            ckpt_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zip_out, "r") as zf:
                zf.extractall(ckpt_dir)
            zip_out.unlink()
            print("Extracted checkpoint", rid, "->", ckpt_dir)


if __name__ == "__main__":
    main()
