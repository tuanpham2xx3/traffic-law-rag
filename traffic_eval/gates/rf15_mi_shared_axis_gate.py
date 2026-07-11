"""RF15-MI contract gate for shared-axis multi-issue planning."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan

FIXTURES = Path("data/laws/eval/rf15/fixtures/rf15_multi_issue_cases.jsonl")

def _cases(path: Path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        row=json.loads(line)
        if "query_template" in row:
            for value in row["values"]:
                yield {**row, "id": row["id_template"].format(n=value), "query": row["query_template"].format(n=value)}
        else: yield row

def build_report(path: Path = FIXTURES) -> dict:
    cases=list(_cases(path)); failures=[]
    for case in cases:
        plan=build_legal_answer_plan(case["query"])
        if plan.decision != case["decision"] or len(plan.issues) != case["issues"] or len(plan.cases) != case["cases"]:
            failures.append(case["id"])
    return {"campaign":"RF15-MI", "case_count":len(cases), "failure_count":len(failures), "failures":failures, "decision":"rf15_mi_contract_pass" if not failures and len(cases)>=30 else "rf15_mi_blocked_contract"}

def main(argv=None):
    parser=argparse.ArgumentParser(); parser.add_argument("--ci",action="store_true"); args=parser.parse_args(argv)
    report=build_report(); print(json.dumps(report)); return 0 if report["decision"]=="rf15_mi_contract_pass" else 1
if __name__ == "__main__": raise SystemExit(main())
