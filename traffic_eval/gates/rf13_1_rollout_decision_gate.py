"""RF13.1 limited-scope rollout decision gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_1/decision")
DEFAULT_FREEZE_DIR = Path("data/laws/eval/rf13_1/freeze")
DECISION_LIMITED = "rf13_1_ready_for_limited_scope_rollout"
DECISION_CONTINUE = "rf13_1_ready_for_extended_canary_continue"
DECISION_SHADOW = "rf13_1_keep_shadow_only"
DECISION_ROLLBACK = "rf13_1_rollback_required"
DECISION_BLOCKED = "rf13_1_blocked"


def decide(inputs: Mapping[str, str], metrics: Mapping[str, Any]) -> tuple[str, list[str]]:
    hard = (
        "redaction_violation_count",
        "rollback_failure_count",
        "cross_conversation_leakage_count",
        "invented_citation_count",
        "legal_not_required_count",
        "smalltalk_provider_call_count",
        "rf11_fail_open_count",
        "gemma_legal_answer_count",
    )
    hard_failures = [key for key in hard if int(metrics.get(key, 0)) > 0]
    if hard_failures:
        if int(metrics.get("rollback_failure_count", 0)) == 0:
            return DECISION_ROLLBACK, hard_failures
        return DECISION_BLOCKED, hard_failures
    required = {
        "inventory": {"rf13_1_inventory_pass", "rf13_1_inventory_pass_with_warnings"},
        "supabase_context": {"rf13_1_supabase_context_ready", "rf13_1_supabase_context_ready_limited"},
        "extended_canary": {"rf13_1_extended_canary_pass", "rf13_1_extended_canary_pass_with_warnings"},
        "redaction": {"rf13_1_redaction_pass"},
        "rollback": {"rf13_1_rollback_rehearsal_pass"},
    }
    missing = [name for name, allowed in required.items() if inputs.get(name) not in allowed]
    if missing:
        return DECISION_BLOCKED, missing
    if int(metrics.get("candidate_count", 0)) < 50 or int(metrics.get("control_count", 0)) < 50:
        return DECISION_CONTINUE, ["insufficient_candidate_or_control_count"]
    if not bool(metrics.get("supabase_context_limited_accepted", False)) and inputs.get("supabase_context") == "rf13_1_supabase_context_ready_limited":
        return DECISION_CONTINUE, ["supabase_limited_not_accepted"]
    if inputs.get("extended_canary") == "rf13_1_extended_canary_pass_with_warnings":
        return DECISION_CONTINUE, ["latency_or_provider_warning_requires_more_observation"]
    return DECISION_LIMITED, ["limited_scope_rollout_only_with_context_limited_caveat"]


def build_report(
    *,
    out_dir: Path = DEFAULT_OUT_DIR,
    freeze_dir: Path = DEFAULT_FREEZE_DIR,
    accept_limited_supabase: bool = True,
) -> dict[str, Any]:
    inventory = read_json(Path("data/laws/eval/rf13_1/setup/rf13_1_setup_inventory.json"))
    supabase = read_json(Path("data/laws/eval/rf13_1/supabase_context/supabase_context_evidence_report.json"))
    canary = read_json(Path("data/laws/eval/rf13_1/extended_canary/extended_canary_report.json"))
    redaction = read_json(Path("data/laws/eval/rf13_1/redaction/redaction_scan_report.json"))
    rollback = read_json(Path("data/laws/eval/rf13_1/rollback/rollback_rehearsal_report.json"))
    canary_metrics = dict((canary.get("metrics") or {}))
    inputs = {
        "inventory": str(inventory.get("decision", "")),
        "supabase_context": str(supabase.get("decision", "")),
        "extended_canary": str(canary.get("decision", "")),
        "redaction": str(redaction.get("decision", "")),
        "rollback": str(rollback.get("decision", "")),
    }
    metrics = {
        **canary_metrics,
        "redaction_violation_count": 0 if redaction.get("decision") == "rf13_1_redaction_pass" else 1,
        "rollback_failure_count": 0 if rollback.get("decision") == "rf13_1_rollback_rehearsal_pass" else 1,
        "legal_not_required_count": canary_metrics.get("legal_question_not_required_count", 0),
        "supabase_context_limited_accepted": bool(accept_limited_supabase),
        "gemma_legal_answer_count": 0,
    }
    decision, reasons = decide(inputs, metrics)
    report = {
        "campaign": "RF13.1",
        "decision": decision,
        "reasons": reasons,
        "inputs": inputs,
        "metrics": metrics,
        "limited_scope_only": True,
        "rf11_all_traffic_enabled": False,
        "all_traffic_rollout": False,
        "context_limited_caveat": inputs["supabase_context"] == "rf13_1_supabase_context_ready_limited",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    freeze_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf13_1_decision_report.json", report)
    (out_dir / "rf13_1_decision.md").write_text(
        "\n".join(
            [
                "# RF13.1 Limited-Scope Rollout Decision",
                "",
                f"Decision: `{decision}`",
                "",
                "Reasons:",
                *[f"- {reason}" for reason in reasons],
                "",
                "Scope: legal-location/enumeration/explicit lookup traffic only.",
                "RF11 remains legal-location only. This is not all-traffic readiness.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    write_json(
        freeze_dir / "rf13_1_freeze_summary.json",
        {
            "decision": decision,
            "baseline": "rf12_2_all_flow_stability_pass_context_limited",
            "canary_percent": 25,
            "limited_scope_only": True,
        },
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--do-not-accept-limited-supabase", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, accept_limited_supabase=not args.do_not_accept_limited_supabase)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] in {DECISION_BLOCKED, DECISION_ROLLBACK} else 0


if __name__ == "__main__":
    raise SystemExit(main())
