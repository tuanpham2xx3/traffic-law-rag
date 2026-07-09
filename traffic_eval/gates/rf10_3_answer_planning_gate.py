"""RF10.3 fact-slot answer-planning gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf10_2_answer_completeness_gate import (
    DEFAULT_BASELINE_REPORT,
    DEFAULT_BASELINE_RESULTS,
    DEFAULT_EVAL_CASES,
    _write_json,
    _write_jsonl,
    build_report as _build_completeness_report,
)


CAMPAIGN = "RF10.3"
DEFAULT_CANDIDATE_REPORT = Path("data/laws/eval/rf10_3/answer_planning/rf10_1_answer_benchmark_report.json")
DEFAULT_CANDIDATE_RESULTS = Path("data/laws/eval/rf10_3/answer_planning/rf10_1_answer_benchmark_results.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10_3/answer_planning")
DECISION_IMPROVED = "rf10_3_answer_planning_improved"
DECISION_NO_IMPROVEMENT = "rf10_3_answer_planning_no_improvement"
DECISION_BLOCKED = "rf10_3_answer_planning_blocked"


def _rename_decision(decision: str) -> str:
    if decision.endswith("_blocked"):
        return DECISION_BLOCKED
    if decision.endswith("_improved"):
        return DECISION_IMPROVED
    return DECISION_NO_IMPROVEMENT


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
    report = _build_completeness_report(
        baseline_report=baseline_report,
        baseline_results=baseline_results,
        candidate_report=candidate_report,
        candidate_results=candidate_results,
        eval_cases=eval_cases,
        low_threshold=low_threshold,
        min_coverage_delta=min_coverage_delta,
    )
    report["campaign"] = CAMPAIGN
    report["decision"] = _rename_decision(str(report.get("decision") or ""))
    return report


def write_artifacts(out_dir: Path, report: Mapping[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    bulky = {"baseline_low_coverage", "candidate_low_coverage", "per_case_delta"}
    _write_json(out_dir / "rf10_3_answer_planning_report.json", {k: v for k, v in report.items() if k not in bulky})
    _write_jsonl(out_dir / "low_coverage_cases_baseline.jsonl", report.get("baseline_low_coverage") or [])
    _write_jsonl(out_dir / "low_coverage_cases_candidate.jsonl", report.get("candidate_low_coverage") or [])
    _write_jsonl(out_dir / "coverage_delta_cases.jsonl", report.get("per_case_delta") or [])
    lines = [
        "# RF10.3 Answer Planning Gate",
        "",
        f"Decision: `{report['decision']}`",
        f"Coverage delta: `{float(report.get('coverage_delta') or 0.0):.3f}`",
        f"Improved cases: `{report.get('improved_case_count')}`",
        f"Regressed cases: `{report.get('regressed_case_count')}`",
        "",
        "## Candidate",
        "",
        f"- Prompt variant: `{(report.get('candidate') or {}).get('prompt_variant')}`",
        f"- Required fact coverage: `{(report.get('candidate') or {}).get('mean_required_fact_coverage')}`",
        f"- Citation faithfulness: `{(report.get('candidate') or {}).get('citation_faithfulness_rate')}`",
    ]
    (out_dir / "rf10_3_answer_planning_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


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
    print(
        json.dumps(
            {"decision": report["decision"], "coverage_delta": report.get("coverage_delta"), "out_dir": str(args.out_dir)},
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] in {DECISION_BLOCKED, DECISION_NO_IMPROVEMENT} else 0


if __name__ == "__main__":
    raise SystemExit(main())
