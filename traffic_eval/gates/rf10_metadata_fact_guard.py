"""RF10 guard against metadata-only required facts in answer-generation gold."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.eval_ablation.schemas import CAMPAIGN


DEFAULT_EVAL_CASES = Path("data/laws/eval/rf10_5a/eval_set_reviewed_cleaned/eval_cases_reviewed_cleaned.json")
DEFAULT_ANSWER_RESULTS = Path("data/laws/eval/rf10_5a/answer_scale_100_cleaned/rf10_1_answer_benchmark_results.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_6/metadata_fact_guard")
DECISION_PASS = "rf10_metadata_fact_guard_pass"
DECISION_BLOCKED = "rf10_metadata_fact_guard_blocked"
METADATA_KEYS = {"effective_date", "status_hint", "effective_date_verified"}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _parse_json_mapping(text: Any) -> Mapping[str, Any] | None:
    try:
        parsed = json.loads(str(text))
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, Mapping) else None


def _metadata_only_fact(text: Any) -> bool:
    parsed = _parse_json_mapping(text)
    if not parsed:
        return False
    keys = set(map(str, parsed))
    return bool(keys & METADATA_KEYS) and keys <= (METADATA_KEYS | {"status", "validity_status"})


def _fact_locations(case: Mapping[str, Any]) -> Iterable[tuple[str, str]]:
    for index, fact in enumerate(case.get("expected_required_facts") or [], start=1):
        yield f"expected_required_facts[{index}]", str(fact)
    for issue_index, issue in enumerate(case.get("expected_issues") or [], start=1):
        if not isinstance(issue, Mapping):
            continue
        for fact_index, fact in enumerate(issue.get("required_facts") or [], start=1):
            yield f"expected_issues[{issue_index}].required_facts[{fact_index}]", str(fact)


def build_report(eval_cases: Path, *, answer_results: Path | None = None) -> dict[str, Any]:
    if not eval_cases.is_file():
        return {
            "campaign": CAMPAIGN,
            "gate": "rf10_metadata_fact_guard",
            "decision": DECISION_BLOCKED,
            "missing": [{"requirement": "eval_cases", "status": "missing", "path": str(eval_cases)}],
        }
    cases = _load_json(eval_cases)
    scoped_case_ids = None
    if answer_results:
        if not answer_results.is_file():
            return {
                "campaign": CAMPAIGN,
                "gate": "rf10_metadata_fact_guard",
                "decision": DECISION_BLOCKED,
                "missing": [{"requirement": "answer_results", "status": "missing", "path": str(answer_results)}],
            }
        scoped_case_ids = {str(row.get("case_id")) for row in _load_jsonl(answer_results)}
    violations: list[dict[str, Any]] = []
    for case in cases:
        if not isinstance(case, Mapping):
            continue
        if scoped_case_ids is not None and str(case.get("case_id")) not in scoped_case_ids:
            continue
        for location, fact in _fact_locations(case):
            if _metadata_only_fact(fact):
                violations.append(
                    {
                        "case_id": case.get("case_id"),
                        "query_group": case.get("query_group"),
                        "location": location,
                        "fact": fact,
                    }
                )
    decision = DECISION_BLOCKED if violations else DECISION_PASS
    return {
        "campaign": CAMPAIGN,
        "gate": "rf10_metadata_fact_guard",
        "decision": decision,
        "eval_cases": str(eval_cases),
        "answer_results_scope": str(answer_results) if answer_results else None,
        "case_count": len(cases) if isinstance(cases, list) else None,
        "scoped_case_count": len(scoped_case_ids) if scoped_case_ids is not None else None,
        "violation_count": len(violations),
        "violations": violations,
        "missing": [{"requirement": "metadata_only_required_facts", "status": "present", "actual": len(violations)}] if violations else [],
    }


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "rf10_metadata_fact_guard_report.json", report)
    _write_json(out_dir / "missing_requirements.json", report.get("missing") or [])
    lines = [
        "# RF10 Metadata Fact Guard",
        "",
        f"Decision: `{report['decision']}`",
        f"Eval cases: `{report.get('eval_cases')}`",
        f"Case count: `{report.get('case_count')}`",
        f"Violation count: `{report.get('violation_count')}`",
        "",
        "## Violations",
        "",
    ]
    if report.get("violations"):
        for row in report.get("violations") or []:
            lines.append(f"- `{row.get('case_id')}` `{row.get('location')}`")
    else:
        lines.append("- None.")
    (out_dir / "rf10_metadata_fact_guard_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-cases", type=Path, default=DEFAULT_EVAL_CASES)
    parser.add_argument("--answer-results", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(args.eval_cases, answer_results=args.answer_results)
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "case_count": report.get("case_count"),
                "violation_count": report.get("violation_count"),
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] != DECISION_PASS else 0


if __name__ == "__main__":
    raise SystemExit(main())
