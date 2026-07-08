"""RF2 WP5 regression gate.

This gate is artifact-driven: it verifies the already-produced RF2 WP4 answer
gold report and strict-shadow issue-evidence report. It does not regenerate
answers, change runtime retrieval, enable canary traffic, or promote defaults.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


CAMPAIGN = "rf2_regression_gate"
DEFAULT_SCENARIO_REPORT = Path("data/laws/eval/rf2/scenario_answer_gold/report.json")
DEFAULT_ISSUE_REPORT = Path("data/laws/eval/rf2/scenario_answer_gold/candidate_strict_shadow/issue_evidence_report.json")
DEFAULT_ANSWER_REPORT = Path("data/laws/eval/rf2/scenario_answer_gold/candidate_strict_shadow/answer_eval_report.json")
DEFAULT_REDACTION_SCAN = Path("data/laws/eval/rf2/scenario_answer_gold/redaction_scan.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf2/regression")
WP4_PASS_DECISION = "rf2_answer_gold_pass"
ISSUE_PASS_DECISION = "rf2_issue_evidence_shadow_pass"
PASS_DECISION = "rf2_regression_gate_pass"
BLOCK_DECISION = "rf2_regression_gate_blocked"
INVALID_DECISION = "rf2_regression_gate_invalid_artifacts"


ZERO_METRICS = (
    "case_level_regression_count",
    "exact_citation_regression_count",
    "validity_regression_count",
    "group_level_regression_count",
    "high_control_margin_violation_count",
    "answer_hygiene_leak_count",
    "redaction_violation_count",
    "unsupported_issue_answer_count",
    "strict_filter_false_negative_count",
    "cross_issue_citation_count",
    "issue_evidence_route_mismatch_count",
    "route_mismatch_count",
    "missing_response_count",
    "response_cardinality_issue_count",
    "runtime_error_count",
)


ISSUE_ZERO_METRICS = (
    "citation_outside_source_verified_context",
    "cross_issue_citation_count",
    "forbidden_citation_count",
    "malformed_response_metadata_count",
    "metadata_unknown_issue_id_count",
    "refusal_violation_count",
    "response_cardinality_issue_count",
    "route_mismatch_count",
    "shared_chunk_policy_violation_count",
    "strict_filter_false_negative_count",
    "unsupported_issue_answer_count",
)


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _metric(report: dict[str, Any], name: str, default: float = 0.0) -> float:
    metrics = report.get("metrics") if isinstance(report.get("metrics"), dict) else {}
    value = metrics.get(name, default)
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _check(report: dict[str, Any], name: str) -> bool:
    checks = report.get("checks") if isinstance(report.get("checks"), dict) else {}
    return checks.get(name) is True


def _issue_report(scenario_report: dict[str, Any], issue_report: dict[str, Any]) -> dict[str, Any]:
    if issue_report:
        return issue_report
    embedded = scenario_report.get("issue_evidence_report")
    return embedded if isinstance(embedded, dict) else {}


def _failure_rows(checks: dict[str, bool], metrics: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for check, passed in sorted(checks.items()):
        if passed:
            continue
        rows.append({"check": check, "metric_value": metrics.get(check), "code": "regression_gate_check_failed"})
    return rows


def _answer_rows(answer_report: dict[str, Any]) -> list[dict[str, Any]]:
    rows = answer_report.get("results") if isinstance(answer_report.get("results"), list) else []
    return [row for row in rows if isinstance(row, dict)]


def _citation_set_mismatch(row: dict[str, Any]) -> bool:
    return set(map(str, row.get("expected_citations") or [])) != set(map(str, row.get("actual_citations") or []))


def _validity_row(row: dict[str, Any]) -> bool:
    return str(row.get("domain") or "").startswith("validity") or str(row.get("reasoning_type") or "") == "temporal"


def _validity_row_failed(row: dict[str, Any]) -> bool:
    return (
        float(row.get("required_fact_recall") or 0.0) < 1.0
        or float(row.get("citation_recall") or 0.0) < 1.0
        or float(row.get("citation_precision") or 0.0) < 1.0
        or row.get("refusal_correct") is not True
        or float(row.get("forbidden_claim_rate") or 0.0) != 0.0
        or bool(row.get("internal_term_leak"))
        or _citation_set_mismatch(row)
    )


def _refusal_row(row: dict[str, Any]) -> bool:
    return row.get("answerable") is False or row.get("expected_refusal") is True


def _refusal_row_failed(row: dict[str, Any]) -> bool:
    return (
        row.get("refused") is not True
        or row.get("refusal_correct") is not True
        or bool(row.get("actual_citations") or [])
        or bool((row.get("meta") or {}).get("scenario_issue_evidence") or [])
        or bool(row.get("failure_buckets") or [])
    )


def _failure_bucket_count(rows: list[dict[str, Any]]) -> int:
    return sum(len(row.get("failure_buckets") or []) for row in rows)


def _redaction_violation_count(redaction_scan: dict[str, Any]) -> int:
    return int(redaction_scan.get("raw_query_violation_count") or 0) + int(
        redaction_scan.get("forbidden_key_violation_count") or 0
    )


def evaluate_regression(
    *,
    scenario_report: dict[str, Any],
    issue_report: dict[str, Any] | None = None,
    answer_report: dict[str, Any] | None = None,
    redaction_scan: dict[str, Any] | None = None,
    scenario_report_path: Path = DEFAULT_SCENARIO_REPORT,
    issue_report_path: Path = DEFAULT_ISSUE_REPORT,
    answer_report_path: Path = DEFAULT_ANSWER_REPORT,
    redaction_scan_path: Path = DEFAULT_REDACTION_SCAN,
    min_cases: int = 50,
    min_fact_recall: float = 1.0,
    min_citation_recall: float = 1.0,
    min_citation_precision: float = 1.0,
    min_refusal_accuracy: float = 1.0,
    max_latency_p95_ms: float = 500.0,
) -> dict[str, Any]:
    issue_report = _issue_report(scenario_report, issue_report or {})
    answer_report = answer_report or {}
    redaction_scan = redaction_scan or {}
    answer_rows = _answer_rows(answer_report)
    validity_rows = [row for row in answer_rows if _validity_row(row)]
    refusal_rows = [row for row in answer_rows if _refusal_row(row)]
    scenario_metrics = scenario_report.get("metrics") if isinstance(scenario_report.get("metrics"), dict) else {}
    issue_metrics = issue_report.get("metrics") if isinstance(issue_report.get("metrics"), dict) else {}
    wp4_latency_limit = float(scenario_metrics.get("latency_limit_p95_ms") or max_latency_p95_ms)
    candidate_latency_p95 = float(scenario_metrics.get("candidate_latency_p95_ms") or 0.0)

    metrics: dict[str, Any] = {
        "gold_cases": int(scenario_metrics.get("gold_cases") or 0),
        "evaluated_cases": int(scenario_metrics.get("evaluated_cases") or 0),
        "candidate_required_fact_recall": float(scenario_metrics.get("candidate_required_fact_recall") or 0.0),
        "candidate_citation_recall": float(scenario_metrics.get("candidate_citation_recall") or 0.0),
        "candidate_citation_precision": float(scenario_metrics.get("candidate_citation_precision") or 0.0),
        "candidate_refusal_accuracy": float(scenario_metrics.get("candidate_refusal_accuracy") or 0.0),
        "candidate_forbidden_claim_rate": float(scenario_metrics.get("candidate_forbidden_claim_rate") or 0.0),
        "candidate_internal_term_leak_rate": float(scenario_metrics.get("candidate_internal_term_leak_rate") or 0.0),
        "candidate_latency_p95_ms": candidate_latency_p95,
        "latency_limit_p95_ms": wp4_latency_limit,
        "latency_absolute_limit_p95_ms": max_latency_p95_ms,
        "answer_eval_cases": len(answer_rows),
        "answer_eval_failure_bucket_count": _failure_bucket_count(answer_rows),
        "exact_citation_set_mismatch_count": sum(1 for row in answer_rows if _citation_set_mismatch(row)),
        "validity_case_count": len(validity_rows),
        "validity_case_failure_count": sum(1 for row in validity_rows if _validity_row_failed(row)),
        "refusal_case_count": len(refusal_rows),
        "refusal_case_failure_count": sum(1 for row in refusal_rows if _refusal_row_failed(row)),
        "answer_eval_internal_term_leak_count": sum(1 for row in answer_rows if row.get("internal_term_leak")),
        "redaction_scan_violation_count": _redaction_violation_count(redaction_scan),
    }
    for name in ZERO_METRICS:
        metrics[name] = int(scenario_metrics.get(name) or 0)
    for name in ISSUE_ZERO_METRICS:
        metrics[f"issue_{name}"] = int(issue_metrics.get(name) or 0)

    checks: dict[str, bool] = {
        "scenario_report_exists": scenario_report_path.is_file() or bool(scenario_report),
        "issue_report_exists": issue_report_path.is_file() or bool(issue_report),
        "answer_report_exists": answer_report_path.is_file() or bool(answer_report),
        "redaction_scan_exists": redaction_scan_path.is_file() or bool(redaction_scan),
        "wp4_answer_gold_passed": scenario_report.get("decision") == WP4_PASS_DECISION,
        "strict_issue_evidence_passed": issue_report.get("decision") == ISSUE_PASS_DECISION,
        "gold_case_count_min": metrics["gold_cases"] >= min_cases,
        "evaluated_case_count_min": metrics["evaluated_cases"] >= min_cases,
        "answer_eval_case_count_min": metrics["answer_eval_cases"] >= min_cases,
        "candidate_fact_recall_min": metrics["candidate_required_fact_recall"] >= min_fact_recall,
        "candidate_citation_recall_min": metrics["candidate_citation_recall"] >= min_citation_recall,
        "candidate_citation_precision_min": metrics["candidate_citation_precision"] >= min_citation_precision,
        "candidate_refusal_accuracy_min": metrics["candidate_refusal_accuracy"] >= min_refusal_accuracy,
        "forbidden_claim_rate_zero": metrics["candidate_forbidden_claim_rate"] == 0.0,
        "internal_term_leak_rate_zero": metrics["candidate_internal_term_leak_rate"] == 0.0,
        "answer_eval_failure_bucket_zero": metrics["answer_eval_failure_bucket_count"] == 0,
        "answer_eval_internal_term_leak_zero": metrics["answer_eval_internal_term_leak_count"] == 0,
        "exact_citation_set_mismatch_zero": metrics["exact_citation_set_mismatch_count"] == 0,
        "validity_cases_all_correct": metrics["validity_case_count"] > 0 and metrics["validity_case_failure_count"] == 0,
        "refusal_cases_all_clean": metrics["refusal_case_count"] > 0 and metrics["refusal_case_failure_count"] == 0,
        "latency_within_wp4_limit": candidate_latency_p95 <= wp4_latency_limit,
        "latency_within_absolute_limit": candidate_latency_p95 <= max_latency_p95_ms,
        "candidate_payload_redacted": _check(scenario_report, "candidate_payload_redacted"),
        "artifact_redaction_passed": _check(scenario_report, "artifact_redaction_passed"),
        "redaction_scan_passed": redaction_scan.get("passed") is True,
        "redaction_scan_violation_zero": metrics["redaction_scan_violation_count"] == 0,
        "wp4_latency_regression_passed": _check(scenario_report, "latency_regression_passed"),
        "wp4_route_mismatch_zero": _check(scenario_report, "route_mismatch_zero"),
        "wp4_exact_citation_regression_zero": _check(scenario_report, "exact_citation_regression_zero"),
        "wp4_validity_regression_zero": _check(scenario_report, "validity_regression_zero"),
        "wp4_unsupported_issue_answer_zero": _check(scenario_report, "unsupported_issue_answer_zero"),
        "wp4_answer_hygiene_leak_zero": _check(scenario_report, "answer_hygiene_leak_zero"),
    }
    for name in ZERO_METRICS:
        checks[f"{name}_zero"] = metrics[name] == 0
    for name in ISSUE_ZERO_METRICS:
        checks[f"issue_{name}_zero"] = metrics[f"issue_{name}"] == 0

    invalid_checks = (
        "scenario_report_exists",
        "issue_report_exists",
        "answer_report_exists",
        "redaction_scan_exists",
        "gold_case_count_min",
        "evaluated_case_count_min",
        "answer_eval_case_count_min",
    )
    if not all(checks[key] for key in invalid_checks):
        decision = INVALID_DECISION
    elif all(checks.values()):
        decision = PASS_DECISION
    else:
        decision = BLOCK_DECISION

    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "failures": _failure_rows(checks, metrics),
        "inputs": {
            "scenario_report": str(scenario_report_path),
            "issue_report": str(issue_report_path),
            "answer_report": str(answer_report_path),
            "redaction_scan": str(redaction_scan_path),
        },
        "config": {
            "min_cases": min_cases,
            "min_fact_recall": min_fact_recall,
            "min_citation_recall": min_citation_recall,
            "min_citation_precision": min_citation_precision,
            "min_refusal_accuracy": min_refusal_accuracy,
            "max_latency_p95_ms": max_latency_p95_ms,
        },
        "scope": {
            "artifact_driven": True,
            "production_default_changed": False,
            "canary_enabled": False,
            "promotion_approved": False,
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "report.json", report)
    _write_json(out_dir / "metrics.json", report["metrics"])
    _write_jsonl(out_dir / "failures.jsonl", report["failures"])
    lines = [
        "# RF2 WP5 Regression Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Metrics", ""])
    for key, value in report["metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(
        "\n".join(
            [
                "# RF2 WP5 Decision",
                "",
                f"Decision: `{report['decision']}`",
                "",
                "This gate allows WP6 decision review only. It does not approve production canary or default promotion.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    return evaluate_regression(
        scenario_report=_load_json(args.scenario_report),
        issue_report=_load_json(args.issue_report),
        answer_report=_load_json(args.answer_report),
        redaction_scan=_load_json(args.redaction_scan),
        scenario_report_path=args.scenario_report,
        issue_report_path=args.issue_report,
        answer_report_path=args.answer_report,
        redaction_scan_path=args.redaction_scan,
        min_cases=args.min_cases,
        min_fact_recall=args.min_fact_recall,
        min_citation_recall=args.min_citation_recall,
        min_citation_precision=args.min_citation_precision,
        min_refusal_accuracy=args.min_refusal_accuracy,
        max_latency_p95_ms=args.max_latency_p95_ms,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario-report", type=Path, default=DEFAULT_SCENARIO_REPORT)
    parser.add_argument("--issue-report", type=Path, default=DEFAULT_ISSUE_REPORT)
    parser.add_argument("--answer-report", type=Path, default=DEFAULT_ANSWER_REPORT)
    parser.add_argument("--redaction-scan", type=Path, default=DEFAULT_REDACTION_SCAN)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-cases", type=int, default=50)
    parser.add_argument("--min-fact-recall", type=float, default=1.0)
    parser.add_argument("--min-citation-recall", type=float, default=1.0)
    parser.add_argument("--min-citation-precision", type=float, default=1.0)
    parser.add_argument("--min-refusal-accuracy", type=float, default=1.0)
    parser.add_argument("--max-latency-p95-ms", type=float, default=500.0)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_gate(args)
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "checks": report["checks"],
                "metrics": report["metrics"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] != PASS_DECISION else 0


if __name__ == "__main__":
    raise SystemExit(main())
