"""Apply owner-approved RF10.5a metadata-gold cleanup review rows."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Mapping


DEFAULT_REVIEW_CSV = Path("data/laws/eval/rf10_5a/metadata_gold_cleanup_review/rf10_5a_metadata_gold_cleanup_review.csv")
DEFAULT_REVIEWED_CASES = Path("data/laws/eval/rf10_4a/eval_set_reviewed/eval_cases_reviewed.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_5a/eval_set_reviewed_cleaned")
DECISION_APPLIED = "rf10_5a_metadata_gold_cleanup_applied"
DECISION_BLOCKED = "rf10_5a_metadata_gold_cleanup_blocked"
APPROVED_STATUSES = {"accept", "accepted", "approve", "approved"}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _load_review_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _status(row: Mapping[str, str]) -> str:
    return str(row.get("review_status") or "").strip().casefold()


def _split_facts(text: str) -> list[str]:
    return [fact.strip() for fact in str(text or "").split("|") if fact.strip()]


def _approved_facts(row: Mapping[str, str]) -> list[str]:
    status = _status(row)
    if status in APPROVED_STATUSES:
        return _split_facts(str(row.get("proposed_required_facts") or ""))
    if status == "edit":
        return _split_facts(str(row.get("owner_note") or ""))
    return []


def _apply_facts(case: dict[str, Any], facts: list[str]) -> None:
    case["expected_required_facts"] = facts
    issues = case.get("expected_issues")
    if isinstance(issues, list) and len(issues) == 1:
        issues[0]["required_facts"] = facts
    note = "RF10.5a metadata-gold cleanup applied from owner-approved CSV."
    case["notes"] = f"{case.get('notes')}\n{note}".strip()


def build_report(*, reviewed_cases_path: Path, review_csv: Path) -> dict[str, Any]:
    missing = []
    for name, path in {"reviewed_cases": reviewed_cases_path, "review_csv": review_csv}.items():
        if not path.is_file():
            missing.append({"requirement": name, "status": "missing", "path": str(path)})
    if missing:
        return {"campaign": "RF10.5a", "decision": DECISION_BLOCKED, "missing": missing}

    cases = _load_json(reviewed_cases_path)
    rows = _load_review_rows(review_csv)
    cases_by_id = {str(case["case_id"]): case for case in cases}
    changes: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for row in rows:
        case_id = str(row.get("case_id") or "")
        facts = _approved_facts(row)
        if not facts:
            skipped.append({"case_id": case_id, "status": _status(row), "reason": "not_approved_or_empty_facts"})
            continue
        case = cases_by_id.get(case_id)
        if not case:
            skipped.append({"case_id": case_id, "status": _status(row), "reason": "case_not_found"})
            continue
        original = list(case.get("expected_required_facts") or [])
        _apply_facts(case, facts)
        changes.append({"case_id": case_id, "status": _status(row), "original_facts": original, "cleaned_facts": facts})

    missing_after = []
    if not changes:
        missing_after.append({"requirement": "approved_cleanup_rows", "status": "missing", "actual": 0})
    decision = DECISION_BLOCKED if missing_after else DECISION_APPLIED
    return {
        "campaign": "RF10.5a",
        "decision": decision,
        "inputs": {"reviewed_cases": str(reviewed_cases_path), "review_csv": str(review_csv)},
        "review_rows": len(rows),
        "changed_cases": len(changes),
        "skipped_rows": skipped,
        "changes": changes,
        "missing": missing_after,
        "cleaned_cases": cases,
    }


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "eval_cases_reviewed_cleaned.json", report.get("cleaned_cases") or [])
    _write_json(out_dir / "metadata_gold_cleanup_apply_report.json", {k: v for k, v in report.items() if k != "cleaned_cases"})
    _write_json(out_dir / "missing_requirements.json", report.get("missing") or [])
    lines = [
        "# RF10.5a Metadata Gold Cleanup Apply",
        "",
        f"Decision: `{report['decision']}`",
        f"Review rows: `{report.get('review_rows', 0)}`",
        f"Changed cases: `{report.get('changed_cases', 0)}`",
        "",
        "## Changed Cases",
        "",
    ]
    for change in report.get("changes") or []:
        lines.append(f"- `{change['case_id']}`: `{len(change.get('cleaned_facts') or [])}` facts")
    (out_dir / "metadata_gold_cleanup_apply_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed-cases", type=Path, default=DEFAULT_REVIEWED_CASES)
    parser.add_argument("--review-csv", type=Path, default=DEFAULT_REVIEW_CSV)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(reviewed_cases_path=args.reviewed_cases, review_csv=args.review_csv)
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "changed_cases": report.get("changed_cases", 0),
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] != DECISION_APPLIED else 0


if __name__ == "__main__":
    raise SystemExit(main())
