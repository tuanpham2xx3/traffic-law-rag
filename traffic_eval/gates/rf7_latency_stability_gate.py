"""RF7 latency and runtime stability gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact, write_json, write_jsonl
from traffic_rag.runtime.framework_post_promotion_monitoring import CAMPAIGN, load_json, load_jsonl, stability_report


DEFAULT_POLICY = Path("data/laws/eval/rf7/monitoring_config/monitoring_policy.json")
DEFAULT_OBSERVATION_LOG = Path("data/laws/eval/rf7/live_monitoring/post_promotion_observation_log.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf7/live_monitoring")

DECISION_PASS = "rf7_latency_stability_pass"
DECISION_KEEP = "rf7_latency_keep_monitoring"
DECISION_BLOCKED = "rf7_latency_stability_blocked"


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [{"check": key, "metric_value": metrics.get(key), "code": "rf7_latency_stability_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_latency(*, observation_rows: list[dict[str, Any]], policy: Mapping[str, Any]) -> dict[str, Any]:
    report = stability_report(observation_rows, policy)
    checks = {"latency_stability_pass": report["valid"], **dict(report["checks"])}
    metrics = dict(report["metrics"])
    if all(checks.values()):
        decision = DECISION_PASS
    elif checks.get("latency_sample_minimum_pass") is not True and metrics.get("timeout_count") == 0 and metrics.get("runtime_error_count") == 0:
        decision = DECISION_KEEP
    else:
        decision = DECISION_BLOCKED
    return {"campaign": CAMPAIGN, "gate": "rf7_latency_stability", "decision": decision, "checks": checks, "metrics": metrics, "failures": failure_rows(checks, metrics)}


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    write_json(out_dir / "stability_report.json", report)
    write_jsonl(out_dir / "stability_failures.jsonl", report["failures"])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--observation-log", type=Path, default=DEFAULT_OBSERVATION_LOG)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_latency(observation_rows=load_jsonl(args.observation_log), policy=load_json(args.policy))
    report["inputs"] = {"policy": input_artifact(args.policy), "observation_log": input_artifact(args.observation_log)}
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
