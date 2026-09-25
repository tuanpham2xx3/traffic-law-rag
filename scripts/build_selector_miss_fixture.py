"""Build a stable, reviewable fixture for selector failures and controls."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def _docs(ids: list[str]) -> list[str]:
    return sorted({value.split("::", 1)[0].removesuffix("-P1").removesuffix("-P2") for value in ids})


def classify(row: dict[str, Any], query: str) -> str:
    group = str(row.get("query_group") or "")
    folded = query.casefold()
    if group == "amendment_effective" or any(word in folded for word in ("sửa đổi", "bổ sung", "bãi bỏ")):
        return "amendment_relation"
    if group == "exhaustive_list":
        return "exhaustive_bundle"
    if group == "cross_reference" or "theo quy định tại" in folded:
        return "cross_reference"
    if group == "penalty_vehicle_specific" or "bị phạt" in folded or "mức phạt" in folded:
        return "penalty_claim_ranking"
    expected_docs = set(_docs(list(row.get("expected_locations") or [])))
    selected_docs = set(_docs(list(row.get("selected_ids") or [])))
    if expected_docs and selected_docs and expected_docs.isdisjoint(selected_docs):
        return "document_competition"
    if len(row.get("expected_locations") or []) > 1:
        return "multi_evidence_coverage"
    return "claim_ranking"


def build(report: dict[str, Any], cases: list[dict[str, Any]], baseline: dict[str, Any] | None) -> dict[str, Any]:
    query_by_id = {str(case["case_id"]): str(case["query"]) for case in cases}
    baseline_by_id = {
        str(row["case_id"]): row for row in (baseline or {}).get("rows", [])
    }
    misses = []
    controls = []
    candidate_misses = []
    counts: Counter[str] = Counter()
    for row in report.get("rows", []):
        case_id = str(row["case_id"])
        query = query_by_id.get(case_id, "")
        if row.get("failure_stage") == "selector_miss":
            category = classify(row, query)
            counts[category] += 1
            misses.append({
                "case_id": case_id,
                "query_group": row.get("query_group"),
                "category": category,
                "query": query,
                "expected_locations": row.get("expected_locations") or [],
                "ranked_ids": row.get("ranked_ids") or [],
                "selected_ids": row.get("selected_ids") or [],
                "selector_reason_code": row.get("selector_reason_code"),
            })
        elif row.get("failure_stage") == "candidate_50_miss":
            candidate_misses.append({
                "case_id": case_id,
                "query_group": row.get("query_group"),
                "query": query,
                "expected_locations": row.get("expected_locations") or [],
            })
        old = baseline_by_id.get(case_id)
        if old and not old.get("selector_hit") and row.get("selector_hit"):
            controls.append({
                "case_id": case_id,
                "query_group": row.get("query_group"),
                "query": query,
                "expected_locations": row.get("expected_locations") or [],
                "selected_ids": row.get("selected_ids") or [],
            })
    return {
        "schema_version": "selector-miss-fixture-v1",
        "source_report": report.get("schema_version"),
        "selector_miss_count": len(misses),
        "candidate_miss_count": len(candidate_misses),
        "recovered_control_count": len(controls),
        "category_counts": dict(sorted(counts.items())),
        "selector_misses": misses,
        "candidate_misses": candidate_misses,
        "recovered_controls": controls,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    baseline = json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline else None
    result = build(report, cases, baseline)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("selector_miss_count", "candidate_miss_count", "recovered_control_count", "category_counts")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
