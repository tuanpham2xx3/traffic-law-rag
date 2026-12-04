"""Adapt reviewed eval-rebind candidate pairs to the baseline package schema."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def adapt(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    output = {"validation": [], "test": []}
    for row in rows:
        split = row.get("split")
        if split not in output:
            raise ValueError(f"invalid_split:{row.get('case_id')}")
        mode = row.get("case_mode")
        candidates = row.get("candidates") or []
        positives = [candidate["chunk_id"] for candidate in candidates if candidate.get("label") == "positive"]
        if len(candidates) != 10 or len({candidate.get("chunk_id") for candidate in candidates}) != 10:
            raise ValueError(f"candidate_pool_contract:{row.get('case_id')}")
        if mode == "evidence_rerank" and not positives:
            raise ValueError(f"evidence_case_without_positive:{row.get('case_id')}")
        if mode == "no_evidence_control" and positives:
            raise ValueError(f"control_with_positive:{row.get('case_id')}")
        if mode not in {"evidence_rerank", "no_evidence_control"}:
            raise ValueError(f"invalid_case_mode:{row.get('case_id')}")
        output[split].append({
            "query_id": row["case_id"],
            "query": row["question"],
            "case_mode": mode,
            "relevant_chunk_ids": positives,
            "candidates": [
                {
                    "chunk_id": candidate["chunk_id"],
                    "passage": candidate["passage"],
                    "label": candidate.get("label"),
                    "verified": candidate.get("verified") is True,
                }
                for candidate in candidates
            ],
            "source_binding_revision": row.get("source_binding_revision"),
        })
    return output


def run(source: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(str(output))
    rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
    adapted = adapt(rows)
    output.mkdir(parents=True, exist_ok=False)
    for split, values in adapted.items():
        (output / f"{split}.jsonl").write_text(
            "".join(json.dumps(value, ensure_ascii=False) + "\n" for value in values), encoding="utf-8"
        )
    summary = {
        "gate": "PASS_BASELINE_PACKAGE_ADAPTER",
        "passed": True,
        "source_rows": len(rows),
        "validation_rows": len(adapted["validation"]),
        "test_rows": len(adapted["test"]),
        "evidence_rows": sum(row["case_mode"] == "evidence_rerank" for values in adapted.values() for row in values),
        "control_rows": sum(row["case_mode"] == "no_evidence_control" for values in adapted.values() for row in values),
        "control_policy": "No synthetic positive. Exclude controls from ranking metrics and retain score diagnostics only.",
        "train_admitted": False,
    }
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    files = [output / "validation.jsonl", output / "test.jsonl", output / "summary.json"]
    (output / "manifest.json").write_text(json.dumps({
        "inputs": {str(source): digest(source)},
        "outputs": {path.name: digest(path) for path in files},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.output), ensure_ascii=False))


if __name__ == "__main__":
    main()
