"""Export immutable source/coverage containment receipts; no provider or TRAIN admission."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from tools.data.question_pool_admission_guard import (
    COVERAGE_LEDGER, FOLDER, PINS, ROLES, load_coverage_gate, load_source_gate,
)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _jsonl(path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def export(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError("new_output_revision_required")
    source = load_source_gate(root)
    coverage = load_coverage_gate(root)
    source_receipts = [source.require(row, role="admission") for row in source.eligible.values()]
    blocked_rows = [json.loads(line) for line in (root / FOLDER / "source-block-ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    blocked_receipts = []
    for row in blocked_rows:
        for role in sorted(ROLES):
            try:
                source.require(row, role=role)
            except ValueError as exc:
                if str(exc) != "source_quarantined_id_or_family":
                    raise
                blocked_receipts.append({"id": row["id"], "canonical_family": row["canonical_family"],
                                         "role": role, "excluded": True, "reason": str(exc),
                                         "train_admitted": False})
            else:
                raise RuntimeError("source_quarantine_guard_failed")
    coverage_receipts = []
    for unit in coverage.units.values():
        receipt = coverage.inspect_unit(unit)
        try:
            coverage.require_unit(unit, role="admission")
        except ValueError as exc:
            if str(exc) not in {"coverage_semantic_unreviewed_or_blocked", "coverage_independent_dataset_admission_missing"}:
                raise
            coverage_receipts.append({**receipt, "excluded": True, "exclusion_reason": str(exc)})
        else:
            raise RuntimeError("coverage_containment_guard_failed")
    summary = {
        "revision": "source-risk-gates-v1", "source_only_eligible": len(source_receipts),
        "current_exact_witness_not_admitted": sum(r["current_exact_witness_train_admitted"] is False for r in source_receipts),
        "blocked_source_ids": len(blocked_rows), "blocked_source_families": len(source.blocked_families),
        "blocked_role_checks": len(blocked_receipts), "coverage_units": len(coverage_receipts),
        "coverage_semantic_supported": sum(r["semantic_supported"] is True for r in coverage_receipts),
        "coverage_unreviewed_blocked": sum(r["verdict_effective"] == "unreviewed_blocked" for r in coverage_receipts),
        "coverage_dataset_excluded": sum(r["excluded"] is True for r in coverage_receipts),
        "source_registry_inputs_rehashed": 208, "negative_label_snapshot_included": False,
        "provider_calls": 0, "train_admitted": False, "controller_pass": False,
        "scope": "source prerequisite and coverage containment only; labels still running independently",
    }
    input_paths = [root / FOLDER / name for name in PINS] + [root / FOLDER / COVERAGE_LEDGER]
    input_paths += [root / "tools/data" / name for name in (
        "__init__.py", "_question_pool_cli_guard.py", "question_pool_admission_guard.py",
        "question_pool_risk_gate_receipts.py",
    )]
    registry = json.loads((root / FOLDER / "source-input-verification.json").read_text(encoding="utf-8"))
    input_paths += [Path(entry["path"]) for entry in registry]
    input_paths += [Path(unit["raw"]) for unit in coverage.units.values() if unit.get("schema_valid") is True]
    inputs = {str(path): _sha(path) for path in dict.fromkeys(input_paths)}
    # All guards and input reads finish before creating a fresh output revision.
    output.mkdir(parents=True)
    _jsonl(output / "source-eligible-receipts.jsonl", source_receipts)
    _jsonl(output / "source-exclusion-receipts.jsonl", blocked_receipts)
    _jsonl(output / "coverage-containment-receipts.jsonl", coverage_receipts)
    _json(output / "summary.json", summary)
    outputs = {p.name: _sha(p) for p in sorted(output.iterdir()) if p.is_file()}
    manifest = {"revision": summary["revision"], "inputs": inputs, "outputs": outputs,
                "provider_calls": 0, "train_admitted": False, "controller_pass": False}
    _json(output / "manifest.json", manifest)
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.root, args.output)))


if __name__ == "__main__":
    main()
