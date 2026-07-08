"""RF2 owner-review gate.

This gate is intentionally fail-closed. It only passes when enough RF2 cases
are frozen and have source, legal-owner, and devil-advocate approval evidence.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml

from traffic_eval.gold_v2.core import load_cases, review_log_issues


CAMPAIGN = "rf2_owner_review_gate"
DEFAULT_GOLD_PATHS = [Path("evals/gold/rf2/framework-scenario-answer-real-corpus-gold-v1.yaml")]
DEFAULT_REVIEW_LOG = Path("evals/gold/reviews/rf2/reviews.yaml")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf2/owner_review")
PASS_DECISION = "rf2_owner_review_pass"
BLOCK_DECISION = "rf2_owner_review_blocked"


def _load_review_log(path: Path | None) -> dict[str, Any]:
    if path is None or not path.is_file():
        return {"reviews": []}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if "records" in raw and "reviews" not in raw:
        raw = {"reviews": raw.get("records") or []}
    return raw


def _add_issue(issues: list[dict[str, Any]], case_id: str, code: str, message: str) -> None:
    issues.append({"case_id": case_id, "code": code, "severity": "critical", "message": message})


def _review_status_issues(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for case in cases:
        case_id = str(case.get("id") or "<missing>")
        review = case.get("review") or {}
        if review.get("devil_advocate_status") != "passed":
            _add_issue(issues, case_id, "adversarial_not_passed", "devil advocate review not passed")
        if review.get("source_check_status") != "passed":
            _add_issue(issues, case_id, "source_not_passed", "source check not passed")
        if review.get("human_approval") != "approved" or not review.get("reviewer"):
            _add_issue(issues, case_id, "human_not_approved", "human approval is required")
        if case.get("answerable") and not case.get("answer_units"):
            _add_issue(issues, case_id, "answer_units_not_reviewable", "answerable frozen case has no answer_units")
        if case.get("answerable") and not case.get("issue_expected_citations"):
            _add_issue(
                issues,
                case_id,
                "issue_citations_not_reviewable",
                "answerable frozen case has no issue_expected_citations",
            )
    return issues


def evaluate_owner_review(
    *,
    gold_paths: Iterable[Path],
    review_log_path: Path | None = DEFAULT_REVIEW_LOG,
    min_frozen_cases: int = 50,
) -> dict[str, Any]:
    gold_paths = list(gold_paths)
    cases = load_cases(gold_paths)
    frozen_cases = [case for case in cases if case.get("status") == "frozen"]
    review_log = _load_review_log(review_log_path)
    status_issues = _review_status_issues(frozen_cases)
    evidence_issues = [issue.to_dict() for issue in review_log_issues(frozen_cases, review_log)]
    issues = status_issues + evidence_issues
    issue_counts = Counter(issue["code"] for issue in issues)
    checks = {
        "gold_paths_exist": all(path.is_file() for path in gold_paths),
        "review_log_exists": bool(review_log_path and review_log_path.is_file()),
        "frozen_case_count_min": len(frozen_cases) >= min_frozen_cases,
        "frozen_cases_review_status_passed": not status_issues,
        "review_evidence_exists": not [issue for issue in evidence_issues if issue["code"] == "missing_review_evidence"],
        "separation_of_duties_zero": not [issue for issue in evidence_issues if issue["code"] == "separation_of_duties"],
        "reviewed_answer_unit_coverage": all(case.get("answer_units") for case in frozen_cases if case.get("answerable")),
        "reviewed_issue_citation_coverage": all(
            case.get("issue_expected_citations") for case in frozen_cases if case.get("answerable")
        ),
    }
    decision = PASS_DECISION if all(checks.values()) else BLOCK_DECISION
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "checks": checks,
        "metrics": {
            "gold_cases": len(cases),
            "frozen_cases": len(frozen_cases),
            "min_frozen_cases": min_frozen_cases,
            "review_issue_count": len(issues),
            "review_issue_counts": dict(sorted(issue_counts.items())),
        },
        "config": {
            "gold": [str(path) for path in gold_paths],
            "review_log": str(review_log_path) if review_log_path else None,
            "min_frozen_cases": min_frozen_cases,
        },
        "issues": issues,
        "rows": [
            {
                "case_id": case.get("id"),
                "status": case.get("status"),
                "taxonomy_group": case.get("taxonomy_group"),
                "review": case.get("review") or {},
            }
            for case in frozen_cases
        ],
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    public_report = {key: value for key, value in report.items() if key not in {"issues", "rows"}}
    _write_json(out_dir / "report.json", public_report)
    _write_json(out_dir / "metrics.json", report["metrics"])
    _write_jsonl(out_dir / "review_failures.jsonl", report["issues"])
    _write_jsonl(out_dir / "frozen_rows.jsonl", report["rows"])
    lines = [
        "# RF2 Owner Review Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(
        [
            "",
            "## Metrics",
            "",
            f"- `gold_cases`: `{report['metrics']['gold_cases']}`",
            f"- `frozen_cases`: `{report['metrics']['frozen_cases']}`",
            f"- `review_issue_count`: `{report['metrics']['review_issue_count']}`",
        ]
    )
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(
        "\n".join(
            [
                "# RF2 Owner Review Decision",
                "",
                f"Decision: `{report['decision']}`",
                "",
                "This gate must remain blocked until enough frozen cases have independent source, legal, and adversarial review.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--review-log", type=Path, default=DEFAULT_REVIEW_LOG)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-frozen-cases", type=int, default=50)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_owner_review(
        gold_paths=args.gold,
        review_log_path=args.review_log,
        min_frozen_cases=args.min_frozen_cases,
    )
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
    return 1 if args.ci and report["decision"] == BLOCK_DECISION else 0


if __name__ == "__main__":
    raise SystemExit(main())
