"""Checked-in RF15 disposition/profile coverage gate.

The manifest is deliberately reviewed and bounded. It is not a Cartesian
generator; new legal boundaries or reported defects are added as explicit rows.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from traffic_eval.rf15_coverage.manifest import DEFAULT_MANIFEST, load_cases
from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan


def _leaf_key(case_id: str, issue_id: str) -> str:
    return f"{case_id}:{issue_id}"


def build_report(path: Path = DEFAULT_MANIFEST) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    cases = load_cases(path)
    disposition_counts: dict[str, int] = {}
    for fixture in cases:
        plan = build_legal_answer_plan(str(fixture["query"]))
        expected_decision = fixture.get("decision", "branch_cases")
        if plan.decision != expected_decision:
            failures.append({"id": fixture["id"], "reason": f"decision:{plan.decision}"})
            continue
        actual = {
            _leaf_key(case.case_id, issue.issue_id): issue
            for case in plan.cases
            for issue in case.issues
        }
        expected = dict(fixture.get("leaves") or {})
        if set(actual) != set(expected):
            failures.append({"id": fixture["id"], "reason": "leaf_key_set"})
            continue
        for key, assertion in expected.items():
            issue = actual[key]
            expected_disposition = str(assertion.get("disposition"))
            disposition_counts[issue.disposition] = disposition_counts.get(issue.disposition, 0) + 1
            if issue.disposition != expected_disposition:
                failures.append({"id": fixture["id"], "reason": f"{key}:disposition:{issue.disposition}"})
                continue
            if assertion.get("profile") != issue.evidence_profile_id:
                failures.append({"id": fixture["id"], "reason": f"{key}:profile:{issue.evidence_profile_id}"})
            if issue.disposition != "answer" and issue.retrieval_query is not None:
                failures.append({"id": fixture["id"], "reason": f"{key}:non_answer_has_query"})
            forbidden = tuple(str(value) for value in assertion.get("forbidden_query_terms") or ())
            query = str(issue.retrieval_query or "").casefold()
            if any(term.casefold() in query for term in forbidden):
                failures.append({"id": fixture["id"], "reason": f"{key}:sibling_action_query_leak"})
    return {
        "campaign": "RF15-disposition-coverage",
        "case_count": len(cases),
        "failure_count": len(failures),
        "failures": failures,
        "disposition_counts": disposition_counts,
        "decision": "rf15_disposition_coverage_pass" if not failures else "rf15_disposition_coverage_blocked",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    report = build_report(args.manifest)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report["decision"] == "rf15_disposition_coverage_pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
