"""RF2 WP6 decision gate.

This gate consumes frozen RF2 artifacts and issues the explicit campaign
decision. It is deliberately artifact-driven: it does not regenerate answers,
enable canary traffic, or promote the framework scenario route as a default.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

from traffic_rag.config import ProductionConfig
from traffic_rag.runtime.retriever import (
    DEFAULT_RETRIEVER_VARIANT,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    ROLLBACK_RETRIEVER_VARIANT,
)


CAMPAIGN = "rf2_decision_gate"
DEFAULT_WP0_REPORT = Path("data/laws/eval/rf2/wp0_rf1_freeze/report.json")
DEFAULT_GOLD_REPORT = Path("data/laws/eval/rf2/gold_integrity/report.json")
DEFAULT_OWNER_REPORT = Path("data/laws/eval/rf2/owner_review/report.json")
DEFAULT_ISSUE_REPORT = Path("data/laws/eval/rf2/scenario_answer_gold/candidate_strict_shadow/issue_evidence_report.json")
DEFAULT_SCENARIO_REPORT = Path("data/laws/eval/rf2/scenario_answer_gold/report.json")
DEFAULT_REGRESSION_REPORT = Path("data/laws/eval/rf2/regression/report.json")
DEFAULT_GROUP_METRICS = Path("data/laws/eval/rf2/scenario_answer_gold/per_group_metrics.csv")
DEFAULT_ROLLBACK_PLAN = Path("docs/06-campaigns/traffic-rag-rf2-wp6-rollback-rehearsal-plan.md")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf2/decision")

WP0_PASS_DECISION = "rf2_wp0_freeze_pass"
GOLD_PASS_DECISION = "rf2_gold_integrity_pass"
OWNER_PASS_DECISION = "rf2_owner_review_pass"
ISSUE_PASS_DECISION = "rf2_issue_evidence_shadow_pass"
SCENARIO_PASS_DECISION = "rf2_answer_gold_pass"
REGRESSION_PASS_DECISION = "rf2_regression_gate_pass"

KEEP_EXPERIMENTAL = "keep_experimental"
PREPARE_CANARY_PACKAGE = "prepare_canary_package"
REJECT_FRAMEWORK_CANDIDATE = "reject_framework_candidate"
INVALID_RUN = "invalid_run"

HARD_REJECT_METRICS = (
    "exact_citation_regression_count",
    "exact_citation_set_mismatch_count",
    "validity_regression_count",
    "validity_case_failure_count",
    "unsupported_issue_answer_count",
    "cross_issue_citation_count",
    "issue_cross_issue_citation_count",
    "issue_unsupported_issue_answer_count",
    "issue_strict_filter_false_negative_count",
    "redaction_violation_count",
    "redaction_scan_violation_count",
    "answer_hygiene_leak_count",
    "answer_eval_failure_bucket_count",
)

ROLLBACK_PLAN_TOKENS = (
    "rollback",
    "bm25_safe_router",
    "RETRIEVER_VARIANT=bm25_safe_router",
    "kill switch",
)


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_text(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def _load_group_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as stream:
        return [dict(row) for row in csv.DictReader(stream)]


def _metrics(report: dict[str, Any]) -> dict[str, Any]:
    value = report.get("metrics")
    return value if isinstance(value, dict) else {}


def _checks(report: dict[str, Any]) -> dict[str, Any]:
    value = report.get("checks")
    return value if isinstance(value, dict) else {}


def _metric(report: dict[str, Any], name: str, default: float = 0.0) -> float:
    value = _metrics(report).get(name, default)
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _int_metric(report: dict[str, Any], name: str, default: int = 0) -> int:
    return int(_metric(report, name, float(default)))


def _bool_cell(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def _float_cell(row: dict[str, str], name: str) -> float:
    try:
        return float(row.get(name) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _runtime_defaults() -> dict[str, Any]:
    config = ProductionConfig.from_env({})
    return {
        "runtime_default_retriever": DEFAULT_RETRIEVER_VARIANT,
        "runtime_rollback_retriever": ROLLBACK_RETRIEVER_VARIANT,
        "production_default_retriever": config.default_retriever,
        "production_retriever_variant": config.retriever_variant,
        "production_candidate_retriever": config.candidate_retriever,
        "production_rollback_retriever": config.rollback_retriever,
        "production_rollback_retriever_variant": config.rollback_retriever_variant,
        "live_canary_enabled": config.live_canary_enabled,
        "live_canary_capture_enabled": config.live_canary_capture_enabled,
        "live_canary_candidate_disabled": config.live_canary_candidate_disabled,
    }


def _critical_group_rows(group_rows: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    return [
        row
        for row in group_rows
        if row.get("dimension") == "taxonomy_group" and _bool_cell(row.get("gated"))
    ]


def _group_margin_failures(
    rows: list[dict[str, str]],
    *,
    high_control_threshold: float,
    meaningful_margin: float,
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for row in rows:
        group = str(row.get("group") or "<unknown>")
        control_fact = _float_cell(row, "control_required_fact_recall")
        candidate_fact = _float_cell(row, "candidate_required_fact_recall")
        control_citation = _float_cell(row, "control_citation_recall")
        candidate_citation = _float_cell(row, "candidate_citation_recall")
        if candidate_fact < control_fact:
            failures.append({"group": group, "metric": "required_fact_recall", "code": "candidate_below_control"})
        if candidate_citation < control_citation:
            failures.append({"group": group, "metric": "citation_recall", "code": "candidate_below_control"})
        if control_fact < high_control_threshold and candidate_fact - control_fact < meaningful_margin:
            failures.append({"group": group, "metric": "required_fact_recall", "code": "meaningful_margin_missing"})
        if control_citation < high_control_threshold and candidate_citation - control_citation < meaningful_margin:
            failures.append({"group": group, "metric": "citation_recall", "code": "meaningful_margin_missing"})
        if not _bool_cell(row.get("fact_margin_passed")):
            failures.append({"group": group, "metric": "required_fact_recall", "code": "wp4_fact_margin_failed"})
        if not _bool_cell(row.get("citation_margin_passed")):
            failures.append({"group": group, "metric": "citation_recall", "code": "wp4_citation_margin_failed"})
    return failures


def _rollback_plan_complete(text: str) -> bool:
    return bool(text.strip()) and all(token in text for token in ROLLBACK_PLAN_TOKENS)


def _hard_reject_metrics(
    *,
    scenario_report: dict[str, Any],
    regression_report: dict[str, Any],
) -> dict[str, int]:
    values: dict[str, int] = {}
    for name in HARD_REJECT_METRICS:
        values[name] = max(_int_metric(scenario_report, name), _int_metric(regression_report, name))
    return values


def _failure_rows(checks: dict[str, bool], metrics: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for check, passed in sorted(checks.items()):
        if passed:
            continue
        rows.append({"check": check, "metric_value": metrics.get(check), "code": "rf2_decision_check_failed"})
    return rows


def evaluate_decision(
    *,
    wp0_report: dict[str, Any],
    gold_report: dict[str, Any],
    owner_report: dict[str, Any],
    issue_report: dict[str, Any],
    scenario_report: dict[str, Any],
    regression_report: dict[str, Any],
    group_rows: list[dict[str, str]] | None = None,
    rollback_plan_text: str = "",
    runtime_defaults: dict[str, Any] | None = None,
    wp0_report_path: Path = DEFAULT_WP0_REPORT,
    gold_report_path: Path = DEFAULT_GOLD_REPORT,
    owner_report_path: Path = DEFAULT_OWNER_REPORT,
    issue_report_path: Path = DEFAULT_ISSUE_REPORT,
    scenario_report_path: Path = DEFAULT_SCENARIO_REPORT,
    regression_report_path: Path = DEFAULT_REGRESSION_REPORT,
    group_metrics_path: Path = DEFAULT_GROUP_METRICS,
    rollback_plan_path: Path = DEFAULT_ROLLBACK_PLAN,
    min_cases: int = 50,
    min_critical_groups: int = 6,
    high_control_threshold: float = 0.95,
    meaningful_margin: float = 0.05,
) -> dict[str, Any]:
    group_rows = group_rows or []
    runtime_defaults = runtime_defaults or _runtime_defaults()
    critical_rows = _critical_group_rows(group_rows)
    group_margin_failures = _group_margin_failures(
        critical_rows,
        high_control_threshold=high_control_threshold,
        meaningful_margin=meaningful_margin,
    )
    hard_metrics = _hard_reject_metrics(scenario_report=scenario_report, regression_report=regression_report)
    hard_reject_violation_count = sum(value for value in hard_metrics.values() if value > 0)
    owner_metrics = _metrics(owner_report)
    gold_metrics = _metrics(gold_report)
    scenario_metrics = _metrics(scenario_report)
    regression_metrics = _metrics(regression_report)
    scenario_checks = _checks(scenario_report)

    metrics: dict[str, Any] = {
        "gold_cases": int(gold_metrics.get("gold_cases") or scenario_metrics.get("gold_cases") or 0),
        "frozen_cases": int(owner_metrics.get("frozen_cases") or 0),
        "evaluated_cases": int(scenario_metrics.get("evaluated_cases") or regression_metrics.get("evaluated_cases") or 0),
        "answer_eval_cases": int(regression_metrics.get("answer_eval_cases") or 0),
        "candidate_required_fact_recall": float(scenario_metrics.get("candidate_required_fact_recall") or 0.0),
        "control_required_fact_recall": float(scenario_metrics.get("control_required_fact_recall") or 0.0),
        "candidate_citation_recall": float(scenario_metrics.get("candidate_citation_recall") or 0.0),
        "control_citation_recall": float(scenario_metrics.get("control_citation_recall") or 0.0),
        "candidate_latency_p95_ms": float(scenario_metrics.get("candidate_latency_p95_ms") or 0.0),
        "latency_limit_p95_ms": float(scenario_metrics.get("latency_limit_p95_ms") or 0.0),
        "critical_group_count": len(critical_rows),
        "critical_group_margin_failure_count": len(group_margin_failures),
        "hard_reject_violation_count": hard_reject_violation_count,
        "rollback_plan_required_token_count": len(ROLLBACK_PLAN_TOKENS),
    }
    metrics.update({f"hard_{name}": value for name, value in hard_metrics.items()})

    default_retrievers = {
        str(runtime_defaults.get("runtime_default_retriever") or ""),
        str(runtime_defaults.get("production_default_retriever") or ""),
        str(runtime_defaults.get("production_retriever_variant") or ""),
    }
    rollback_retrievers = {
        str(runtime_defaults.get("runtime_rollback_retriever") or ""),
        str(runtime_defaults.get("production_rollback_retriever") or ""),
        str(runtime_defaults.get("production_rollback_retriever_variant") or ""),
    }

    checks: dict[str, bool] = {
        "wp0_report_exists": wp0_report_path.is_file() or bool(wp0_report),
        "gold_integrity_report_exists": gold_report_path.is_file() or bool(gold_report),
        "owner_review_report_exists": owner_report_path.is_file() or bool(owner_report),
        "issue_evidence_report_exists": issue_report_path.is_file() or bool(issue_report),
        "scenario_answer_report_exists": scenario_report_path.is_file() or bool(scenario_report),
        "regression_report_exists": regression_report_path.is_file() or bool(regression_report),
        "per_group_metrics_exists": group_metrics_path.is_file() or bool(group_rows),
        "wp0_freeze_passed": wp0_report.get("decision") == WP0_PASS_DECISION,
        "gold_integrity_passed": gold_report.get("decision") == GOLD_PASS_DECISION,
        "owner_review_passed": owner_report.get("decision") == OWNER_PASS_DECISION,
        "strict_issue_evidence_passed": issue_report.get("decision") == ISSUE_PASS_DECISION,
        "scenario_answer_gold_passed": scenario_report.get("decision") == SCENARIO_PASS_DECISION,
        "regression_gate_passed": regression_report.get("decision") == REGRESSION_PASS_DECISION,
        "frozen_owner_approved_cases_min": metrics["frozen_cases"] >= min_cases,
        "gold_case_count_min": metrics["gold_cases"] >= min_cases,
        "evaluated_case_count_min": metrics["evaluated_cases"] >= min_cases,
        "answer_eval_case_count_min": metrics["answer_eval_cases"] >= min_cases,
        "critical_group_rows_min": metrics["critical_group_count"] >= min_critical_groups,
        "critical_group_margin_passed": not group_margin_failures,
        "wp4_taxonomy_group_margin_passed": scenario_checks.get("taxonomy_group_margin_passed") is True,
        "wp4_high_control_margin_clean": _int_metric(scenario_report, "high_control_margin_violation_count") == 0,
        "candidate_fact_recall_not_below_control": metrics["candidate_required_fact_recall"] >= metrics["control_required_fact_recall"],
        "candidate_citation_recall_not_below_control": metrics["candidate_citation_recall"] >= metrics["control_citation_recall"],
        "latency_within_threshold": metrics["candidate_latency_p95_ms"] <= metrics["latency_limit_p95_ms"],
        "critical_violations_zero": hard_reject_violation_count == 0,
        "rollback_rehearsal_plan_written": rollback_plan_path.is_file() or bool(rollback_plan_text.strip()),
        "rollback_rehearsal_plan_complete": _rollback_plan_complete(rollback_plan_text),
        "runtime_default_safe_router": runtime_defaults.get("runtime_default_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        "runtime_rollback_safe_router": runtime_defaults.get("runtime_rollback_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        "production_default_safe_router": runtime_defaults.get("production_default_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        "production_rollback_safe_router": rollback_retrievers == {RETRIEVER_BM25_SAFE_ROUTER},
        "framework_candidate_not_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE not in default_retrievers,
        "live_canary_disabled_by_default": runtime_defaults.get("live_canary_enabled") is False
        and runtime_defaults.get("live_canary_capture_enabled") is False,
    }

    invalid_checks = (
        "wp0_report_exists",
        "gold_integrity_report_exists",
        "owner_review_report_exists",
        "issue_evidence_report_exists",
        "scenario_answer_report_exists",
        "regression_report_exists",
        "per_group_metrics_exists",
    )
    prepare_checks = (
        "wp0_freeze_passed",
        "gold_integrity_passed",
        "owner_review_passed",
        "strict_issue_evidence_passed",
        "scenario_answer_gold_passed",
        "regression_gate_passed",
        "frozen_owner_approved_cases_min",
        "gold_case_count_min",
        "evaluated_case_count_min",
        "answer_eval_case_count_min",
        "critical_group_rows_min",
        "critical_group_margin_passed",
        "wp4_taxonomy_group_margin_passed",
        "wp4_high_control_margin_clean",
        "candidate_fact_recall_not_below_control",
        "candidate_citation_recall_not_below_control",
        "latency_within_threshold",
        "critical_violations_zero",
        "rollback_rehearsal_plan_written",
        "rollback_rehearsal_plan_complete",
        "runtime_default_safe_router",
        "runtime_rollback_safe_router",
        "production_default_safe_router",
        "production_rollback_safe_router",
        "framework_candidate_not_default",
        "live_canary_disabled_by_default",
    )
    invalid_decision = any(
        str(report.get("decision") or "").endswith("invalid_artifacts") or report.get("decision") == INVALID_RUN
        for report in (wp0_report, gold_report, owner_report, issue_report, scenario_report, regression_report)
    )
    if not all(checks[key] for key in invalid_checks) or invalid_decision:
        decision = INVALID_RUN
    elif hard_reject_violation_count > 0:
        decision = REJECT_FRAMEWORK_CANDIDATE
    elif all(checks[key] for key in prepare_checks):
        decision = PREPARE_CANARY_PACKAGE
    else:
        decision = KEEP_EXPERIMENTAL

    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "failures": _failure_rows(checks, metrics),
        "group_margin_failures": group_margin_failures,
        "runtime_defaults": runtime_defaults,
        "inputs": {
            "wp0_report": str(wp0_report_path),
            "gold_integrity_report": str(gold_report_path),
            "owner_review_report": str(owner_report_path),
            "issue_evidence_report": str(issue_report_path),
            "scenario_answer_report": str(scenario_report_path),
            "regression_report": str(regression_report_path),
            "per_group_metrics": str(group_metrics_path),
            "rollback_plan": str(rollback_plan_path),
        },
        "config": {
            "min_cases": min_cases,
            "min_critical_groups": min_critical_groups,
            "high_control_threshold": high_control_threshold,
            "meaningful_margin": meaningful_margin,
        },
        "scope": {
            "artifact_driven": True,
            "candidate": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "control": RETRIEVER_BM25_SAFE_ROUTER,
            "canary_enabled": False,
            "production_default_changed": False,
            "default_promotion_approved": False,
            "next_campaign_required_for_canary": decision == PREPARE_CANARY_PACKAGE,
        },
    }


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def _package_manifest(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "decision": report["decision"],
        "candidate": report["scope"]["candidate"],
        "control": report["scope"]["control"],
        "eligible_to_prepare_canary_package": report["decision"] == PREPARE_CANARY_PACKAGE,
        "canary_enabled": False,
        "production_default_changed": False,
        "required_next_campaign": "separate RF2 canary/release campaign before any user traffic",
        "required_artifacts": report["inputs"],
        "safety_notes": [
            "Each answered issue must keep its own evidence.",
            "Do not reuse citations across issues.",
            "Rollback remains bm25_safe_router.",
            "Feature flag/default traffic remains off in this WP6 decision.",
        ],
    }


def _input_artifacts(report: dict[str, Any]) -> dict[str, Any]:
    artifacts: dict[str, Any] = {}
    for name, raw_path in report["inputs"].items():
        path = Path(raw_path)
        payload = _load_json(path) if path.suffix.lower() == ".json" else {}
        artifacts[name] = {
            "path": str(path),
            "exists": path.is_file(),
            "sha256": _sha256_file(path),
            "campaign": payload.get("campaign"),
            "decision": payload.get("decision"),
        }
    return artifacts


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "report.json", report)
    _write_json(out_dir / "metrics.json", report["metrics"])
    _write_json(out_dir / "canary_package_manifest.json", _package_manifest(report))
    _write_json(out_dir / "input_artifacts.json", _input_artifacts(report))
    _write_jsonl(out_dir / "failures.jsonl", report["failures"])
    _write_jsonl(out_dir / "group_margin_failures.jsonl", report["group_margin_failures"])

    lines = [
        "# RF2 WP6 Decision Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Scope",
        "",
        "- `canary_enabled`: `False`",
        "- `production_default_changed`: `False`",
        "- `default_promotion_approved`: `False`",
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

    if report["decision"] == PREPARE_CANARY_PACKAGE:
        explanation = "RF2 artifacts are strong enough to prepare a separate canary package campaign."
    elif report["decision"] == KEEP_EXPERIMENTAL:
        explanation = "RF2 remains experimental; at least one non-reject promotion prerequisite is missing."
    elif report["decision"] == REJECT_FRAMEWORK_CANDIDATE:
        explanation = "RF2 found hard legal-answer safety regressions; reject or redesign the candidate."
    else:
        explanation = "RF2 decision inputs are incomplete or invalid; rerun missing upstream gates."
    (out_dir / "decision.md").write_text(
        "\n".join(
            [
                "# RF2 WP6 Decision",
                "",
                f"Decision: `{report['decision']}`",
                "",
                explanation,
                "",
                "This decision does not enable production traffic, canary traffic, or default promotion.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    return evaluate_decision(
        wp0_report=_load_json(args.wp0_report),
        gold_report=_load_json(args.gold_report),
        owner_report=_load_json(args.owner_report),
        issue_report=_load_json(args.issue_report),
        scenario_report=_load_json(args.scenario_report),
        regression_report=_load_json(args.regression_report),
        group_rows=_load_group_rows(args.group_metrics),
        rollback_plan_text=_read_text(args.rollback_plan),
        wp0_report_path=args.wp0_report,
        gold_report_path=args.gold_report,
        owner_report_path=args.owner_report,
        issue_report_path=args.issue_report,
        scenario_report_path=args.scenario_report,
        regression_report_path=args.regression_report,
        group_metrics_path=args.group_metrics,
        rollback_plan_path=args.rollback_plan,
        min_cases=args.min_cases,
        min_critical_groups=args.min_critical_groups,
        high_control_threshold=args.high_control_threshold,
        meaningful_margin=args.meaningful_margin,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wp0-report", type=Path, default=DEFAULT_WP0_REPORT)
    parser.add_argument("--gold-report", type=Path, default=DEFAULT_GOLD_REPORT)
    parser.add_argument("--owner-report", type=Path, default=DEFAULT_OWNER_REPORT)
    parser.add_argument("--issue-report", type=Path, default=DEFAULT_ISSUE_REPORT)
    parser.add_argument("--scenario-report", type=Path, default=DEFAULT_SCENARIO_REPORT)
    parser.add_argument("--regression-report", type=Path, default=DEFAULT_REGRESSION_REPORT)
    parser.add_argument("--group-metrics", type=Path, default=DEFAULT_GROUP_METRICS)
    parser.add_argument("--rollback-plan", type=Path, default=DEFAULT_ROLLBACK_PLAN)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-cases", type=int, default=50)
    parser.add_argument("--min-critical-groups", type=int, default=6)
    parser.add_argument("--high-control-threshold", type=float, default=0.95)
    parser.add_argument("--meaningful-margin", type=float, default=0.05)
    parser.add_argument("--ci", action="store_true")
    parser.add_argument(
        "--require-prepare-canary-package",
        action="store_true",
        help="Fail unless the WP6 decision is prepare_canary_package.",
    )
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
    if args.ci and report["decision"] in {INVALID_RUN, REJECT_FRAMEWORK_CANDIDATE}:
        return 1
    if args.require_prepare_canary_package and report["decision"] != PREPARE_CANARY_PACKAGE:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
