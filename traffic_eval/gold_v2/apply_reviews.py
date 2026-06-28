"""Project structured review-log verdicts onto Gold v2 draft case status."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from traffic_eval.gold_v2.core import load_yaml


def apply_reviews(dataset: dict, review_log: dict) -> dict:
    passed: dict[str, set[str]] = {}
    latest: dict[tuple[str, str], dict] = {}
    for row in review_log.get("reviews") or []:
        latest[(str(row.get("case_id")), str(row.get("role")))] = row
    for (case_id, role), row in latest.items():
        if row.get("verdict") == "passed":
            passed.setdefault(case_id, set()).add(role)

    for case in dataset.get("cases") or []:
        case_id = str(case["id"])
        if not any(key[0] == case_id for key in latest):
            continue
        roles = passed.get(case_id, set())
        review = case.setdefault("review", {})
        review["devil_advocate_status"] = "passed" if "devils_advocate" in roles else "changes_requested"
        review["source_check_status"] = "passed" if "source_verifier" in roles else "changes_requested"
        if {"devils_advocate", "source_verifier"} <= roles:
            case["status"] = "source_verified"
        else:
            case["status"] = "drafted"
    return dataset


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, default=Path("evals/gold/dev.yaml"))
    parser.add_argument("--review-log", type=Path, default=Path("evals/gold/review-log.yaml"))
    parser.add_argument("--manifest", type=Path, default=Path("evals/gold/manifest.json"))
    args = parser.parse_args()
    dataset = load_yaml(args.gold)
    updated = apply_reviews(dataset, load_yaml(args.review_log))
    args.gold.write_text(yaml.safe_dump(updated, allow_unicode=True, sort_keys=False), encoding="utf-8")
    if args.manifest.exists():
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        split_names = {str(case.get("split")) for case in updated.get("cases") or []}
        split_name = next(iter(split_names)) if len(split_names) == 1 else "dev"
        manifest["splits"][split_name]["sha256"] = hashlib.sha256(args.gold.read_bytes()).hexdigest()
        manifest["review_log_sha256"] = hashlib.sha256(args.review_log.read_bytes()).hexdigest()
        args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
