"""Separate approved pilot Gold from cases needing revision, without changing source."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


def apply_decisions(gold: dict, review: dict) -> tuple[dict, dict]:
    if review.get("schema_version") != "gold-pdf-review-v1":
        raise ValueError("Unsupported review schema")
    cases = gold.get("cases") or []
    by_id = {case["id"]: case for case in cases}
    if len(by_id) != len(cases):
        raise ValueError("Duplicate Gold case ID")
    decisions = review.get("decisions") or []
    ids = [item.get("id") for item in decisions]
    if len(set(ids)) != len(ids) or set(ids) != set(by_id):
        raise ValueError("Review IDs must match Gold case IDs exactly")
    approved, pending = [], []
    for item in decisions:
        verdict = item.get("verdict")
        if verdict not in {"approve", "risk", "reject", ""}:
            raise ValueError(f"Unsupported verdict: {verdict}")
        case = dict(by_id[item["id"]])
        if verdict == "approve":
            case["status"] = "human_reviewed_pilot"
            case["review"] = {"verdict": verdict, "note": item.get("note") or ""}
            approved.append(case)
        else:
            pending.append({
                "id": item["id"], "verdict": verdict or "pending",
                "question": case.get("question"), "note": item.get("note") or "",
            })
    return {"schema_version": gold.get("schema_version"), "cases": approved}, {
        "schema_version": "gold-pdf-review-backlog-v1", "cases": pending,
    }


def merge_review_rounds(base: dict, followup: dict) -> dict:
    """Apply a focused follow-up only to IDs previously marked risk/reject/pending."""
    if base.get("schema_version") != "gold-pdf-review-v1" or followup.get("schema_version") != "gold-pdf-review-v1":
        raise ValueError("Unsupported review schema")
    base_rows = base.get("decisions") or []
    followup_rows = followup.get("decisions") or []
    base_by_id = {row.get("id"): row for row in base_rows}
    followup_by_id = {row.get("id"): row for row in followup_rows}
    if len(base_by_id) != len(base_rows) or len(followup_by_id) != len(followup_rows):
        raise ValueError("Duplicate review ID")
    pending_ids = {row["id"] for row in base_rows if row.get("verdict") != "approve"}
    if set(followup_by_id) != pending_ids:
        raise ValueError("Follow-up IDs must match the prior pending cases exactly")
    return {"schema_version": "gold-pdf-review-v1",
            "decisions": [followup_by_id.get(row["id"], row) for row in base_rows]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--base-decisions", type=Path,
                        help="Prior full review; --decisions then contains exactly its pending IDs.")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    gold = yaml.safe_load(args.gold.read_text(encoding="utf-8"))
    review = json.loads(args.decisions.read_text(encoding="utf-8"))
    if args.base_decisions:
        base = json.loads(args.base_decisions.read_text(encoding="utf-8"))
        review = merge_review_rounds(base, review)
    approved, backlog = apply_decisions(gold, review)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "human_reviewed_pilot.yaml").write_text(
        yaml.safe_dump(approved, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    (args.output_dir / "review_backlog.json").write_text(
        json.dumps(backlog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Approved: {len(approved['cases'])}; backlog: {len(backlog['cases'])}")


if __name__ == "__main__":
    main()
