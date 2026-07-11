"""RF15 deterministic policy gate over versioned golden fixtures."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from traffic_rag.query_understanding.rf15_planner import plan_situation

DEFAULT_FIXTURES = Path("data/laws/eval/rf15/fixtures/rf15_vietnamese_golden_cases.jsonl")

def build_report(fixtures: Path = DEFAULT_FIXTURES) -> dict:
    cases = []
    for line in fixtures.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "query_template" in row:
            for value in row["values"]:
                cases.append({"id": row["id_template"].format(n=value), "query": row["query_template"].format(n=value), "action": row["action"], "branches": row["branches"]})
        else:
            cases.append(row)
    failures = []
    for case in cases:
        plan = plan_situation(case["query"])
        if plan.action != case["action"] or len(plan.scenarios) != case["branches"]:
            failures.append(case["id"])
    return {"campaign":"RF15", "case_count":len(cases), "failure_count":len(failures), "failures":failures, "decision":"rf15_2_missing_policy_pass" if not failures else "rf15_blocked_missing_policy"}

def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("--ci", action="store_true"); parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES); args=parser.parse_args(argv)
    report=build_report(args.fixtures); print(json.dumps(report, ensure_ascii=False)); return 0 if report["failure_count"] == 0 else 1
if __name__ == "__main__": raise SystemExit(main())
