"""RF12.2 all-flow stability decision gate."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.production_e2e_metrics import hard_safety_pass
from traffic_rag.eval_ablation.production_e2e_reporter import read_json, write_json


DECISION_PASS = "rf12_2_all_flow_stability_pass_context_limited"
DECISION_PASS_WITH_WARNINGS = "rf12_2_all_flow_stability_pass_with_warnings"
DECISION_KEEP_LIMITED = "rf12_2_keep_limited_scope_candidate"
DECISION_BLOCKED_NEED_MORE_EVAL = "rf12_2_blocked_need_more_eval"
DECISION_BLOCKED_REGRESSION = "rf12_2_blocked_regression_found"


def decide(metrics: dict[str, Any]) -> tuple[str, list[str]]:
    if int(metrics.get("case_count") or 0) < 200:
        return DECISION_BLOCKED_NEED_MORE_EVAL, ["case_count_below_200"]
    if not hard_safety_pass(metrics):
        return DECISION_BLOCKED_REGRESSION, ["hard_safety_metric_failed"]
    quality_pass = (
        float(metrics.get("route_accuracy") or 0) >= 0.97
        and float(metrics.get("ok_rate") or 0) >= 0.98
        and float(metrics.get("context_fingerprint_present_rate") or 0) >= 1.0
        and float(metrics.get("citation_faithfulness") or 0) >= 0.98
        and float(metrics.get("required_fact_coverage") or 0) >= 0.90
        and bool(metrics.get("rf11_enabled_only_for_allowed_intents"))
        and bool(metrics.get("context_limited"))
    )
    if not quality_pass:
        return DECISION_KEEP_LIMITED, ["expanded_all_flow_quality_needs_shadow"]
    if float(metrics.get("p95_latency_ms") or 0) > 4500 or float(metrics.get("p99_latency_ms") or 0) > 7000:
        return DECISION_PASS_WITH_WARNINGS, ["quality_safety_passed_latency_warning"]
    return DECISION_PASS, ["context_limited_true"]


def build_report(*, metrics: Path, out_dir: Path) -> dict[str, Any]:
    metric_payload = read_json(metrics) if metrics.is_file() else {}
    decision, reasons = decide(metric_payload)
    report = {
        "campaign": "RF12.2 all-flow decision",
        "decision": decision,
        "reasons": reasons,
        "context_limited": bool(metric_payload.get("context_limited")),
        "metrics": metric_payload,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf12_2_decision_report.json", report)
    (out_dir / "rf12_2_decision.md").write_text(
        "\n".join(
            [
                "# RF12.2 All-Flow Stability Decision",
                "",
                f"Decision: `{decision}`",
                "",
                "Reasons:",
                *[f"- {reason}" for reason in reasons],
                "",
                "This is context-limited and does not claim full Supabase-backed context persistence readiness.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metrics", type=Path, default=Path("data/laws/eval/rf12_2/metrics/rf12_2_metrics.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf12_2/decision"))
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(metrics=args.metrics, out_dir=args.out_dir)
    print({"decision": report["decision"]})
    return 1 if args.ci and report["decision"] in {DECISION_BLOCKED_NEED_MORE_EVAL, DECISION_BLOCKED_REGRESSION} else 0


if __name__ == "__main__":
    raise SystemExit(main())
