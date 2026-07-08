"""RF7 config drift gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime.framework_post_promotion_monitoring import config_fingerprint_payload, evaluate_config_drift, load_json, scan_artifacts, write_json, write_jsonl


DEFAULT_FINGERPRINT = Path("data/laws/eval/rf7/monitoring_config/config_fingerprint.json")
DEFAULT_RF6_POST_CONFIG = Path("data/laws/eval/rf6/promotion_config/post_promotion_config_snapshot.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf7/monitoring_config")
DECISION_PASS = "rf7_config_drift_pass"
DECISION_BLOCKED = "rf7_config_drift_blocked"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fingerprint", "--config", dest="fingerprint", type=Path, default=DEFAULT_FINGERPRINT)
    parser.add_argument("--rf6-post-config", type=Path, default=DEFAULT_RF6_POST_CONFIG)
    parser.add_argument("--rf6-snapshot", type=Path)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--write-default-fingerprint", action="store_true")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    rf6_post_config = load_json(args.rf6_post_config)
    if args.write_default_fingerprint or not args.fingerprint.exists():
        write_json(args.fingerprint, config_fingerprint_payload(rf6_post_config))
    report = evaluate_config_drift(load_json(args.fingerprint), rf6_post_config)
    report["decision"] = DECISION_PASS if report["config_drift_guard_pass"] else DECISION_BLOCKED
    report["metrics"] = {
        "forbidden_config_drift_count": report["forbidden_config_drift_count"],
        "rf6_post_promotion_fingerprint_match": report["checks"].get("rf6_post_promotion_fingerprint_match"),
    }
    report["failures"] = [{"check": key, "code": "rf7_config_drift_check_failed"} for key, value in report["checks"].items() if value is not True]
    input_scan = scan_artifacts([args.fingerprint, args.rf6_post_config])
    write_json(args.out_dir / "config_drift_report.json", report)
    write_jsonl(args.out_dir / "config_drift_failures.jsonl", report["failures"])
    output_scan = scan_artifacts([args.out_dir])
    report["redaction_scan"] = {"passed": input_scan.get("passed") is True and output_scan.get("passed") is True, "failures": list(input_scan.get("failures") or []) + list(output_scan.get("failures") or [])}
    if not report["redaction_scan"]["passed"]:
        report["decision"] = DECISION_BLOCKED
        report["config_drift_guard_pass"] = False
        report["failures"].append({"check": "redaction_scan_pass", "code": "rf7_config_drift_check_failed"})
    write_json(args.out_dir / "config_drift_report.json", report)
    write_jsonl(args.out_dir / "config_drift_failures.jsonl", report["failures"])
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
