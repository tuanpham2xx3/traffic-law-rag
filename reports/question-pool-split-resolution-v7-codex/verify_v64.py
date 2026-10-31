from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    manifest = json.loads((HERE / "manifest-v64.json").read_text(encoding="utf-8"))
    for raw, expected in manifest["inputs"].items():
        path = Path(raw)
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"input_pin_mismatch:{path}")
    for name, expected in manifest["outputs"].items():
        path = HERE / name
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"output_pin_mismatch:{path}")
    for name in ("verify_v59.py", "verify_v61.py", "verify_v63.py"):
        result = subprocess.run([sys.executable, str(HERE / name)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        if result.returncode:
            raise ValueError(f"upstream_verifier_failed:{name}:{result.stderr}")
    rows = [json.loads(line) for line in (HERE / "candidate-admission-preflight-v64.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    summary = json.loads((HERE / "summary-v64.json").read_text(encoding="utf-8"))
    assert len(rows) == len({r["question_id"] for r in rows}) == 11
    assert len({r["source_group_id"] for r in rows}) == 3
    assert all(r["negative_count"] == 2 and r["negative_distinct_visible_passages"] == 2 for r in rows)
    assert all(r["source_admission_status"] == "preflight_pass_pending_controller_integration" for r in rows)
    assert all(r["controller_admission"] is False and r["train_admitted"] is False for r in rows)
    assert summary["retained_preflight_rows"] == 11 and summary["negative_pairs_verified"] == 22
    assert summary["independent_model_family_review"] is False
    assert summary["controller_admission"] is False and summary["train_admitted"] is False and summary["train_ready"] is False
    print("PASS V64: 11 nonduplicate rows have pinned source/split/positive/negative preflight; existing 138-row gate unchanged; no controller or TRAIN admission.")


if __name__ == "__main__":
    main()
