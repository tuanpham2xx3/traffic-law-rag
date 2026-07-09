"""RF11.5 production guard decision gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


DEFAULT_RF11_3_REPORT = Path("data/laws/eval/rf11/rf11_3_runtime_integration/rf11_3_runtime_integration_report.json")
DEFAULT_RF11_4_REPORT = Path("data/laws/eval/rf11/rf11_4_legal_enumeration_benchmark/rf11_4_legal_enumeration_benchmark_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf11/rf11_5_decision")
DECISION_ENABLE_LEGAL_LOCATION = "rf11_enable_for_legal_location_queries"
DECISION_ENABLE_ALL = "rf11_enable_for_all_answer_generation"
DECISION_SHADOW_ONLY = "rf11_keep_shadow_only"
DECISION_BLOCKED = "rf11_blocked_need_more_eval"


def _load(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def decide(rf11_3: dict[str, Any] | None, rf11_4: dict[str, Any] | None) -> tuple[str, list[str]]:
    reasons: list[str] = []
    if not rf11_3 or rf11_3.get("decision") != "rf11_3_runtime_integration_pass":
        reasons.append("rf11_3_not_passed")
    if not rf11_4 or rf11_4.get("decision") != "rf11_4_legal_enumeration_benchmark_pass":
        reasons.append("rf11_4_not_passed")
    if reasons:
        return DECISION_BLOCKED, reasons
    metrics = rf11_4.get("metrics") or {}
    case_count = int(metrics.get("case_count") or 0)
    if case_count >= 100 and metrics.get("citation_audit_pass_rate", 0) >= 0.98:
        return DECISION_ENABLE_ALL, ["official_scale_threshold_met"]
    return DECISION_ENABLE_LEGAL_LOCATION, ["rf11_passed_smoke_enable_limited_scope"]


def build_report(*, rf11_3_report: Path, rf11_4_report: Path, out_dir: Path) -> dict[str, Any]:
    rf11_3 = _load(rf11_3_report)
    rf11_4 = _load(rf11_4_report)
    decision, reasons = decide(rf11_3, rf11_4)
    report = {
        "campaign": "RF11.5",
        "decision": decision,
        "reasons": reasons,
        "rf11_3_report": str(rf11_3_report),
        "rf11_4_report": str(rf11_4_report),
        "recommendation": "Enable RF11 only for legal-location/enumeration queries first." if decision == DECISION_ENABLE_LEGAL_LOCATION else decision,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rf11_5_production_guard_decision_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out_dir / "rf11_5_production_guard_decision.md").write_text(
        "\n".join(
            [
                "# RF11.5 Production Guard Decision",
                "",
                f"Decision: `{decision}`",
                "",
                "## Reasons",
                "",
                *[f"- `{reason}`" for reason in reasons],
                "",
                "## Recommendation",
                "",
                str(report["recommendation"]),
                "",
            ]
        ),
        encoding="utf-8",
    )
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rf11-3-report", type=Path, default=DEFAULT_RF11_3_REPORT)
    parser.add_argument("--rf11-4-report", type=Path, default=DEFAULT_RF11_4_REPORT)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(rf11_3_report=args.rf11_3_report, rf11_4_report=args.rf11_4_report, out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())

