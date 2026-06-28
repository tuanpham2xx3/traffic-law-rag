"""Export a human-review workbook and import explicit approval decisions."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import yaml

from traffic_eval.gold_v2.core import load_cases, load_yaml


FIELDS = [
    "id",
    "split",
    "domain",
    "reasoning_type",
    "difficulty",
    "question",
    "expected_answer",
    "expected_doc_ids",
    "relevant_chunk_ids",
    "a3_status",
    "a4_status",
    "decision",
    "reviewer",
    "notes",
]


def export_workbook(cases: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for case in cases:
            review = case.get("review") or {}
            writer.writerow(
                {
                    "id": case["id"],
                    "split": case["split"],
                    "domain": case["domain"],
                    "reasoning_type": case["reasoning_type"],
                    "difficulty": case["difficulty"],
                    "question": case["question"],
                    "expected_answer": case["expected_answer"],
                    "expected_doc_ids": " | ".join(map(str, case.get("expected_doc_ids") or [])),
                    "relevant_chunk_ids": " | ".join(map(str, case.get("relevant_chunk_ids") or [])),
                    "a3_status": review.get("devil_advocate_status"),
                    "a4_status": review.get("source_check_status"),
                    "decision": "",
                    "reviewer": "",
                    "notes": "",
                }
            )


def import_decisions(datasets: list[dict], workbook: Path, review_log: dict) -> tuple[list[dict], dict]:
    cases = {str(case["id"]): case for dataset in datasets for case in dataset.get("cases") or []}
    with workbook.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        decision = str(row.get("decision") or "").strip().casefold()
        if not decision:
            continue
        if decision not in {"approved", "rejected"}:
            raise ValueError(f"invalid decision for {row.get('id')}: {decision}")
        reviewer = str(row.get("reviewer") or "").strip()
        if not reviewer:
            raise ValueError(f"reviewer required for {row.get('id')}")
        case = cases[str(row["id"])]
        review = case.get("review") or {}
        if review.get("devil_advocate_status") != "passed" or review.get("source_check_status") != "passed":
            raise ValueError(f"case is not source_verified: {case['id']}")
        review["human_approval"] = decision
        review["reviewer"] = reviewer
        case["review"] = review
        case["status"] = "human_approved" if decision == "approved" else "drafted"
        review_log.setdefault("reviews", []).append(
            {
                "case_id": case["id"],
                "role": "human_approver",
                "reviewer": reviewer,
                "verdict": "passed" if decision == "approved" else "rejected",
                "timestamp": "2026-06-24",
                "issues": [],
                "notes": str(row.get("notes") or ""),
            }
        )
    return datasets, review_log


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gold", type=Path, nargs="+", default=[Path("evals/gold/dev.yaml"), Path("evals/gold/validation.yaml"), Path("evals/gold/test.yaml")])
    parser.add_argument("--workbook", type=Path, default=Path("evals/gold/human-approval-workbook.csv"))
    parser.add_argument("--review-log", type=Path, default=Path("evals/gold/review-log.yaml"))
    parser.add_argument("--manifest", type=Path, default=Path("evals/gold/manifest.json"))
    parser.add_argument("--import-decisions", action="store_true")
    args = parser.parse_args()
    if not args.import_decisions:
        export_workbook(load_cases(args.gold), args.workbook)
        return 0
    datasets = [load_yaml(path) for path in args.gold]
    datasets, review_log = import_decisions(datasets, args.workbook, load_yaml(args.review_log))
    for path, dataset in zip(args.gold, datasets):
        path.write_text(yaml.safe_dump(dataset, allow_unicode=True, sort_keys=False), encoding="utf-8")
    args.review_log.write_text(yaml.safe_dump(review_log, allow_unicode=True, sort_keys=False), encoding="utf-8")
    if args.manifest.exists():
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        for path, dataset in zip(args.gold, datasets):
            split = next(iter({case["split"] for case in dataset.get("cases") or []}))
            manifest["splits"][split]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest["review_log_sha256"] = hashlib.sha256(args.review_log.read_bytes()).hexdigest()
        args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

