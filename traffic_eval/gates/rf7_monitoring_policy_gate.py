"""RF7 monitoring policy gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime.framework_post_promotion_monitoring import default_policy, load_json, monitoring_policy_valid, scan_artifacts, write_json, write_jsonl


DEFAULT_POLICY = Path("data/laws/eval/rf7/monitoring_config/monitoring_policy.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf7/monitoring_config")
DECISION_PASS = "rf7_monitoring_policy_pass"
DECISION_BLOCKED = "rf7_monitoring_policy_blocked"


def evaluate(policy: dict) -> dict:
    result = monitoring_policy_valid(policy)
    return {
        "campaign": "RF7",
        "gate": "rf7_monitoring_policy",
        "decision": DECISION_PASS if result["valid"] else DECISION_BLOCKED,
        "monitoring_policy_valid": result["valid"],
        "checks": result["checks"],
        "failures": [{"check": key, "code": "rf7_monitoring_policy_check_failed"} for key, value in result["checks"].items() if value is not True],
    }


def write_artifacts(out_dir: Path, report: dict) -> None:
    write_json(out_dir / "monitoring_policy_report.json", report)
    write_jsonl(out_dir / "monitoring_policy_failures.jsonl", report["failures"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--write-default-policy", action="store_true")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if args.write_default_policy or not args.policy.exists():
        write_json(args.policy, default_policy())
    report = evaluate(load_json(args.policy))
    input_scan = scan_artifacts([args.policy])
    write_artifacts(args.out_dir, report)
    output_scan = scan_artifacts([args.out_dir])
    report["redaction_scan"] = {"passed": input_scan.get("passed") is True and output_scan.get("passed") is True, "failures": list(input_scan.get("failures") or []) + list(output_scan.get("failures") or [])}
    if not report["redaction_scan"]["passed"]:
        report["decision"] = DECISION_BLOCKED
        report["monitoring_policy_valid"] = False
        report["failures"].append({"check": "redaction_scan_pass", "code": "rf7_monitoring_policy_check_failed"})
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
