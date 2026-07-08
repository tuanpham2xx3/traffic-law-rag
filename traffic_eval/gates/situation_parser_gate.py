"""Parser-only gate for the Situation Parser candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

from traffic_rag.query_understanding.situation_parser import parse_situation


DEFAULT_FIXTURE = Path("tests/fixtures/situation-parser-gold-v1.yaml")
DEFAULT_OUT_DIR = Path("data/laws/eval/situation_parser")


def _load_cases(path: Path) -> list[dict[str, Any]]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cases = raw.get("cases")
    if not isinstance(cases, list):
        raise ValueError("situation parser fixture must contain top-level cases")
    return cases


def _contains_all(actual: tuple[str, ...], expected: list[str] | None) -> bool:
    expected = expected or []
    return all(item in actual for item in expected)


def _query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


def _sanitize_parsed(parsed) -> dict[str, Any]:
    return {
        "query_type": parsed.query_type,
        "query_date": parsed.query_date,
        "vehicle_type": list(parsed.vehicle_type),
        "actor": list(parsed.actor),
        "actions": list(parsed.actions),
        "conditions": list(parsed.conditions),
        "exceptions": list(parsed.exceptions),
        "location_context": list(parsed.location_context),
        "time_context": list(parsed.time_context),
        "legal_issues_count": len(parsed.legal_issues),
        "issue_count": len(parsed.issues),
        "retrieval_query_count": len(parsed.retrieval_queries),
        "confidence": parsed.confidence,
        "needs_clarification": parsed.needs_clarification,
        "missing_fields": list(parsed.missing_fields),
        "parser_warnings": list(parsed.parser_warnings),
        "issues": [
            {
                "issue_id": issue.issue_id,
                "action": issue.action,
                "actor": list(issue.actor),
                "vehicle_type": list(issue.vehicle_type),
                "condition_count": len(issue.conditions),
                "exception_count": len(issue.exceptions),
            }
            for issue in parsed.issues
        ],
    }


def _check_expected(case: dict[str, Any], parsed) -> dict[str, bool]:
    expected = case.get("expected") or {}
    issue_actions = tuple(issue.action for issue in parsed.issues)
    checks = {
        "query_type": not expected.get("query_type") or parsed.query_type == expected["query_type"],
        "vehicle_type": _contains_all(parsed.vehicle_type, expected.get("vehicle_type")),
        "actions": _contains_all(parsed.actions, expected.get("actions")),
        "conditions": _contains_all(parsed.conditions, expected.get("conditions")),
        "exceptions": _contains_all(parsed.exceptions, expected.get("exceptions")),
        "time_context": _contains_all(parsed.time_context, expected.get("time_context")),
        "issue_actions": _contains_all(issue_actions, expected.get("issue_actions")),
        "missing_fields": _contains_all(parsed.missing_fields, expected.get("missing_fields")),
        "parser_warnings_contains": _contains_all(parsed.parser_warnings, expected.get("parser_warnings_contains")),
        "legal_issues_count": expected.get("legal_issues_count") is None
        or len(parsed.legal_issues) == int(expected["legal_issues_count"]),
        "issue_count": expected.get("issue_count") is None or len(parsed.issues) == int(expected["issue_count"]),
        "retrieval_query_count": expected.get("retrieval_query_count") is None
        or len(parsed.retrieval_queries) == int(expected["retrieval_query_count"]),
        "min_retrieval_query_count": expected.get("min_retrieval_query_count") is None
        or len(parsed.retrieval_queries) >= int(expected["min_retrieval_query_count"]),
        "confidence": not expected.get("confidence") or parsed.confidence == expected["confidence"],
        "needs_clarification": expected.get("needs_clarification") is None
        or parsed.needs_clarification is bool(expected["needs_clarification"]),
        "original_query_preserved": expected.get("original_query_preserved") is not True
        or all(str(query).startswith(str(case.get("query") or "")) for query in parsed.retrieval_queries),
        "no_legal_conclusion": not any("800.000" in issue or "phạt tiền" in issue for issue in parsed.legal_issues),
    }
    if expected.get("should_bypass_situation_parser") is not None:
        checks["should_bypass_situation_parser"] = (
            parsed.query_type == "exact_citation_lookup" and not parsed.retrieval_queries
        ) is bool(expected["should_bypass_situation_parser"])
    return checks


def _summarize_groups(rows: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(str(row["group"]), []).append(row)
    return {
        group: {
            "total": len(group_rows),
            "passed": sum(1 for row in group_rows if row["passed"]),
            "failed": sum(1 for row in group_rows if not row["passed"]),
            "pass_rate": (sum(1 for row in group_rows if row["passed"]) / len(group_rows)) if group_rows else 0.0,
        }
        for group, group_rows in sorted(groups.items())
    }


def _summarize_checks(rows: list[dict[str, Any]]) -> dict[str, Any]:
    checks: dict[str, list[bool]] = {}
    for row in rows:
        for name, passed in row["checks"].items():
            checks.setdefault(name, []).append(bool(passed))
    return {
        name: {
            "total": len(values),
            "passed": sum(1 for value in values if value),
            "failed": sum(1 for value in values if not value),
            "pass_rate": (sum(1 for value in values if value) / len(values)) if values else 0.0,
        }
        for name, values in sorted(checks.items())
    }


def evaluate_cases(cases: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for case in cases:
        query = str(case.get("query") or "")
        parsed = parse_situation(query, query_date=str(case.get("query_date") or "2026-07-07"))
        checks = _check_expected(case, parsed)
        passed = all(checks.values())
        rows.append(
            {
                "id": case.get("id"),
                "group": case.get("group") or (case.get("expected") or {}).get("query_type") or "uncategorized",
                "query_sha256": _query_hash(query),
                "passed": passed,
                "checks": checks,
                "parsed": _sanitize_parsed(parsed),
            }
        )
    failures = [row for row in rows if not row["passed"]]
    pass_rates = [row["passed"] for row in rows]
    return {
        "total": len(rows),
        "passed": len(rows) - len(failures),
        "failed": len(failures),
        "pass_rate": (len(rows) - len(failures)) / len(rows) if rows else 0.0,
        "case_count_by_group": {group: data["total"] for group, data in _summarize_groups(rows).items()},
        "group_metrics": _summarize_groups(rows),
        "check_metrics": _summarize_checks(rows),
        "all_cases_passed": all(pass_rates) if rows else True,
        "rows": rows,
        "failures": failures,
    }


def write_report(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "parser_eval_summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_dir / "parser_eval_rows.jsonl").open("w", encoding="utf-8") as handle:
        for row in report["rows"]:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    (out_dir / "confusion_by_group.json").write_text(
        json.dumps(report["group_metrics"], ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Situation Parser Eval Summary",
        "",
        f"Total: {report['total']}",
        f"Passed: {report['passed']}",
        f"Failed: {report['failed']}",
        f"Pass rate: {report['pass_rate']:.3f}",
        "",
        "## Groups",
        "",
    ]
    for group, metrics in report["group_metrics"].items():
        lines.append(f"- `{group}`: {metrics['passed']}/{metrics['total']} ({metrics['pass_rate']:.3f})")
    lines.extend(["", "## Checks", ""])
    for name, metrics in report["check_metrics"].items():
        lines.append(f"- `{name}`: {metrics['passed']}/{metrics['total']} ({metrics['pass_rate']:.3f})")
    (out_dir / "parser_eval_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with (out_dir / "failures.jsonl").open("w", encoding="utf-8") as handle:
        for row in report["failures"]:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the rule-based Situation Parser fixture.")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-cases", type=int, default=0)
    parser.add_argument("--min-pass-rate", type=float, default=1.0)
    parser.add_argument("--ci", action="store_true", help="Return non-zero when any case fails.")
    args = parser.parse_args(argv)
    report = evaluate_cases(_load_cases(args.fixture))
    write_report(report, args.out_dir)
    print(f"Situation Parser: {report['passed']}/{report['total']} passed across {len(report['group_metrics'])} groups")
    gate_failed = report["total"] < args.min_cases or report["pass_rate"] < args.min_pass_rate or report["failed"] > 0
    return 1 if args.ci and gate_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
