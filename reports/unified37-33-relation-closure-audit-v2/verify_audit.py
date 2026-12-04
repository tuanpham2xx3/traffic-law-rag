from __future__ import annotations

import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    for rel, expected in manifest["inputs"].items():
        path = ROOT / rel
        if not path.is_file() or sha(path) != expected:
            raise SystemExit(f"INPUT_PIN_MISMATCH {rel}")
    for name, expected in manifest["outputs"].items():
        path = HERE / name
        if not path.is_file() or sha(path) != expected:
            raise SystemExit(f"OUTPUT_PIN_MISMATCH {name}")
    if sha(HERE / "build_audit.py") != manifest["builder"]["sha256"]:
        raise SystemExit("BUILDER_PIN_MISMATCH")
    summary = json.loads((HERE / "summary.json").read_text(encoding="utf-8"))
    instruments = [json.loads(line) for line in (HERE / "instrument-map.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    edges = [json.loads(line) for line in (HERE / "edge-map.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    obligations = [json.loads(line) for line in (HERE / "closure-obligations.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(instruments) != 33 or len(edges) != 533 or len(obligations) != 15:
        raise SystemExit("ROW_COUNT_MISMATCH")
    if summary["gate"] != "BLOCKED_RELATION_CLOSURE_AND_NEW_SPLIT_NOT_ISSUED":
        raise SystemExit("UNEXPECTED_GATE")
    if manifest["new_split_issued"] or manifest["train_admitted"] != 0:
        raise SystemExit("UNEXPECTED_ADMISSION")
    if not manifest["protected_text_exposure_uncertain"] or manifest["question_wording_used_for_decisions"]:
        raise SystemExit("PROVENANCE_STATUS_MISMATCH")
    print("PASS: input/output/builder hashes; 33 instruments, 533 edges, 15 obligations; blocked gate preserved; no split or TRAIN admission.")


if __name__ == "__main__":
    main()
