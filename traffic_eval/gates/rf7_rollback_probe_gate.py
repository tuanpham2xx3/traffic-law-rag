"""RF7 rollback probe gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact, write_json, write_jsonl
from traffic_rag.runtime.framework_post_promotion_monitoring import CAMPAIGN, load_json, rollback_probe_report, validate_rollback_probe


DEFAULT_ROLLBACK_REPORT = Path("data/laws/eval/rf7/rollback_probe/rollback_probe_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf7/rollback_probe")

DECISION_PASS = "rf7_rollback_probe_pass"
DECISION_BLOCKED = "rf7_rollback_probe_blocked"


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [{"check": key, "metric_value": metrics.get(key), "code": "rf7_rollback_probe_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_rollback(payload: Mapping[str, Any]) -> dict[str, Any]:
    validation = validate_rollback_probe(payload)
    checks = {"rollback_probe_pass": validation.get("valid") is True, **dict(validation.get("checks") or {})}
    metrics = {"rollback_event_count": int(validation.get("event_count") or 0)}
    decision = DECISION_PASS if all(checks.values()) else DECISION_BLOCKED
    return {"campaign": CAMPAIGN, "gate": "rf7_rollback_probe", "decision": decision, "checks": checks, "metrics": metrics, "failures": failure_rows(checks, metrics)}


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    write_json(out_dir / "rollback_probe_gate_report.json", report)
    write_jsonl(out_dir / "rollback_probe_failures.jsonl", report["failures"])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rollback-report", type=Path, default=DEFAULT_ROLLBACK_REPORT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--materialize-default", action="store_true")
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.materialize_default or not args.rollback_report.exists():
        write_json(args.rollback_report, rollback_probe_report())
    report = evaluate_rollback(load_json(args.rollback_report))
    report["inputs"] = {"rollback_report": input_artifact(args.rollback_report)}
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
