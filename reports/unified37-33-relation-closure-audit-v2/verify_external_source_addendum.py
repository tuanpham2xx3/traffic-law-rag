from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    m = json.loads((HERE / "external-source-manifest.json").read_text(encoding="utf-8"))
    for rel, expected in m["inputs"].items():
        p = ROOT / rel
        if not p.is_file() or sha(p) != expected:
            raise SystemExit(f"INPUT_PIN_MISMATCH {rel}")
    for rel, expected in m["outputs"].items():
        p = HERE / rel
        if not p.is_file() or sha(p) != expected:
            raise SystemExit(f"OUTPUT_PIN_MISMATCH {rel}")
    builder = HERE / "build_external_source_addendum.py"
    if sha(builder) != m["builder"]["sha256"]:
        raise SystemExit("BUILDER_PIN_MISMATCH")
    d = json.loads((HERE / "external-source-evidence.json").read_text(encoding="utf-8"))
    if len(d["documents"]) != 7 or not d["summary"]["all_external_source_files_present"]:
        raise SystemExit("SOURCE_INVENTORY_GATE_FAILED")
    if not d["summary"]["all_document_symbols_found"]:
        raise SystemExit("DOCUMENT_IDENTITY_GATE_FAILED")
    if d["summary"]["relation_closure_complete"] or d["summary"]["new_split_issued"] or d["summary"]["train_admitted"] != 0:
        raise SystemExit("UNEXPECTED_CLOSURE_OR_ADMISSION")
    print("PASS: 7 external document identities and local snapshot hashes verified; relation closure remains open; no split or TRAIN admission.")


if __name__ == "__main__":
    main()
