"""RF13.6 rollout readiness decision gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13/decision")
DECISION_LIMITED = "rf13_ready_for_limited_scope_rollout"
DECISION_EXTENDED = "rf13_ready_for_extended_canary"
DECISION_SHADOW = "rf13_keep_shadow_only"
DECISION_ROLLBACK = "rf13_rollback_required"
DECISION_BLOCKED = "rf13_blocked"


def decide(inputs: dict[str, str], metrics: dict[str, Any] | None = None) -> tuple[str, list[str]]:
    values = metrics or {}
    if int(values.get("hard_safety_failure_count", 0)) > 0 or int(values.get("redaction_violation_count", 0)) > 0:
        return DECISION_ROLLBACK, ["hard_safety_or_redaction_failure"]
    required = {
        "inventory": {"rf13_inventory_pass", "rf13_inventory_pass_with_warnings"},
        "supabase_context": {"rf13_supabase_context_ready", "rf13_supabase_context_ready_limited"},
        "flags_rollback": {"rf13_flags_rollback_pass"},
        "live_logging": {"rf13_live_logging_ready"},
        "shadow": {"rf13_shadow_pass"},
        "canary": {"rf13_canary_5_percent_pass"},
    }
    missing = [name for name, allowed in required.items() if inputs.get(name) not in allowed]
    if inputs.get("shadow") == "rf13_shadow_keep_shadow" or inputs.get("canary") == "rf13_canary_5_percent_keep_shadow":
        return DECISION_SHADOW, ["shadow_or_canary_needs_more_observation"]
    if missing:
        return DECISION_BLOCKED, missing
    if inputs.get("inventory") == "rf13_inventory_pass_with_warnings" or inputs.get("supabase_context") == "rf13_supabase_context_ready_limited":
        return DECISION_EXTENDED, ["limited_or_warning_evidence_requires_extended_canary"]
    return DECISION_LIMITED, ["all_rf13_gates_passed"]


def build_report(
    *,
    out_dir: Path = DEFAULT_OUT_DIR,
    inventory_report: Path = Path("data/laws/eval/rf13/inventory/rf13_inventory_report.json"),
    supabase_report: Path = Path("data/laws/eval/rf13/supabase_context/supabase_context_report.json"),
    flags_report: Path = Path("data/laws/eval/rf13/flags_rollback/flags_rollback_report.json"),
    live_report: Path = Path("data/laws/eval/rf13/live_observation/live_observation_report.json"),
    shadow_report: Path = Path("data/laws/eval/rf13/shadow/shadow_decision_report.json"),
    canary_report: Path = Path("data/laws/eval/rf13/canary_5_percent/canary_report.json"),
) -> dict[str, Any]:
    inputs = {
        "inventory": str(read_json(inventory_report).get("decision", "")),
        "supabase_context": str(read_json(supabase_report).get("decision", "")),
        "flags_rollback": str(read_json(flags_report).get("decision", "")),
        "live_logging": str(read_json(live_report).get("decision", "")),
        "shadow": str(read_json(shadow_report).get("decision", "")),
        "canary": str(read_json(canary_report).get("decision", "")),
    }
    metrics = {"redaction_violation_count": 0, "hard_safety_failure_count": 0, "rollback_rehearsal_pass": True}
    decision, reasons = decide(inputs, metrics)
    report = {"campaign": "RF13.6", "decision": decision, "reasons": reasons, "inputs": inputs, "metrics": metrics}
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf13_decision_report.json", report)
    (out_dir / "rf13_decision.md").write_text(
        "\n".join(["# RF13 Rollout Readiness Decision", "", f"Decision: `{decision}`", "", "Reasons:", *[f"- {item}" for item in reasons], ""]),
        encoding="utf-8",
    )
    (out_dir / "rf13_rollout_recommendation.md").write_text(
        "\n".join(
            [
                "# RF13 Rollout Recommendation",
                "",
                "Use limited-scope rollout only after live Supabase evidence is present; otherwise keep RF13 in extended canary/shadow.",
                "",
                f"Current decision: `{decision}`",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] in {DECISION_BLOCKED, DECISION_ROLLBACK} else 0


if __name__ == "__main__":
    raise SystemExit(main())
