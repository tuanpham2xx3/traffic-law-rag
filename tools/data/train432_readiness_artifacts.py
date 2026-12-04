"""Immutable snapshot I/O shared by the readiness producers and verifiers."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def jsonl(rows: list[dict]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode("utf-8")


def snapshot(output: Path, files: dict[str, bytes], inputs: list[Path]) -> None:
    if output.exists():
        raise FileExistsError(f"immutable_output_exists:{output}")
    input_hashes = {p.relative_to(ROOT).as_posix(): sha(p) for p in inputs}
    output.mkdir(parents=True)
    for name, content in files.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    manifest = {"schema": "train432-readiness-snapshot-v1", "input_hashes": input_hashes, "output_hashes": {name: sha(output / name) for name in files}}
    (output / "manifest.json").write_bytes(encode(manifest))


def verify_snapshot(output: Path, required_outputs: set[str] | None = None) -> list[str]:
    path = output / "manifest.json"
    if not path.is_file():
        return [f"snapshot_manifest_missing:{output.name}"]
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        errors = []
        if not isinstance(manifest, dict) or manifest.get("schema") != "train432-readiness-snapshot-v1":
            return [f"snapshot_schema_invalid:{output.name}"]
        if any(not isinstance(manifest.get(field), dict) for field in ("input_hashes", "output_hashes")):
            return [f"snapshot_hash_map_invalid:{output.name}"]
        if required_outputs is not None and set(manifest.get("output_hashes", {})) != required_outputs:
            errors.append(f"snapshot_output_set_mismatch:{output.name}")
        if not manifest.get("input_hashes") or not manifest.get("output_hashes"):
            errors.append(f"empty_snapshot_manifest:{output.name}")
        for field, base in (("input_hashes", ROOT), ("output_hashes", output)):
            for name, expected in manifest.get(field, {}).items():
                if not isinstance(name, str) or not isinstance(expected, str) or len(expected) != 64:
                    errors.append(f"snapshot_hash_entry_invalid:{output.name}")
                    continue
                target = (base / name).resolve()
                if not target.is_relative_to(ROOT.resolve()) or not target.is_file() or sha(target) != expected:
                    errors.append(f"snapshot_hash_mismatch:{output.name}:{name}")
        return errors
    except (OSError, ValueError, TypeError) as exc:
        return [f"snapshot_invalid:{output.name}:{type(exc).__name__}"]
