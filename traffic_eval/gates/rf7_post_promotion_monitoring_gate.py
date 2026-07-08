"""RF7 live post-promotion monitoring gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime.framework_post_promotion_monitoring import evaluate_monitoring, load_json, load_jsonl, scan_artifacts, write_json, write_jsonl


DEFAULT_POLICY = Path("data/laws/eval/rf7/monitoring_config/monitoring_policy.json")
DEFAULT_FINGERPRINT = Path("data/laws/eval/rf7/monitoring_config/config_fingerprint.json")
DEFAULT_OBSERVATIONS = Path("data/laws/eval/rf7/live_monitoring/post_promotion_observation_log.jsonl")
DEFAULT_ROUTERS = Path("data/laws/eval/rf7/live_monitoring/post_promotion_router_access_log.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf7/live_monitoring")
DECISION_PASS = "rf7_post_promotion_monitoring_pass"
DECISION_KEEP_MONITORING = "rf7_post_promotion_keep_monitoring"
DECISION_KEEP = DECISION_KEEP_MONITORING
DECISION_BLOCKED = "rf7_post_promotion_monitoring_blocked"


def write_artifacts(out_dir: Path, report: dict) -> None:
    write_json(out_dir / "monitoring_report.json", report)
    write_json(out_dir / "monitoring_diagnostics.json", {"schema_failures": report.get("schema_failures", []), "join_failures": report.get("join_failures", []), "duplicate_request_ids": report.get("duplicate_request_ids", [])})
    write_jsonl(out_dir / "monitoring_failures.jsonl", report["failures"])
    lines = ["# RF7 Live Monitoring", "", f"Decision: `{report['decision']}`", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "monitoring_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--fingerprint", "--config", dest="fingerprint", type=Path, default=DEFAULT_FINGERPRINT)
    parser.add_argument("--observation-log", type=Path, default=DEFAULT_OBSERVATIONS)
    parser.add_argument("--router-access-log", type=Path, default=DEFAULT_ROUTERS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    fingerprint = load_json(args.fingerprint).get("current_config_fingerprint") or load_json(args.fingerprint).get("rf6_post_promotion_fingerprint")
    report = evaluate_monitoring(
        observation_rows=load_jsonl(args.observation_log),
        router_rows=load_jsonl(args.router_access_log),
        policy=load_json(args.policy),
        config_fingerprint=str(fingerprint or ""),
        redaction_scan=scan_artifacts([path for path in (args.observation_log, args.router_access_log) if path.exists()]),
    )
    evidence_incomplete = report["checks"].get("query_type_diversity_pass") is not True or report["checks"].get("min_total_observations_met") is not True
    report["decision"] = DECISION_PASS if report["live_monitoring_pass"] else (DECISION_KEEP_MONITORING if report["metrics"]["schema_violation_count"] == 0 and report["metrics"]["route_mismatch_count"] == 0 and evidence_incomplete else DECISION_BLOCKED)
    report["failures"] = [{"check": key, "metric_value": report["metrics"].get(key), "code": "rf7_monitoring_check_failed"} for key, value in report["checks"].items() if value is not True]
    write_artifacts(args.out_dir, report)
    output_scan = scan_artifacts([args.out_dir])
    report["redaction_scan"] = {**report["redaction_scan"], "output_scan": output_scan, "passed": bool(report["redaction_scan"].get("passed")) and bool(output_scan.get("passed")), "failures": list(report["redaction_scan"].get("failures") or []) + list(output_scan.get("failures") or [])}
    report["checks"]["redaction_scan_pass"] = report["redaction_scan"]["passed"]
    if not report["redaction_scan"]["passed"]:
        report["decision"] = DECISION_BLOCKED
        report["live_monitoring_pass"] = False
    report["metrics"]["redaction_scan_violation_count"] = len(report["redaction_scan"].get("failures") or [])
    report["failures"] = [{"check": key, "metric_value": report["metrics"].get(key), "code": "rf7_monitoring_check_failed"} for key, value in report["checks"].items() if value is not True]
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
