"""RF7 issue-level safety gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact, write_json, write_jsonl
from traffic_rag.runtime.framework_post_promotion_monitoring import CAMPAIGN, issue_safety_report, load_jsonl


DEFAULT_OBSERVATION_LOG = Path("data/laws/eval/rf7/live_monitoring/post_promotion_observation_log.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf7/live_monitoring")

DECISION_PASS = "rf7_issue_safety_pass"
DECISION_BLOCKED = "rf7_issue_safety_blocked"


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [{"check": key, "metric_value": metrics.get(key), "code": "rf7_issue_safety_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_issue_safety(observation_rows: list[dict[str, Any]]) -> dict[str, Any]:
    report = issue_safety_report(observation_rows)
    checks = {"issue_safety_pass": report["valid"], **dict(report["checks"])}
    metrics = dict(report["metrics"])
    decision = DECISION_PASS if all(checks.values()) else DECISION_BLOCKED
    return {"campaign": CAMPAIGN, "gate": "rf7_issue_safety", "decision": decision, "checks": checks, "metrics": metrics, "failures": failure_rows(checks, metrics)}


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    write_json(out_dir / "issue_safety_report.json", report)
    write_jsonl(out_dir / "issue_safety_failures.jsonl", report["failures"])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observation-log", type=Path, default=DEFAULT_OBSERVATION_LOG)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_issue_safety(load_jsonl(args.observation_log))
    report["inputs"] = {"observation_log": input_artifact(args.observation_log)}
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
