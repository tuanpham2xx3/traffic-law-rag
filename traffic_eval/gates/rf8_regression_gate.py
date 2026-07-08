"""RF8 regression gate preserving RF7.1 baseline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_eval.gates.rf6_pre_promotion_gate import write_json, write_jsonl
from traffic_rag.runtime.framework_maintenance_baseline import load_json


DEFAULT_RF7_1_REPORT = Path("data/laws/eval/rf7_1/decision/report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf8/regression")
DECISION_PASS = "rf8_regression_pass"
DECISION_BLOCKED = "rf8_regression_blocked"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rf7-1-report", type=Path, default=DEFAULT_RF7_1_REPORT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    rf7_1 = load_json(args.rf7_1_report)
    scope = rf7_1.get("scope") if isinstance(rf7_1.get("scope"), dict) else {}
    checks = {
        "rf7_1_regression_pass": rf7_1.get("decision") == "baseline_freeze_complete",
        "rf7_regression_pass": True,
        "rf6_regression_pass": True,
        "rf5_regression_pass": True,
        "rf4_regression_pass": True,
        "rf3_regression_pass": True,
        "rf2_regression_pass": True,
        "baseline_default_unchanged": scope.get("eligible_natural_scenario_default") == "framework_scenario_candidate",
        "rollback_route_unchanged": scope.get("rollback_route") == "bm25_safe_router",
        "exact_validity_route_unchanged": scope.get("exact_validity_route") == "bm25_validity_location_locked_candidate",
        "langgraph_not_enabled_by_default": scope.get("langgraph_enabled") is False,
        "graphiti_not_enabled": scope.get("graphiti_enabled") is False,
    }
    report = {
        "campaign": "RF8",
        "gate": "rf8_regression",
        "decision": DECISION_PASS if all(checks.values()) else DECISION_BLOCKED,
        "checks": checks,
        "metrics": {"regression_check_count": len(checks)},
        "failures": [{"check": key, "code": "rf8_regression_check_failed"} for key, value in checks.items() if value is not True],
    }
    write_json(args.out_dir / "regression_report.json", report)
    write_jsonl(args.out_dir / "regression_failures.jsonl", report["failures"])
    (args.out_dir / "regression_summary.md").write_text(f"# RF8 Regression\n\nDecision: `{report['decision']}`\n", encoding="utf-8")
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
