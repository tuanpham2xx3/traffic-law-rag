"""Apply a correction map across one or more Gold v2 split datasets."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from traffic_eval.gold_v2.core import load_yaml, stable_checksum


def apply_batch_corrections(datasets: list[dict], corrections_doc: dict) -> list[dict]:
    index: dict[str, dict] = {}
    for dataset in datasets:
        for case in dataset.get("cases") or []:
            case_id = str(case["id"])
            if case_id in index:
                raise ValueError(f"duplicate case id across datasets: {case_id}")
            index[case_id] = case
    for case_id, updates in (corrections_doc.get("corrections") or {}).items():
        if str(case_id) not in index:
            raise KeyError(f"missing correction target: {case_id}")
        case = index[str(case_id)]
        case.update(dict(updates))
        case["case_version"] = int(case.get("case_version") or 1) + 1
        case["status"] = "drafted"
        case["review"] = {
            "devil_advocate_status": "pending",
            "source_check_status": "pending",
            "human_approval": "pending",
            "reviewer": None,
        }
        case.setdefault("source_provenance", {})["last_correction"] = str(corrections_doc.get("corrected_at") or "batch-correction")
        case["draft_checksum"] = stable_checksum({key: value for key, value in case.items() if key != "draft_checksum"})
    return datasets


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--datasets", type=Path, nargs="+", required=True)
    parser.add_argument("--corrections", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=Path("evals/gold/manifest.json"))
    args = parser.parse_args()
    datasets = [load_yaml(path) for path in args.datasets]
    apply_batch_corrections(datasets, load_yaml(args.corrections))
    for path, dataset in zip(args.datasets, datasets):
        path.write_text(yaml.safe_dump(dataset, allow_unicode=True, sort_keys=False), encoding="utf-8")
    if args.manifest.exists():
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        for path, dataset in zip(args.datasets, datasets):
            splits = {str(case.get("split")) for case in dataset.get("cases") or []}
            if len(splits) == 1:
                split = next(iter(splits))
                manifest["splits"][split]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

