from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.data.question_pool_train_v1_rebind import _read_jsonl, sha256_bytes, verify_rebind


def verify_output(output: Path, root: Path) -> dict:
    output = output.resolve()
    root = root.resolve()
    manifest_path = output / "manifest.json"
    summary_path = output / "rebind-summary.json"
    rows_path = output / "rebind-v1.jsonl"
    errors: list[str] = []
    for path in (manifest_path, summary_path, rows_path):
        if not path.is_file():
            errors.append(f"required_output_missing:{path.name}")
    if errors:
        return {"gate": "FAIL_REBIND_VERIFY", "errors": errors}

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    rows = _read_jsonl(rows_path)
    errors.extend(verify_rebind(rows, expected_body_count=summary.get("body_count")))
    for name, path in ((rows_path.name, rows_path), (summary_path.name, summary_path)):
        if manifest.get("outputs", {}).get(name) != sha256_bytes(path.read_bytes()):
            errors.append(f"output_hash_mismatch:{name}")
    for recorded_path, expected_hash in manifest.get("inputs", {}).items():
        path = Path(recorded_path)
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            errors.append(f"pinned_input_missing:{recorded_path}")
        elif sha256_bytes(path.read_bytes()) != expected_hash:
            errors.append(f"pinned_input_hash_mismatch:{recorded_path}")
    blocked_count = summary.get("blocked_reference_count")
    expected_gate = "PASS_SOURCE_REBIND" if blocked_count == 0 else "STOP_NOT_MET_SOURCE_REBIND"
    if summary.get("gate") != expected_gate or manifest.get("gate") != expected_gate:
        errors.append("gate_summary_manifest_mismatch")
    if manifest.get("train_admitted") != 0 or summary.get("train_admitted") != 0:
        errors.append("train_admission_must_remain_zero")
    return {
        "gate": "PASS_REBIND_VERIFY" if not errors else "FAIL_REBIND_VERIFY",
        "errors": errors,
        "body_count": summary.get("body_count"),
        "reference_count": len(rows),
        "source_rebind_gate": expected_gate,
        "train_admitted": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "reports/question-pool-train-v1-rebind-v1")
    args = parser.parse_args()
    result = verify_output(args.output, args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["gate"] == "PASS_REBIND_VERIFY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
