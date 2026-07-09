"""RF10.4 scaled answer-generation benchmark gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping
from collections import Counter

from traffic_eval.gates.rf10_2_answer_completeness_gate import (
    DEFAULT_EVAL_CASES,
    _case_map,
    _load_json,
    _load_jsonl,
    _mean_fact_coverage,
    _write_json,
    _write_jsonl,
    low_coverage_rows,
    per_case_delta,
)


CAMPAIGN = "RF10.4"
DEFAULT_CANDIDATE_REPORT = Path("data/laws/eval/rf10_4/answer_scale_100/rf10_1_answer_benchmark_report.json")
DEFAULT_CANDIDATE_RESULTS = Path("data/laws/eval/rf10_4/answer_scale_100/rf10_1_answer_benchmark_results.jsonl")
DEFAULT_RF10_3_REPORT = Path("data/laws/eval/rf10_3/answer_planning/rf10_1_answer_benchmark_report.json")
DEFAULT_RF10_3_RESULTS = Path("data/laws/eval/rf10_3/answer_planning/rf10_1_answer_benchmark_results.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_4/answer_scale_100")
DEFAULT_REGRESSION_CASE_ID = "rag_answer_gold_set::rag_tt79_online_registration_no_vehicle_check"
DECISION_PASS = "rf10_4_scale_answer_benchmark_pass"
DECISION_FAIL = "rf10_4_scale_answer_benchmark_fail"
DECISION_BLOCKED = "rf10_4_scale_answer_benchmark_blocked"


def _write_missing(out_dir: Path, missing: Iterable[Mapping[str, Any]]) -> None:
    missing = list(missing)
    if missing:
        _write_json(out_dir / "missing_requirements.json", missing)
    else:
        path = out_dir / "missing_requirements.json"
        if path.exists():
            path.unlink()


def _summary_value(report: Mapping[str, Any], key: str, default: float = 0.0) -> float:
    return float(((report.get("summary") or {}).get(key)) or default)


def _by_case(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(row.get("case_id")): row for row in rows}


def _error_class(row: Mapping[str, Any]) -> str | None:
    error = row.get("error")
    if isinstance(error, Mapping):
        return str(error.get("class") or "unknown_error")
    if error:
        return str(error)
    return None


def build_report(
    *,
    candidate_report: Path,
    candidate_results: Path,
    rf10_3_report: Path | None,
    rf10_3_results: Path | None,
    eval_cases: Path | None,
    min_cases: int,
    min_coverage: float,
    min_citation_faithfulness: float,
    min_ok_rate: float,
    low_threshold: float,
    regression_case_id: str,
) -> dict[str, Any]:
    missing: list[dict[str, Any]] = []
    for name, path in {"candidate_report": candidate_report, "candidate_results": candidate_results}.items():
        if not path.is_file():
            missing.append({"requirement": name, "status": "missing", "path": str(path)})
    if missing:
        return {"campaign": CAMPAIGN, "decision": DECISION_BLOCKED, "missing": missing}

    candidate = _load_json(candidate_report)
    candidate_rows = _load_jsonl(candidate_results)
    error_counts = Counter(error for row in candidate_rows if (error := _error_class(row)))
    cases = _case_map(eval_cases)
    candidate_summary = candidate.get("summary") or {}
    actual_cases = int(candidate_summary.get("cases") or len(candidate_rows))
    coverage = _mean_fact_coverage(candidate_rows, cases)
    citation_faithfulness = _summary_value(candidate, "citation_faithfulness_rate")
    ok_rate = _summary_value(candidate, "ok_rate")
    expected_citation_hit = _summary_value(candidate, "expected_citation_hit_rate")
    if actual_cases < min_cases:
        missing.append(
            {
                "requirement": "min_cases",
                "status": "insufficient",
                "required": min_cases,
                "actual": actual_cases,
                "detail": "RF10.4 target is a 100-case answer-generation benchmark, but the current normalized eval set has fewer eligible answer-generation cases.",
            }
        )
    if error_counts.get("all_keys_exhausted"):
        missing.append(
            {
                "requirement": "provider_capacity",
                "status": "blocked",
                "error_class": "all_keys_exhausted",
                "actual": error_counts["all_keys_exhausted"],
                "detail": "Gemini runtime failed closed before all selected cases produced valid benchmark answers.",
            }
        )
    metric_failures = []
    if coverage < min_coverage:
        metric_failures.append({"metric": "mean_required_fact_coverage", "required": min_coverage, "actual": coverage})
    if citation_faithfulness < min_citation_faithfulness:
        metric_failures.append({"metric": "citation_faithfulness_rate", "required": min_citation_faithfulness, "actual": citation_faithfulness})
    if ok_rate < min_ok_rate:
        metric_failures.append({"metric": "ok_rate", "required": min_ok_rate, "actual": ok_rate})
    if missing:
        decision = DECISION_BLOCKED
    elif metric_failures:
        decision = DECISION_FAIL
    else:
        decision = DECISION_PASS

    rf10_3_rows: list[dict[str, Any]] = []
    rf10_3_delta: list[dict[str, Any]] = []
    regression_case: dict[str, Any] | None = None
    if rf10_3_results and rf10_3_results.is_file():
        rf10_3_rows = _load_jsonl(rf10_3_results)
        rf10_3_delta = per_case_delta(rf10_3_rows, candidate_rows, cases=cases)
        by_candidate = _by_case(candidate_rows)
        by_rf10_3 = _by_case(rf10_3_rows)
        regression_case = {
            "case_id": regression_case_id,
            "rf10_3": by_rf10_3.get(regression_case_id),
            "rf10_4": by_candidate.get(regression_case_id),
            "delta": next((row for row in rf10_3_delta if row["case_id"] == regression_case_id), None),
        }
    rf10_3_summary = _load_json(rf10_3_report).get("summary") if rf10_3_report and rf10_3_report.is_file() else None
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "missing": missing,
        "metric_failures": metric_failures,
        "thresholds": {
            "min_cases": min_cases,
            "min_coverage": min_coverage,
            "min_citation_faithfulness": min_citation_faithfulness,
            "min_ok_rate": min_ok_rate,
        },
        "candidate": {
            "report": str(candidate_report),
            "cases": actual_cases,
            "mean_required_fact_coverage": coverage,
            "reported_mean_required_fact_coverage": candidate_summary.get("mean_required_fact_coverage"),
            "citation_faithfulness_rate": citation_faithfulness,
            "expected_citation_hit_rate": expected_citation_hit,
            "ok_rate": ok_rate,
            "refusal_rate": candidate_summary.get("refusal_rate"),
            "latency_ms_avg": candidate_summary.get("latency_ms_avg"),
            "latency_ms_p95": candidate_summary.get("latency_ms_p95"),
            "total_tokens": candidate_summary.get("total_tokens"),
            "input_tokens": candidate_summary.get("input_tokens"),
            "output_tokens": candidate_summary.get("output_tokens"),
            "prompt_variant": (candidate.get("inputs") or {}).get("prompt_variant"),
            "context_chunks": (candidate.get("inputs") or {}).get("context_chunks"),
            "context_chars": (candidate.get("inputs") or {}).get("context_chars"),
            "selected_case_count": (candidate.get("inputs") or {}).get("selected_case_count"),
            "max_cases": (candidate.get("inputs") or {}).get("max_cases"),
            "error_counts": dict(sorted(error_counts.items())),
        },
        "rf10_3_reference": {
            "report": str(rf10_3_report) if rf10_3_report else None,
            "summary": rf10_3_summary,
            "intersecting_cases": len(rf10_3_delta),
            "improved_vs_rf10_3_count": sum(1 for row in rf10_3_delta if float(row["coverage_delta"]) > 0),
            "regressed_vs_rf10_3_count": sum(1 for row in rf10_3_delta if float(row["coverage_delta"]) < 0),
        },
        "regression_case": regression_case,
        "candidate_low_coverage": low_coverage_rows(candidate_rows, threshold=low_threshold, cases=cases),
        "rf10_3_delta": rf10_3_delta,
    }


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    bulky = {"candidate_low_coverage", "rf10_3_delta"}
    _write_json(out_dir / "rf10_4_scale_answer_benchmark_report.json", {k: v for k, v in report.items() if k not in bulky})
    _write_jsonl(out_dir / "low_coverage_cases_candidate.jsonl", report.get("candidate_low_coverage") or [])
    _write_jsonl(out_dir / "rf10_3_to_rf10_4_delta_cases.jsonl", report.get("rf10_3_delta") or [])
    _write_missing(out_dir, report.get("missing") or [])
    candidate = report.get("candidate") or {}
    lines = [
        "# RF10.4 Scale Answer Benchmark",
        "",
        f"Decision: `{report['decision']}`",
        f"Cases: `{candidate.get('cases')}`",
        f"Prompt variant: `{candidate.get('prompt_variant')}`",
        "",
        "## Metrics",
        "",
        f"- OK rate: `{float(candidate.get('ok_rate') or 0.0):.3f}`",
        f"- Citation faithfulness: `{float(candidate.get('citation_faithfulness_rate') or 0.0):.3f}`",
        f"- Expected citation hit: `{float(candidate.get('expected_citation_hit_rate') or 0.0):.3f}`",
        f"- Required fact coverage: `{float(candidate.get('mean_required_fact_coverage') or 0.0):.3f}`",
        f"- Avg latency ms: `{float(candidate.get('latency_ms_avg') or 0.0):.1f}`",
        f"- P95 latency ms: `{float(candidate.get('latency_ms_p95') or 0.0):.1f}`",
        f"- Total tokens: `{candidate.get('total_tokens')}`",
    ]
    if report.get("missing"):
        lines.extend(["", "## Missing Requirements", ""])
        for item in report.get("missing") or []:
            lines.append(f"- `{item.get('requirement')}`: {item.get('status')} ({item.get('actual')}/{item.get('required')})")
    (out_dir / "rf10_4_scale_answer_benchmark_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-report", type=Path, default=DEFAULT_CANDIDATE_REPORT)
    parser.add_argument("--candidate-results", type=Path, default=DEFAULT_CANDIDATE_RESULTS)
    parser.add_argument("--rf10-3-report", type=Path, default=DEFAULT_RF10_3_REPORT)
    parser.add_argument("--rf10-3-results", type=Path, default=DEFAULT_RF10_3_RESULTS)
    parser.add_argument("--eval-cases", type=Path, default=DEFAULT_EVAL_CASES)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-cases", type=int, default=100)
    parser.add_argument("--min-coverage", type=float, default=0.90)
    parser.add_argument("--min-citation-faithfulness", type=float, default=0.97)
    parser.add_argument("--min-ok-rate", type=float, default=0.90)
    parser.add_argument("--low-threshold", type=float, default=0.5)
    parser.add_argument("--regression-case-id", default=DEFAULT_REGRESSION_CASE_ID)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(
        candidate_report=args.candidate_report,
        candidate_results=args.candidate_results,
        rf10_3_report=args.rf10_3_report,
        rf10_3_results=args.rf10_3_results,
        eval_cases=args.eval_cases,
        min_cases=args.min_cases,
        min_coverage=args.min_coverage,
        min_citation_faithfulness=args.min_citation_faithfulness,
        min_ok_rate=args.min_ok_rate,
        low_threshold=args.low_threshold,
        regression_case_id=args.regression_case_id,
    )
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "cases": (report.get("candidate") or {}).get("cases"),
                "coverage": (report.get("candidate") or {}).get("mean_required_fact_coverage"),
                "citation_faithfulness": (report.get("candidate") or {}).get("citation_faithfulness_rate"),
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] != DECISION_PASS else 0


if __name__ == "__main__":
    raise SystemExit(main())
