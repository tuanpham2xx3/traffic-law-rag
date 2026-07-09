"""RF10 retrieval-only benchmark result gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.retrieval_benchmark import DEFAULT_VARIANTS
from traffic_rag.eval_ablation.schemas import CAMPAIGN, RETRIEVAL_ONLY_MODE


DEFAULT_REPORT = Path("data/laws/eval/rf10/retrieval_benchmark_official/rf10_retrieval_benchmark_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf10/retrieval_benchmark_official")
DECISION_PASS = "rf10_retrieval_only_benchmark_pass"
DECISION_BLOCKED = "rf10_retrieval_only_benchmark_blocked"


def build_report(report_path: Path, *, min_cases: int = 100) -> dict[str, Any]:
    missing: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    if not report_path.is_file():
        return {
            "campaign": CAMPAIGN,
            "gate": "rf10_retrieval_benchmark_gate",
            "decision": DECISION_BLOCKED,
            "mode": RETRIEVAL_ONLY_MODE,
            "missing": [{"requirement": "benchmark_report", "status": "missing", "path": str(report_path)}],
        }
    report = json.loads(report_path.read_text(encoding="utf-8"))
    variants = {row["variant"] for row in report.get("variants") or []}
    expected_variants = set(DEFAULT_VARIANTS)
    if report.get("mode") != RETRIEVAL_ONLY_MODE:
        missing.append({"requirement": "retrieval_only_mode", "status": "unresolved", "actual": report.get("mode")})
    if report.get("answer_generation_enabled") is not False:
        missing.append({"requirement": "answer_generation_disabled", "status": "unresolved"})
    if (report.get("inputs") or {}).get("case_count", 0) < min_cases:
        missing.append({"requirement": "min_case_count", "status": "unresolved", "actual": (report.get("inputs") or {}).get("case_count"), "minimum": min_cases})
    if variants != expected_variants:
        missing.append({"requirement": "all_rf10_variants_present", "status": "unresolved", "actual": sorted(variants), "expected": sorted(expected_variants)})
    inputs = report.get("inputs") or {}
    if inputs.get("missing_expected_citations_in_corpus"):
        row = (
            {
                "requirement": "expected_citations_in_corpus",
                "status": "excluded_from_evaluated_subset" if inputs.get("excluded_case_count") else "unresolved",
                "details": inputs.get("missing_expected_citations_in_corpus"),
                "excluded_case_count": inputs.get("excluded_case_count", 0),
            }
        )
        if inputs.get("excluded_case_count"):
            warnings.append(row)
        else:
            missing.append(row)
    graphiti = report.get("graphiti_frozen_evidence") or {}
    if graphiti.get("rebuild_attempted") is not False:
        missing.append({"requirement": "graphiti_no_rebuild", "status": "unresolved"})
    if graphiti.get("all_required_paths_exist") is not True:
        missing.append({"requirement": "graphiti_frozen_evidence_paths", "status": "unresolved", "details": graphiti.get("paths")})
    summary = report.get("summary") or {}
    for variant in DEFAULT_VARIANTS:
        metrics = summary.get(variant) or {}
        if metrics.get("cases", 0) < min_cases:
            missing.append({"requirement": f"{variant}_case_count", "status": "unresolved", "actual": metrics.get("cases")})
    decision = DECISION_BLOCKED if missing else DECISION_PASS
    return {
        "campaign": CAMPAIGN,
        "gate": "rf10_retrieval_benchmark_gate",
        "decision": decision,
        "mode": RETRIEVAL_ONLY_MODE,
        "report_path": str(report_path),
        "best_variant": report.get("best_variant"),
        "case_count": (report.get("inputs") or {}).get("case_count"),
        "summary": summary,
        "missing": missing,
        "warnings": warnings,
    }


def write_artifacts(out_dir: Path, gate_report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rf10_retrieval_benchmark_gate.json").write_text(
        json.dumps(gate_report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# RF10 Retrieval Benchmark Gate",
        "",
        f"Decision: `{gate_report['decision']}`",
        f"Mode: `{gate_report['mode']}`",
        f"Case count: `{gate_report.get('case_count')}`",
        f"Best variant: `{gate_report.get('best_variant')}`",
        "",
        "## Missing Requirements",
        "",
    ]
    if gate_report["missing"]:
        for row in gate_report["missing"]:
            lines.append(f"- `{row['requirement']}`: `{row['status']}`")
    else:
        lines.append("- None.")
    if gate_report.get("warnings"):
        lines.extend(["", "## Warnings", ""])
        for row in gate_report["warnings"]:
            lines.append(f"- `{row['requirement']}`: `{row['status']}`")
    (out_dir / "rf10_retrieval_benchmark_gate.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--min-cases", type=int, default=100)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    gate_report = build_report(args.report, min_cases=args.min_cases)
    write_artifacts(args.out_dir, gate_report)
    print(
        json.dumps(
            {
                "decision": gate_report["decision"],
                "best_variant": gate_report.get("best_variant"),
                "case_count": gate_report.get("case_count"),
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if args.ci and gate_report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
