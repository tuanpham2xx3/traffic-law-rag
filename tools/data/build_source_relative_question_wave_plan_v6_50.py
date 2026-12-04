"""Allocate the next balanced 50 source families after the wave-7 admission."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from tools.data.amendment_train_promotion import _verify_manifest
from tools.data import amendment_question_coverage_wave as allocator

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
CURRENT = H / "source-relative-question-wave7-train-admission-v2"
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run(output: Path) -> dict:
    if output.exists():
        raise FileExistsError(output)
    current_dir = ROOT / CURRENT
    errors = _verify_manifest(ROOT, current_dir)
    if errors:
        raise ValueError({"current_wave_manifest_errors": errors})
    current_rows = rows(current_dir / "new-train-rows.jsonl")
    excluded = {row["canonical_family"] for row in current_rows}
    if len(current_rows) != 50 or len(excluded) != 50:
        raise ValueError("current_wave_must_have_50_unique_admitted_families")

    prior_fn = allocator.previously_authored_families
    allocator.previously_authored_families = lambda h: prior_fn(h) | excluded
    summary = allocator.run(ROOT, output, TOKENIZER, size=50)

    exclusion_record = {
        "schema": "source-relative-question-wave-v6-exclusion-scope-v1",
        "excluded_wave7_admitted_families": sorted(excluded),
        "excluded_wave7_family_count": len(excluded),
        "source_package": str(CURRENT).replace("\\", "/"),
        "source_manifest_sha256": sha(current_dir / "manifest.json"),
        "source_rows_sha256": sha(current_dir / "new-train-rows.jsonl"),
        "train_admitted": False,
    }
    exclusion_path = output / "admitted-family-exclusions.json"
    exclusion_path.write_text(json.dumps(exclusion_record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["inputs"][str((current_dir / "manifest.json").resolve())] = sha(current_dir / "manifest.json")
    manifest["inputs"][str((current_dir / "new-train-rows.jsonl").resolve())] = sha(current_dir / "new-train-rows.jsonl")
    manifest["inputs"][str(Path(__file__).resolve())] = sha(Path(__file__).resolve())
    manifest["outputs"] = {path.name: sha(path) for path in output.iterdir() if path.is_file() and path.name != "manifest.json"}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    errors = _verify_manifest(ROOT, output)
    if errors:
        raise ValueError({"allocation_manifest_errors": errors})
    result = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    result["excluded_current_wave7_families"] = len(excluded)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve()), ensure_ascii=False, indent=2))
