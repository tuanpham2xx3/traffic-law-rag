from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.data.question_pool_train_v1_rebind import sha256_bytes
from tools.data.question_pool_train_v1_split import verify_split_audit


def verify_output(output: Path, root: Path) -> dict:
    output = output.resolve()
    root = root.resolve()
    names = ["split-decisions.json", "component-registry.json", "protected-scope-audit.json", "summary.json", "manifest.json"]
    missing = [name for name in names if not (output / name).is_file()]
    if missing:
        return {"gate": "FAIL_SPLIT_VERIFY", "errors": [f"required_output_missing:{name}" for name in missing]}
    rows = json.loads((output / "split-decisions.json").read_text(encoding="utf-8"))
    components = json.loads((output / "component-registry.json").read_text(encoding="utf-8"))
    protected = json.loads((output / "protected-scope-audit.json").read_text(encoding="utf-8"))
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    errors = verify_split_audit(rows, components, protected, summary)
    for name in names[:-1]:
        path = output / name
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
    if manifest.get("gate") != summary.get("gate"):
        errors.append("manifest_summary_gate_mismatch")
    if manifest.get("train_admitted") != summary.get("train_admitted"):
        errors.append("manifest_summary_admission_mismatch")
    if manifest.get("provider_calls") != 0:
        errors.append("provider_calls_must_be_zero")
    return {
        "gate": "PASS_SPLIT_VERIFY" if not errors else "FAIL_SPLIT_VERIFY",
        "errors": errors,
        "decision_rows": len(rows),
        "component_count": len(components),
        "source_split_gate": summary.get("gate"),
        "train_admitted": summary.get("train_admitted"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "reports/question-pool-train-v1-split-v3")
    args = parser.parse_args()
    result = verify_output(args.output, args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["gate"] == "PASS_SPLIT_VERIFY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
