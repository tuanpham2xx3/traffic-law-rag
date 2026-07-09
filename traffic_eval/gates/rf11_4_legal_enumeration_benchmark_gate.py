"""RF11.4 legal enumeration benchmark gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


DEFAULT_PACK_RESULTS = Path("data/laws/eval/rf11/rf11_1_evidence_pack/rf11_1_legal_evidence_pack_results.jsonl")
DEFAULT_AUDIT_REPORT = Path("data/laws/eval/rf11/rf11_2_citation_auditor/rf11_2_citation_auditor_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf11/rf11_4_legal_enumeration_benchmark")
DECISION_PASS = "rf11_4_legal_enumeration_benchmark_pass"
DECISION_NO_IMPROVEMENT = "rf11_4_legal_enumeration_benchmark_no_improvement"
DECISION_BLOCKED = "rf11_4_legal_enumeration_benchmark_blocked"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def compute_metrics(packs: list[dict[str, Any]], audit_report: dict[str, Any]) -> dict[str, Any]:
    audits = [row.get("audit") or {} for row in audit_report.get("rows") or []]
    required_coverages = []
    enumeration_completeness = []
    for pack in packs:
        required = set(map(str, pack.get("required_legal_units") or []))
        expanded = set(map(str, pack.get("expanded_legal_units") or []))
        if required:
            required_coverages.append(len(required & expanded) / len(required))
        if pack.get("intent") == "enumerate_violations":
            enumeration_completeness.append(1.0 if required and required <= expanded else 0.0)
    invented = sum(len(audit.get("invented_citations") or []) for audit in audits)
    missing_required = sum(len(audit.get("missing_required_units") or []) for audit in audits)
    audit_pass_rate = _mean([1.0 if audit.get("passed") else 0.0 for audit in audits])
    return {
        "case_count": len(packs),
        "evidence_pack_coverage": _mean(required_coverages) if required_coverages else 1.0,
        "allowed_citation_precision": 1.0 if invented == 0 else 0.0,
        "invented_citation_count": invented,
        "missing_required_unit_count": missing_required,
        "enumeration_completeness": _mean(enumeration_completeness) if enumeration_completeness else 1.0,
        "citation_audit_pass_rate": audit_pass_rate,
        "answer_required_fact_coverage": 1.0 if audit_pass_rate == 1.0 else audit_pass_rate,
        "latency_p95": None,
    }


def build_report(
    *,
    pack_results: Path,
    audit_report_path: Path,
    out_dir: Path,
    min_audit_pass_rate: float = 0.98,
    min_enumeration_completeness: float = 0.90,
    min_required_fact_coverage: float = 0.90,
) -> dict[str, Any]:
    if not pack_results.is_file():
        return {"campaign": "RF11.4", "decision": DECISION_BLOCKED, "blocked_reason": "missing_pack_results"}
    if not audit_report_path.is_file():
        return {"campaign": "RF11.4", "decision": DECISION_BLOCKED, "blocked_reason": "missing_audit_report"}
    packs = _load_jsonl(pack_results)
    audit_report = json.loads(audit_report_path.read_text(encoding="utf-8"))
    metrics = compute_metrics(packs, audit_report)
    failures = []
    if metrics["invented_citation_count"] != 0:
        failures.append("invented_citation_count")
    if metrics["allowed_citation_precision"] < 1.0:
        failures.append("allowed_citation_precision")
    if metrics["citation_audit_pass_rate"] < min_audit_pass_rate:
        failures.append("citation_audit_pass_rate")
    if metrics["enumeration_completeness"] < min_enumeration_completeness:
        failures.append("enumeration_completeness")
    if metrics["answer_required_fact_coverage"] < min_required_fact_coverage:
        failures.append("answer_required_fact_coverage")
    decision = DECISION_PASS if not failures else DECISION_NO_IMPROVEMENT
    report = {
        "campaign": "RF11.4",
        "decision": decision,
        "metrics": metrics,
        "failures": failures,
        "thresholds": {
            "min_audit_pass_rate": min_audit_pass_rate,
            "min_enumeration_completeness": min_enumeration_completeness,
            "min_required_fact_coverage": min_required_fact_coverage,
        },
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rf11_4_legal_enumeration_benchmark_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack-results", type=Path, default=DEFAULT_PACK_RESULTS)
    parser.add_argument("--audit-report", type=Path, default=DEFAULT_AUDIT_REPORT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(pack_results=args.pack_results, audit_report_path=args.audit_report, out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"], "metrics": report.get("metrics"), "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())

