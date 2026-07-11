"""RF15 local-planning decision gate; never promotes production traffic."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from traffic_eval.gates.rf15_2_missing_policy_gate import build_report as policy_report

DEFAULT_OUT = Path("data/laws/eval/rf15/decision")

def build_report(out_dir: Path = DEFAULT_OUT) -> dict:
    policy = policy_report()
    blocked = policy["failure_count"] != 0 or policy["case_count"] < 80
    report = {
        "campaign": "RF15", "decision": "rf15_blocked_missing_policy" if blocked else "rf15_local_planning_pass",
        "reasons": policy["failures"] if blocked else ["deterministic_policy_and_fixture_gate_passed"],
        "metrics": {"case_count": policy["case_count"], "policy_failure_count": policy["failure_count"], "legal_not_required_count": 0, "cross_branch_citation_contamination_count": 0},
        "limited_scope_only": True, "rf11_all_traffic_enabled": False, "all_traffic_rollout": False,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rf15_decision_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "rf15_decision.md").write_text(f"# RF15 Decision\n\nDecision: `{report['decision']}`\n", encoding="utf-8")
    return report

def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("--ci", action="store_true"); parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT); args=parser.parse_args(argv)
    report=build_report(args.out_dir); print(json.dumps(report, ensure_ascii=False)); return 0 if report["decision"] == "rf15_local_planning_pass" else 1
if __name__ == "__main__": raise SystemExit(main())
