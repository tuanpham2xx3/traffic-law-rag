"""RF12.1 production-readiness decision gate."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from traffic_rag.eval_ablation.production_e2e_metrics import hard_safety_pass
from traffic_rag.eval_ablation.production_e2e_reporter import read_json, write_json


DECISION_CANDIDATE = "rf12_1_production_candidate_limited_scope"
DECISION_PASS_CONTEXT_LIMITED = "rf12_1_e2e_pass_context_limited"
DECISION_KEEP_SHADOW = "rf12_1_keep_shadow_only"
DECISION_BLOCKED_NEED_MORE_EVAL = "rf12_1_blocked_need_more_eval"
DECISION_BLOCKED_REGRESSION = "rf12_1_blocked_regression_found"


def decide(metrics: dict[str, Any]) -> tuple[str, list[str]]:
    reasons = []
    if int(metrics.get("case_count") or 0) < 100:
        reasons.append("case_count_below_100")
        return DECISION_BLOCKED_NEED_MORE_EVAL, reasons
    if not hard_safety_pass(metrics):
        reasons.append("hard_safety_metric_failed")
        return DECISION_BLOCKED_REGRESSION, reasons
    if float(metrics.get("ok_rate") or 0) >= 0.98 and float(metrics.get("context_fingerprint_present_rate") or 0) >= 1.0:
        return DECISION_CANDIDATE, ["context_limited_true"]
    if float(metrics.get("route_accuracy") or 0) >= 0.95:
        return DECISION_PASS_CONTEXT_LIMITED, ["quality_passed_but_not_candidate"]
    return DECISION_KEEP_SHADOW, ["quality_or_latency_needs_shadow"]


def build_report(*, metrics: Path, out_dir: Path) -> dict[str, Any]:
    metric_payload = read_json(metrics) if metrics.is_file() else {}
    decision, reasons = decide(metric_payload)
    report = {
        "campaign": "RF12.1 decision",
        "decision": decision,
        "reasons": reasons,
        "context_limited": bool(metric_payload.get("context_limited")),
        "metrics": metric_payload,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf12_1_decision_report.json", report)
    (out_dir / "rf12_1_decision.md").write_text(
        "\n".join(
            [
                "# RF12.1 Context-Limited Production E2E Decision",
                "",
                f"Decision: `{decision}`",
                "",
                "Reasons:",
                *[f"- {reason}" for reason in reasons],
                "",
                "This does not claim full Supabase-backed context persistence readiness.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metrics", type=Path, default=Path("data/laws/eval/rf12_1/metrics/rf12_1_metrics.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf12_1/decision"))
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(metrics=args.metrics, out_dir=args.out_dir)
    print({"decision": report["decision"]})
    return 1 if args.ci and report["decision"] in {DECISION_BLOCKED_NEED_MORE_EVAL, DECISION_BLOCKED_REGRESSION} else 0


if __name__ == "__main__":
    raise SystemExit(main())
