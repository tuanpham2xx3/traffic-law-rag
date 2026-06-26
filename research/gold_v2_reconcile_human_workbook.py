"""Reconcile Gold v2 YAML review fields with the human approval workbook."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
GOLD_FILES = [
    ROOT / "evals" / "gold" / "dev.yaml",
    ROOT / "evals" / "gold" / "validation.yaml",
    ROOT / "evals" / "gold" / "test.yaml",
]
WORKBOOK = ROOT / "evals" / "gold" / "human-approval-workbook.dedup-polished.csv"
REVIEW_LOG = ROOT / "evals" / "gold" / "review-log.yaml"
MANIFEST = ROOT / "evals" / "gold" / "manifest.json"


def main() -> int:
    with WORKBOOK.open(encoding="utf-8-sig", newline="") as handle:
        decisions = {str(row["id"]).strip(): row for row in csv.DictReader(handle)}

    review_log = yaml.safe_load(REVIEW_LOG.read_text(encoding="utf-8")) or {}
    existing = {
        (str(row.get("case_id")), str(row.get("role")), str(row.get("reviewer")), str(row.get("verdict")))
        for row in review_log.get("reviews") or []
    }

    approved = 0
    pending = 0
    datasets = []
    for path in GOLD_FILES:
        dataset = yaml.safe_load(path.read_text(encoding="utf-8"))
        for case in dataset.get("cases") or []:
            row = decisions.get(str(case["id"]).strip())
            if not row:
                decision = ""
                reviewer = ""
            else:
                decision = str(row.get("decision") or "").strip().casefold()
                reviewer = str(row.get("reviewer") or "").strip()
            review = dict(case.get("review") or {})
            if decision == "approved" and reviewer:
                review["human_approval"] = "approved"
                review["reviewer"] = reviewer
                case["review"] = review
                case["status"] = "human_approved"
                key = (str(case["id"]), "human_approver", reviewer, "passed")
                if key not in existing:
                    review_log.setdefault("reviews", []).append(
                        {
                            "case_id": case["id"],
                            "role": "human_approver",
                            "reviewer": reviewer,
                            "verdict": "passed",
                            "timestamp": "2026-06-26",
                            "issues": [],
                            "notes": str(row.get("notes") or ""),
                        }
                    )
                    existing.add(key)
                approved += 1
            else:
                review["human_approval"] = "pending"
                review["reviewer"] = None
                case["review"] = review
                if case.get("status") == "human_approved":
                    case["status"] = "source_verified"
                pending += 1
        path.write_text(yaml.safe_dump(dataset, allow_unicode=True, sort_keys=False), encoding="utf-8")
        datasets.append((path, dataset))

    REVIEW_LOG.write_text(yaml.safe_dump(review_log, allow_unicode=True, sort_keys=False), encoding="utf-8")

    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for path, dataset in datasets:
            split = next(iter({case["split"] for case in dataset.get("cases") or []}))
            manifest["splits"][split]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest["review_log_sha256"] = hashlib.sha256(REVIEW_LOG.read_bytes()).hexdigest()
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    print(f"approved={approved} pending={pending}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
