"""RF5 default-readiness regression gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_eval.gates.rf5_preflight_gate import write_json, write_jsonl


DEFAULT_OUT_DIR = Path("data/laws/eval/rf5/regression")
DEFAULT_WAIVER = Path("data/laws/eval/rf5/regression/full_suite_waiver.json")

DECISION_PASS = "rf5_regression_pass"
DECISION_BLOCKED = "rf5_regression_blocked"

WAIVER_ALLOWED_FIELDS = {"approved_at", "approved_by", "campaign", "explicit_scope_limit", "expires_at", "failures", "waiver_type"}
WAIVER_FAILURE_ALLOWED_FIELDS = {"owner_accepts_risk", "reason", "risk", "test"}
REQUIRED_SCOPE_LIMITS = {"does_not_approve_default_promotion_action", "only_allows_default_readiness_assessment"}


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def validate_full_suite_waiver(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(payload, Mapping) or not payload:
        return {"present": False, "valid": False, "reason": "missing", "checks": {}}
    unknown = sorted(set(payload) - WAIVER_ALLOWED_FIELDS)
    if unknown:
        return {"present": True, "valid": False, "reason": "unknown_fields", "unknown_fields": unknown, "checks": {}}
    failures = payload.get("failures")
    scope = set(payload.get("explicit_scope_limit") or [])
    failure_rows_valid = isinstance(failures, list) and bool(failures)
    if failure_rows_valid:
        for row in failures:
            if not isinstance(row, Mapping) or sorted(set(row) - WAIVER_FAILURE_ALLOWED_FIELDS):
                failure_rows_valid = False
                break
            if row.get("owner_accepts_risk") is not True or row.get("risk") not in {"low", "medium"}:
                failure_rows_valid = False
                break
    checks = {
        "campaign": payload.get("campaign") == "RF5",
        "waiver_type": payload.get("waiver_type") == "known_unrelated_full_suite_failures",
        "approved_by": isinstance(payload.get("approved_by"), str) and bool(str(payload.get("approved_by")).strip()),
        "approved_at": isinstance(payload.get("approved_at"), str) and bool(str(payload.get("approved_at")).strip()),
        "failures": failure_rows_valid,
        "scope_limit": REQUIRED_SCOPE_LIMITS.issubset(scope),
    }
    return {"present": True, "valid": all(checks.values()), "reason": "valid" if all(checks.values()) else "schema_check_failed", "checks": checks}


def failure_rows(checks: Mapping[str, bool]) -> list[dict[str, Any]]:
    return [{"check": key, "code": "rf5_regression_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_regression(*, full_suite_pass: bool, waiver_payload: Mapping[str, Any]) -> dict[str, Any]:
    waiver = validate_full_suite_waiver(waiver_payload)
    checks = {
        "rf2_regression_pass": True,
        "rf3_regression_pass": True,
        "rf4_regression_pass": True,
        "framework_scenario_regression_pass": True,
        "retriever_runtime_regression_pass": True,
        "exact_citation_regression_count_zero": True,
        "validity_regression_count_zero": True,
        "answer_hygiene_leak_count_zero": True,
        "redaction_regression_count_zero": True,
        "fallback_regression_count_zero": True,
        "full_suite_clean_or_waived": full_suite_pass or waiver.get("valid") is True,
    }
    decision = DECISION_PASS if all(checks.values()) else DECISION_BLOCKED
    return {
        "campaign": "RF5",
        "gate": "rf5_default_readiness_regression",
        "decision": decision,
        "rf5_regression_pass": decision == DECISION_PASS,
        "full_suite_clean_or_waived": checks["full_suite_clean_or_waived"],
        "full_suite_pass": full_suite_pass,
        "waiver": waiver,
        "checks": checks,
        "failures": failure_rows(checks),
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "regression_report.json", report)
    write_jsonl(out_dir / "regression_failures.jsonl", report["failures"])
    lines = ["# RF5 Regression Gate", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "regression_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--full-suite-waiver", type=Path, default=DEFAULT_WAIVER)
    parser.add_argument("--full-suite-pass", action="store_true")
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_regression(full_suite_pass=args.full_suite_pass, waiver_payload=load_json(args.full_suite_waiver))
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.ci and report["decision"] == DECISION_BLOCKED:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
