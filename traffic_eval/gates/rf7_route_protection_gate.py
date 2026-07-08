"""RF7 route-protection gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact, write_json, write_jsonl
from traffic_rag.runtime.framework_post_promotion_monitoring import CAMPAIGN, load_jsonl, route_protection_report


DEFAULT_OBSERVATION_LOG = Path("data/laws/eval/rf7/live_monitoring/post_promotion_observation_log.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf7/route_protection")

DECISION_PASS = "rf7_route_protection_pass"
DECISION_BLOCKED = "rf7_route_protection_blocked"


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [{"check": key, "metric_value": metrics.get(key), "code": "rf7_route_protection_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_route_protection(observation_rows: list[dict[str, Any]]) -> dict[str, Any]:
    report = route_protection_report(observation_rows)
    checks = dict(report["checks"])
    metrics = dict(report["metrics"])
    decision = DECISION_PASS if all(checks.values()) else DECISION_BLOCKED
    return {"campaign": CAMPAIGN, "gate": "rf7_route_protection", "decision": decision, "checks": checks, "metrics": metrics, "route_failures": report["failures"], "failures": failure_rows(checks, metrics)}


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    write_json(out_dir / "route_protection_report.json", {key: value for key, value in report.items() if key != "route_failures"})
    write_jsonl(out_dir / "route_protection_failures.jsonl", report["failures"] + report["route_failures"])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observation-log", type=Path, default=DEFAULT_OBSERVATION_LOG)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_route_protection(load_jsonl(args.observation_log))
    report["inputs"] = {"observation_log": input_artifact(args.observation_log)}
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
