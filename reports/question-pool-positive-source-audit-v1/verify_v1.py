from __future__ import annotations

import hashlib
import json
from pathlib import Path

import build_v1

HERE = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    manifest = json.loads((HERE / "manifest-v1.json").read_text(encoding="utf-8"))
    for raw, expected in manifest["inputs"].items():
        path = Path(raw)
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"input_pin_mismatch:{path}")
    for name, expected in manifest["outputs"].items():
        path = HERE / name
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"output_pin_mismatch:{path}")
    rows, summary, inputs = build_v1.derive()
    stored_rows = build_v1.jl(build_v1.OUT)
    stored_summary = json.loads(build_v1.SUMMARY.read_text(encoding="utf-8"))
    assert stored_rows == rows
    assert stored_summary == summary
    assert manifest["inputs"] == inputs
    assert len(rows) == 138 and len({r["question_id"] for r in rows}) == 138
    assert summary["positive_quotes_visible_runtime384"] == 138
    assert summary["train_admitted"] is False and summary["controller_admission"] is False
    print("PASS positive-source audit V1: all 138 exact source/fact/token rows rederived; source admission remains pending and no controller/TRAIN change.")


if __name__ == "__main__":
    main()
