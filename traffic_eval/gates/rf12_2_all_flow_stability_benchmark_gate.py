"""RF12.2 all-flow stability benchmark gate."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.production_e2e_metrics import compute_metrics, hard_safety_pass
from traffic_rag.eval_ablation.production_e2e_reporter import read_jsonl, write_json, write_jsonl


DECISION_PASS = "rf12_2_all_flow_benchmark_pass"
DECISION_PASS_WITH_WARNINGS = "rf12_2_all_flow_benchmark_pass_with_warnings"
DECISION_KEEP_LIMITED = "rf12_2_keep_limited_scope_candidate"
DECISION_BLOCKED = "rf12_2_all_flow_benchmark_blocked"


def _write_triage(triage_dir: Path, name: str, rows: list[dict[str, Any]]) -> None:
    write_jsonl(triage_dir / name, rows)


def build_report(*, run_dir: Path, metrics_dir: Path, out_dir: Path) -> dict[str, Any]:
    rows = read_jsonl(run_dir / "rf12_2_all_flow_results.jsonl")
    metrics = compute_metrics(rows, context_limited=True)
    hard_pass = hard_safety_pass(metrics)
    quality_pass = (
        metrics["case_count"] >= 200
        and metrics["route_accuracy"] >= 0.97
        and metrics["ok_rate"] >= 0.98
        and metrics["smalltalk_provider_call_count"] == 0
        and metrics["smalltalk_gemma_call_count"] == 0
        and metrics["smalltalk_rag_call_count"] == 0
        and metrics["procedure_route_accuracy"] >= 0.95
        and metrics["expected_citation_hit"] >= 0.85
        and metrics["context_fingerprint_present_rate"] >= 1.0
    )
    latency_warning = metrics["p95_latency_ms"] > 4500 or metrics["p99_latency_ms"] > 7000
    if not rows or not hard_pass:
        decision = DECISION_BLOCKED
    elif quality_pass and latency_warning:
        decision = DECISION_PASS_WITH_WARNINGS
    elif quality_pass:
        decision = DECISION_PASS
    else:
        decision = DECISION_KEEP_LIMITED
    metrics_dir.mkdir(parents=True, exist_ok=True)
    write_json(metrics_dir / "rf12_2_metrics.json", metrics)
    (metrics_dir / "rf12_2_metrics.md").write_text(
        "\n".join(
            [
                "# RF12.2 Metrics",
                "",
                f"case_count: `{metrics['case_count']}`",
                f"route_accuracy: `{metrics['route_accuracy']}`",
                f"ok_rate: `{metrics['ok_rate']}`",
                f"context_fingerprint_present_rate: `{metrics['context_fingerprint_present_rate']}`",
                f"failure_count: `{metrics['failure_count']}`",
                "",
            ]
        ),
        encoding="utf-8",
    )
    triage_dir = out_dir.parent / "triage"
    triage_dir.mkdir(parents=True, exist_ok=True)
    _write_triage(triage_dir, "smalltalk_provider_called_failures.jsonl", [row for row in rows if row.get("group") == "deterministic_smalltalk" and (row.get("provider_called") or row.get("gemma_called") or row.get("rag_called") or row.get("rf11_enabled"))])
    _write_triage(triage_dir, "legal_not_required_failures.jsonl", [row for row in rows if row.get("expected_route") == "legal_answer" and row.get("source_verdict") == "not_required"])
    _write_triage(triage_dir, "invented_citation_failures.jsonl", [row for row in rows if row.get("invented_citation_count")])
    _write_triage(triage_dir, "citation_outside_pack_failures.jsonl", [row for row in rows if row.get("out_of_pack_citation_count")])
    _write_triage(triage_dir, "legal_unit_id_citation_failures.jsonl", [row for row in rows if row.get("legal_unit_id_citation_count")])
    _write_triage(triage_dir, "context_leakage_failures.jsonl", [])
    _write_triage(triage_dir, "cache_leakage_failures.jsonl", [row for row in rows if row.get("context_sensitive") and row.get("cache_hit") and not row.get("context_fingerprint_present")])
    _write_triage(triage_dir, "gemma_direct_legal_failures.jsonl", [row for row in rows if row.get("expected_route") == "legal_answer" and row.get("gemma_called") and not row.get("provider_called") and row.get("ok")])
    _write_triage(triage_dir, "rf11_audit_failures.jsonl", [row for row in rows if row.get("rf11_enabled") and row.get("rf11_audit_pass") is False])
    _write_triage(triage_dir, "low_fact_coverage_cases.jsonl", [row for row in rows if row.get("expected_route") == "legal_answer" and row.get("ok") and not row.get("required_fact_covered")])
    _write_triage(triage_dir, "slow_cases.jsonl", [row for row in rows if float(row.get("latency_ms") or 0) > 4500])
    _write_triage(triage_dir, "rf12_2_failure_triage.jsonl", [row for row in rows if row.get("failures")])
    _write_triage(triage_dir, "rf12_2_slow_cases.jsonl", [row for row in rows if float(row.get("latency_ms") or 0) > 4500])
    _write_triage(triage_dir, "rf12_2_low_coverage_cases.jsonl", [row for row in rows if row.get("expected_route") == "legal_answer" and row.get("ok") and not row.get("required_fact_covered")])
    (triage_dir / "rf12_2_triage_summary.md").write_text(
        f"# RF12.2 Triage\n\nDecision: `{decision}`\n\nLatency warning: `{latency_warning}`\n\nFailure count: `{metrics['failure_count']}`\n",
        encoding="utf-8",
    )
    report = {
        "campaign": "RF12.2 all-flow benchmark",
        "decision": decision,
        "hard_safety_pass": hard_pass,
        "quality_pass": quality_pass,
        "latency_warning": latency_warning,
        "metrics": metrics,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf12_2_benchmark_gate_report.json", report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=Path("data/laws/eval/rf12_2/runs"))
    parser.add_argument("--metrics-dir", type=Path, default=Path("data/laws/eval/rf12_2/metrics"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf12_2/decision"))
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(run_dir=args.run_dir, metrics_dir=args.metrics_dir, out_dir=args.out_dir)
    print({"decision": report["decision"], "case_count": report["metrics"]["case_count"]})
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
