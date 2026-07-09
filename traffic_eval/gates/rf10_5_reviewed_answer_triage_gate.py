"""RF10.5 reviewed 100-case answer triage gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping


CAMPAIGN = "RF10.5"
DEFAULT_RESULTS = Path("data/laws/eval/rf10_4a/answer_scale_100_reviewed/rf10_1_answer_benchmark_results.jsonl")
DEFAULT_REPORT = Path("data/laws/eval/rf10_4a/answer_scale_100_reviewed/rf10_4_scale_answer_benchmark_report.json")
DEFAULT_RF10_3_DELTA = Path("data/laws/eval/rf10_4a/answer_scale_100_reviewed/rf10_3_to_rf10_4_delta_cases.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_5/reviewed_answer_triage")
DECISION_COMPLETE = "rf10_5_reviewed_answer_triage_complete"
DECISION_BLOCKED = "rf10_5_reviewed_answer_triage_blocked"


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    rows = list(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows) + ("\n" if rows else ""), encoding="utf-8")


def _maybe_json(text: str) -> Any:
    try:
        return json.loads(str(text))
    except (TypeError, ValueError):
        return None


def _facts_are_metadata(facts: list[str]) -> bool:
    if not facts:
        return False
    for fact in facts:
        parsed = _maybe_json(fact)
        if not isinstance(parsed, Mapping):
            return False
        if not ({"effective_date", "status_hint", "effective_date_verified"} & set(parsed)):
            return False
    return True


def _classify_low(row: Mapping[str, Any]) -> str:
    expected = set(map(str, row.get("expected_citations") or []))
    retrieved = set(map(str, row.get("retrieved_citations") or []))
    cited = set(map(str, row.get("citations") or []))
    facts = [str(fact) for fact in row.get("expected_required_facts") or []]
    if _facts_are_metadata(facts):
        return "gold_metadata_fact_not_answer_requirement"
    if expected and not (expected & retrieved):
        return "retrieval_missing_expected_citation"
    if expected and not (expected & cited):
        return "answer_failed_to_cite_expected_support"
    if not row.get("citation_faithful"):
        return "citation_faithfulness_issue"
    return "answer_omitted_required_fact_or_metric_gap"


def _classify_regression(delta: Mapping[str, Any], rows_by_case: Mapping[str, Mapping[str, Any]]) -> str:
    row = rows_by_case.get(str(delta.get("case_id"))) or {}
    low_cause = _classify_low(row)
    if low_cause == "gold_metadata_fact_not_answer_requirement":
        return low_cause
    if float(delta.get("candidate_coverage") or 0.0) >= 0.5:
        return "minor_coverage_regression"
    return low_cause


def _triage_low_rows(rows: list[dict[str, Any]], *, low_threshold: float) -> list[dict[str, Any]]:
    triage = []
    for row in rows:
        coverage = float(row.get("required_fact_coverage") or 0.0)
        if coverage >= low_threshold:
            continue
        triage.append(
            {
                "case_id": row.get("case_id"),
                "query_group": row.get("query_group"),
                "query": row.get("query"),
                "coverage": coverage,
                "expected_citation_hit": row.get("expected_citation_hit"),
                "citation_faithful": row.get("citation_faithful"),
                "expected_citations": row.get("expected_citations") or [],
                "citations": row.get("citations") or [],
                "expected_required_facts": row.get("expected_required_facts") or [],
                "answer_excerpt": str(row.get("answer") or "")[:900],
                "triage_cause": _classify_low(row),
            }
        )
    return triage


def _triage_regressions(delta_rows: list[dict[str, Any]], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows_by_case = {str(row.get("case_id")): row for row in rows}
    output = []
    for delta in delta_rows:
        if float(delta.get("coverage_delta") or 0.0) >= 0:
            continue
        row = rows_by_case.get(str(delta.get("case_id"))) or {}
        output.append(
            {
                **delta,
                "triage_cause": _classify_regression(delta, rows_by_case),
                "query": row.get("query"),
                "answer_excerpt": str(row.get("answer") or "")[:900],
                "expected_required_facts": row.get("expected_required_facts") or [],
                "citations": row.get("citations") or [],
            }
        )
    return output


def _counts(rows: Iterable[Mapping[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        value = str(row.get(key) or "unknown")
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def _recommendations(low_rows: list[dict[str, Any]], regressions: list[dict[str, Any]]) -> list[str]:
    causes = _counts([*low_rows, *regressions], "triage_cause")
    recs = []
    if causes.get("gold_metadata_fact_not_answer_requirement"):
        recs.append("RF10.5a: replace metadata-only expected_required_facts with answer-level facts for affected validity/scenario-validity cases.")
    if causes.get("answer_omitted_required_fact_or_metric_gap"):
        recs.append("RF10.5b: inspect remaining answer omissions before changing planner v4; decide whether issue is gold phrasing or answer completeness.")
    if causes.get("minor_coverage_regression"):
        recs.append("Track minor RF10.3 regression cases, but do not change planner v4 unless the same cases fail after gold cleanup.")
    if causes.get("retrieval_missing_expected_citation") or causes.get("answer_failed_to_cite_expected_support"):
        recs.append("Validate expected citations and retrieval/citation alignment for affected cases before prompt changes.")
    return recs


def build_report(
    *,
    benchmark_report: Path,
    benchmark_results: Path,
    rf10_3_delta: Path,
    low_threshold: float,
) -> dict[str, Any]:
    missing = []
    for name, path in {"benchmark_report": benchmark_report, "benchmark_results": benchmark_results}.items():
        if not path.is_file():
            missing.append({"requirement": name, "path": str(path), "status": "missing"})
    if missing:
        return {"campaign": CAMPAIGN, "decision": DECISION_BLOCKED, "missing": missing}
    report = _load_json(benchmark_report)
    rows = _load_jsonl(benchmark_results)
    delta_rows = _load_jsonl(rf10_3_delta)
    low_rows = _triage_low_rows(rows, low_threshold=low_threshold)
    regressions = _triage_regressions(delta_rows, rows)
    return {
        "campaign": CAMPAIGN,
        "decision": DECISION_COMPLETE,
        "missing": [],
        "inputs": {
            "benchmark_report": str(benchmark_report),
            "benchmark_results": str(benchmark_results),
            "rf10_3_delta": str(rf10_3_delta),
            "low_threshold": low_threshold,
        },
        "benchmark_summary": report.get("candidate") or report.get("summary") or {},
        "low_coverage_count": len(low_rows),
        "regression_count": len(regressions),
        "low_coverage_by_cause": _counts(low_rows, "triage_cause"),
        "regression_by_cause": _counts(regressions, "triage_cause"),
        "recommendations": _recommendations(low_rows, regressions),
        "low_coverage_rows": low_rows,
        "regression_rows": regressions,
    }


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "rf10_5_reviewed_answer_triage_report.json", {k: v for k, v in report.items() if k not in {"low_coverage_rows", "regression_rows"}})
    _write_jsonl(out_dir / "low_coverage_triage.jsonl", report.get("low_coverage_rows") or [])
    _write_jsonl(out_dir / "regression_triage.jsonl", report.get("regression_rows") or [])
    summary = report.get("benchmark_summary") or {}
    lines = [
        "# RF10.5 Reviewed Answer Triage",
        "",
        f"Decision: `{report['decision']}`",
        f"Cases: `{summary.get('cases')}`",
        f"Coverage: `{summary.get('mean_required_fact_coverage')}`",
        f"Citation faithfulness: `{summary.get('citation_faithfulness_rate')}`",
        f"Low coverage cases: `{report.get('low_coverage_count')}`",
        f"RF10.3 regressions: `{report.get('regression_count')}`",
        "",
        "## Low Coverage Causes",
        "",
    ]
    for cause, count in (report.get("low_coverage_by_cause") or {}).items():
        lines.append(f"- `{cause}`: `{count}`")
    lines.extend(["", "## Regression Causes", ""])
    for cause, count in (report.get("regression_by_cause") or {}).items():
        lines.append(f"- `{cause}`: `{count}`")
    lines.extend(["", "## Recommendations", ""])
    for rec in report.get("recommendations") or []:
        lines.append(f"- {rec}")
    (out_dir / "rf10_5_reviewed_answer_triage_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark-report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--benchmark-results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--rf10-3-delta", type=Path, default=DEFAULT_RF10_3_DELTA)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--low-threshold", type=float, default=0.5)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(
        benchmark_report=args.benchmark_report,
        benchmark_results=args.benchmark_results,
        rf10_3_delta=args.rf10_3_delta,
        low_threshold=args.low_threshold,
    )
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "low_coverage_count": report.get("low_coverage_count"),
                "regression_count": report.get("regression_count"),
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
