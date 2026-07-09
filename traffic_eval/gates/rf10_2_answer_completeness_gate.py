"""RF10.2 answer completeness triage and comparison gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping


CAMPAIGN = "RF10.2"
DEFAULT_BASELINE_REPORT = Path("data/laws/eval/rf10_1/answer_benchmark/rf10_1_answer_benchmark_report.json")
DEFAULT_BASELINE_RESULTS = Path("data/laws/eval/rf10_1/answer_benchmark/rf10_1_answer_benchmark_results.jsonl")
DEFAULT_CANDIDATE_REPORT = Path("data/laws/eval/rf10_2/answer_completeness/rf10_1_answer_benchmark_report.json")
DEFAULT_CANDIDATE_RESULTS = Path("data/laws/eval/rf10_2/answer_completeness/rf10_1_answer_benchmark_results.jsonl")
DEFAULT_EVAL_CASES = Path("data/laws/eval/rf10/eval_set/eval_cases_normalized.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_2/answer_completeness")
DECISION_IMPROVED = "rf10_2_answer_completeness_improved"
DECISION_NO_IMPROVEMENT = "rf10_2_answer_completeness_no_improvement"
DECISION_BLOCKED = "rf10_2_answer_completeness_blocked"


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


def _by_case(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(row["case_id"]): row for row in rows}


def _case_map(path: Path | None) -> dict[str, dict[str, Any]]:
    if not path or not path.is_file():
        return {}
    return {str(row["case_id"]): row for row in json.loads(path.read_text(encoding="utf-8"))}


def _fact_coverage(row: Mapping[str, Any], cases: Mapping[str, Mapping[str, Any]]) -> float:
    facts = row.get("expected_required_facts")
    if facts is None:
        facts = (cases.get(str(row.get("case_id"))) or {}).get("expected_required_facts") or []
    if not facts:
        return float(row.get("required_fact_coverage") or 0.0)
    from traffic_rag.eval_ablation.answer_benchmark import _fact_covered

    answer = str(row.get("answer") or "")
    return sum(1 for fact in facts if _fact_covered(answer, str(fact))) / len(facts)


def _mean_fact_coverage(rows: list[dict[str, Any]], cases: Mapping[str, Mapping[str, Any]]) -> float:
    if not rows:
        return 0.0
    return sum(_fact_coverage(row, cases) for row in rows) / len(rows)


def low_coverage_rows(rows: list[dict[str, Any]], *, threshold: float, cases: Mapping[str, Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    output = []
    cases = cases or {}
    for row in rows:
        coverage = _fact_coverage(row, cases)
        if coverage >= threshold:
            continue
        expected = set(map(str, row.get("expected_citations") or []))
        retrieved = set(map(str, row.get("retrieved_citations") or []))
        cited = set(map(str, row.get("citations") or []))
        if not expected & retrieved:
            suspected = "retrieval_missing_expected_citation"
        elif not expected & cited:
            suspected = "prompt_failed_to_cite_expected_support"
        else:
            suspected = "answer_omitted_required_fact"
        output.append(
            {
                "case_id": row.get("case_id"),
                "query_group": row.get("query_group"),
                "query": row.get("query"),
                "required_fact_coverage": coverage,
                "expected_citation_hit": row.get("expected_citation_hit"),
                "citation_faithful": row.get("citation_faithful"),
                "expected_citations": row.get("expected_citations") or [],
                "citations": row.get("citations") or [],
                "suspected_cause": suspected,
            }
        )
    return output


def per_case_delta(
    baseline_rows: list[dict[str, Any]],
    candidate_rows: list[dict[str, Any]],
    *,
    cases: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    baseline = _by_case(baseline_rows)
    candidate = _by_case(candidate_rows)
    cases = cases or {}
    rows = []
    for case_id in sorted(set(baseline) & set(candidate)):
        b = baseline[case_id]
        c = candidate[case_id]
        baseline_coverage = _fact_coverage(b, cases)
        candidate_coverage = _fact_coverage(c, cases)
        rows.append(
            {
                "case_id": case_id,
                "query_group": c.get("query_group") or b.get("query_group"),
                "baseline_coverage": baseline_coverage,
                "candidate_coverage": candidate_coverage,
                "coverage_delta": candidate_coverage - baseline_coverage,
                "baseline_expected_citation_hit": b.get("expected_citation_hit"),
                "candidate_expected_citation_hit": c.get("expected_citation_hit"),
                "baseline_citation_faithful": b.get("citation_faithful"),
                "candidate_citation_faithful": c.get("citation_faithful"),
            }
        )
    return rows


def build_report(
    *,
    baseline_report: Path,
    baseline_results: Path,
    candidate_report: Path,
    candidate_results: Path,
    eval_cases: Path | None,
    low_threshold: float,
    min_coverage_delta: float,
) -> dict[str, Any]:
    missing = []
    for name, path in {
        "baseline_report": baseline_report,
        "baseline_results": baseline_results,
        "candidate_report": candidate_report,
        "candidate_results": candidate_results,
    }.items():
        if not path.is_file():
            missing.append({"requirement": name, "status": "missing", "path": str(path)})
    if missing:
        return {"campaign": CAMPAIGN, "decision": DECISION_BLOCKED, "missing": missing}
    base_report = _load_json(baseline_report)
    cand_report = _load_json(candidate_report)
    base_rows = _load_jsonl(baseline_results)
    cand_rows = _load_jsonl(candidate_results)
    cases = _case_map(eval_cases)
    base_summary = base_report.get("summary") or {}
    cand_summary = cand_report.get("summary") or {}
    baseline_coverage = _mean_fact_coverage(base_rows, cases)
    candidate_coverage = _mean_fact_coverage(cand_rows, cases)
    coverage_delta = candidate_coverage - baseline_coverage
    faithfulness_ok = float(cand_summary.get("citation_faithfulness_rate") or 0.0) >= 0.95
    ok_rate_ok = float(cand_summary.get("ok_rate") or 0.0) >= 0.90
    decision = DECISION_IMPROVED if coverage_delta >= min_coverage_delta and faithfulness_ok and ok_rate_ok else DECISION_NO_IMPROVEMENT
    deltas = per_case_delta(base_rows, cand_rows, cases=cases)
    improved = [row for row in deltas if float(row["coverage_delta"]) > 0]
    regressed = [row for row in deltas if float(row["coverage_delta"]) < 0]
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "missing": [],
        "baseline": {
            "report": str(baseline_report),
            "cases": base_summary.get("cases"),
            "mean_required_fact_coverage": baseline_coverage,
            "reported_mean_required_fact_coverage": base_summary.get("mean_required_fact_coverage"),
            "citation_faithfulness_rate": base_summary.get("citation_faithfulness_rate"),
            "expected_citation_hit_rate": base_summary.get("expected_citation_hit_rate"),
            "total_tokens": base_summary.get("total_tokens"),
        },
        "candidate": {
            "report": str(candidate_report),
            "cases": cand_summary.get("cases"),
            "mean_required_fact_coverage": candidate_coverage,
            "reported_mean_required_fact_coverage": cand_summary.get("mean_required_fact_coverage"),
            "citation_faithfulness_rate": cand_summary.get("citation_faithfulness_rate"),
            "expected_citation_hit_rate": cand_summary.get("expected_citation_hit_rate"),
            "total_tokens": cand_summary.get("total_tokens"),
            "prompt_variant": (cand_report.get("inputs") or {}).get("prompt_variant"),
            "context_chunks": (cand_report.get("inputs") or {}).get("context_chunks"),
            "context_chars": (cand_report.get("inputs") or {}).get("context_chars"),
        },
        "coverage_delta": coverage_delta,
        "improved_case_count": len(improved),
        "regressed_case_count": len(regressed),
        "baseline_low_coverage": low_coverage_rows(base_rows, threshold=low_threshold, cases=cases),
        "candidate_low_coverage": low_coverage_rows(cand_rows, threshold=low_threshold, cases=cases),
        "per_case_delta": deltas,
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "rf10_2_answer_completeness_report.json", {k: v for k, v in report.items() if k not in {"baseline_low_coverage", "candidate_low_coverage", "per_case_delta"}})
    _write_jsonl(out_dir / "low_coverage_cases_baseline.jsonl", report.get("baseline_low_coverage") or [])
    _write_jsonl(out_dir / "low_coverage_cases_candidate.jsonl", report.get("candidate_low_coverage") or [])
    _write_jsonl(out_dir / "coverage_delta_cases.jsonl", report.get("per_case_delta") or [])
    lines = [
        "# RF10.2 Answer Completeness Triage",
        "",
        f"Decision: `{report['decision']}`",
        f"Coverage delta: `{report.get('coverage_delta', 0.0):.3f}`",
        f"Improved cases: `{report.get('improved_case_count')}`",
        f"Regressed cases: `{report.get('regressed_case_count')}`",
        "",
        "## Baseline",
        "",
        f"- Required fact coverage: `{(report.get('baseline') or {}).get('mean_required_fact_coverage')}`",
        f"- Citation faithfulness: `{(report.get('baseline') or {}).get('citation_faithfulness_rate')}`",
        "",
        "## Candidate",
        "",
        f"- Prompt variant: `{(report.get('candidate') or {}).get('prompt_variant')}`",
        f"- Context chunks: `{(report.get('candidate') or {}).get('context_chunks')}`",
        f"- Required fact coverage: `{(report.get('candidate') or {}).get('mean_required_fact_coverage')}`",
        f"- Citation faithfulness: `{(report.get('candidate') or {}).get('citation_faithfulness_rate')}`",
    ]
    (out_dir / "rf10_2_answer_completeness_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-report", type=Path, default=DEFAULT_BASELINE_REPORT)
    parser.add_argument("--baseline-results", type=Path, default=DEFAULT_BASELINE_RESULTS)
    parser.add_argument("--candidate-report", type=Path, default=DEFAULT_CANDIDATE_REPORT)
    parser.add_argument("--candidate-results", type=Path, default=DEFAULT_CANDIDATE_RESULTS)
    parser.add_argument("--eval-cases", type=Path, default=DEFAULT_EVAL_CASES)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--low-threshold", type=float, default=0.5)
    parser.add_argument("--min-coverage-delta", type=float, default=0.05)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(
        baseline_report=args.baseline_report,
        baseline_results=args.baseline_results,
        candidate_report=args.candidate_report,
        candidate_results=args.candidate_results,
        eval_cases=args.eval_cases,
        low_threshold=args.low_threshold,
        min_coverage_delta=args.min_coverage_delta,
    )
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "coverage_delta": report.get("coverage_delta"), "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] in {DECISION_BLOCKED, DECISION_NO_IMPROVEMENT} else 0


if __name__ == "__main__":
    raise SystemExit(main())
