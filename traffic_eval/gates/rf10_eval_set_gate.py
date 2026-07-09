"""RF10 eval-set normalization and freeze gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.schemas import (
    CAMPAIGN,
    DEFAULT_EVAL_SOURCES,
    RETRIEVAL_ONLY_MODE,
    normalize_sources,
    summarize_cases,
)


DEFAULT_OUT_DIR = Path("data/laws/eval/rf10/eval_set")
DECISION_FINAL_READY = "rf10_eval_set_final_ready"
DECISION_NEEDS_GOLD_REVIEW = "rf10_eval_set_needs_gold_review"
DECISION_BLOCKED = "rf10_eval_set_blocked"


def build_report(paths: list[Path], *, min_final_cases: int) -> dict[str, Any]:
    raw_rows, normalized, source_reports = normalize_sources(paths)
    summary = summarize_cases(normalized, min_final_cases=min_final_cases)
    errors = [row for row in source_reports if row.get("error")]
    missing_sources = [row for row in source_reports if not row.get("exists")]
    min_supported_gold = max(1, min_final_cases // 2)
    if not normalized:
        decision = DECISION_BLOCKED
    elif summary["final_benchmark_ready"]:
        decision = DECISION_FINAL_READY
    else:
        decision = DECISION_NEEDS_GOLD_REVIEW
    checks = {
        "sources_loaded": bool(normalized),
        "no_source_parse_errors": not errors,
        "case_count_gte_min_final": summary["case_count"] >= min_final_cases,
        "no_duplicate_case_id": not summary["duplicate_case_ids"],
        "query_groups_covered_for_final": not summary["missing_query_groups_for_final"],
        "citation_gold_gte_min_threshold": summary["cases_with_expected_citations"] >= min_supported_gold,
        "required_fact_gold_gte_min_threshold": summary["cases_with_required_facts"] >= min_supported_gold,
        "eval_set_frozen": bool(normalized),
    }
    return {
        "campaign": CAMPAIGN,
        "gate": "rf10_eval_set_gate",
        "decision": decision,
        "mode": RETRIEVAL_ONLY_MODE,
        "min_supported_gold_cases": min_supported_gold,
        "source_reports": source_reports,
        "missing_sources": missing_sources,
        "source_errors": errors,
        "summary": summary,
        "checks": checks,
        "raw_rows": raw_rows,
        "normalized_cases": normalized,
    }


def build_missing_requirements(report: dict[str, Any]) -> list[dict[str, Any]]:
    summary = report["summary"]
    checks = report["checks"]
    missing: list[dict[str, Any]] = []
    if report["missing_sources"]:
        missing.append(
            {
                "requirement": "eval_set_gold_source",
                "status": "missing",
                "details": report["missing_sources"],
                "question_for_user": "Provide or restore the missing RF10 eval/gold source files.",
            }
        )
    if report["source_errors"]:
        missing.append(
            {
                "requirement": "eval_set_source_parseable",
                "status": "unresolved",
                "details": report["source_errors"],
                "question_for_user": "Fix RF10 eval/gold source parse errors before benchmark freeze.",
            }
        )
    if not checks["case_count_gte_min_final"]:
        missing.append(
            {
                "requirement": "case_count_min_final",
                "status": "unresolved",
                "actual": summary["case_count"],
                "minimum": summary["min_final_cases"],
                "question_for_user": "Add or approve more frozen RF10 cases before an official benchmark.",
            }
        )
    if summary["duplicate_case_ids"]:
        missing.append(
            {
                "requirement": "unique_case_ids",
                "status": "unresolved",
                "details": summary["duplicate_case_ids"],
                "question_for_user": "Resolve duplicate normalized RF10 case IDs.",
            }
        )
    if summary["missing_query_groups_for_final"]:
        missing.append(
            {
                "requirement": "query_groups_covered_for_final",
                "status": "unresolved",
                "details": summary["missing_query_groups_for_final"],
                "question_for_user": "Add or reclassify RF10 gold cases for the missing query groups.",
            }
        )
    if not checks["citation_gold_gte_min_threshold"]:
        missing.append(
            {
                "requirement": "citation_gold_min_threshold",
                "status": "unresolved",
                "actual": summary["cases_with_expected_citations"],
                "minimum": report["min_supported_gold_cases"],
                "question_for_user": "Add expected citations for enough RF10 retrieval-only benchmark cases.",
            }
        )
    if not checks["required_fact_gold_gte_min_threshold"]:
        missing.append(
            {
                "requirement": "required_fact_gold_min_threshold",
                "status": "unresolved",
                "actual": summary["cases_with_required_facts"],
                "minimum": report["min_supported_gold_cases"],
                "question_for_user": "Add required facts for enough RF10 gold cases before final benchmark freeze.",
            }
        )
    if summary["missing_gold_field_counts"] and not summary["final_benchmark_ready"]:
        missing.append(
            {
                "requirement": "missing_gold_fields_review",
                "status": "review_required",
                "details": summary["missing_gold_field_counts"],
                "question_for_user": "Review missing normalized gold fields; retrieval-only smoke can continue, official freeze needs owner acceptance.",
            }
        )
    return missing


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "eval_cases_raw.json").write_text(
        json.dumps(report["raw_rows"], ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "eval_cases_normalized.json").write_text(
        json.dumps(report["normalized_cases"], ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    report_without_rows = {key: value for key, value in report.items() if key not in {"raw_rows", "normalized_cases"}}
    (out_dir / "eval_set_summary.json").write_text(
        json.dumps(report_without_rows, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    missing_requirements = build_missing_requirements(report)
    (out_dir / "missing_requirements.json").write_text(
        json.dumps(
            {
                "campaign": CAMPAIGN,
                "gate": "rf10_eval_set_gate",
                "decision": report["decision"],
                "mode": report["mode"],
                "missing": missing_requirements,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    lines = [
        "# RF10 Eval Set Freeze Report",
        "",
        f"Decision: `{report['decision']}`",
        f"Mode: `{report['mode']}`",
        f"Case count: `{report['summary']['case_count']}`",
        f"Final benchmark ready: `{report['summary']['final_benchmark_ready']}`",
        f"Smoke usable: `{report['summary']['smoke_usable']}`",
        "",
        "## Query Groups",
        "",
    ]
    for group, count in report["summary"]["query_group_counts"].items():
        lines.append(f"- `{group}`: `{count}`")
    lines.extend(["", "## Missing Fields", ""])
    if report["summary"]["missing_gold_field_counts"]:
        for field_name, count in report["summary"]["missing_gold_field_counts"].items():
            lines.append(f"- `{field_name}`: `{count}`")
    else:
        lines.append("- None.")
    lines.extend(["", "## Checks", ""])
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    if report["summary"]["missing_query_groups_for_final"]:
        lines.extend(["", "## Missing Query Groups For Final", ""])
        for group in report["summary"]["missing_query_groups_for_final"]:
            lines.append(f"- `{group}`")
    if missing_requirements:
        lines.extend(["", "## Missing Requirements For Official Freeze", ""])
        for row in missing_requirements:
            lines.append(f"- `{row['requirement']}`: `{row['status']}`")
    (out_dir / "eval_set_freeze_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, action="append")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-final-cases", type=int, default=100)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if args.source is None:
        args.source = list(DEFAULT_EVAL_SOURCES)
    report = build_report(list(args.source), min_final_cases=args.min_final_cases)
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "case_count": report["summary"]["case_count"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
