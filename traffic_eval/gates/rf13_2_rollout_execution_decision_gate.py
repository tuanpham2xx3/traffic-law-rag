"""RF13.2 limited-scope rollout execution checkpoint decision gate."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_2/decision")
DEFAULT_FREEZE_DIR = Path("data/laws/eval/rf13_2/freeze")
DEFAULT_LIVE_EVIDENCE = Path("data/laws/eval/rf13_2/execution/live_rollout_evidence.json")
DECISION_APPROVAL = "rf13_2_ready_for_owner_approval"
DECISION_EXECUTION = "rf13_2_ready_for_limited_scope_rollout_execution"
DECISION_OBSERVATION = "rf13_2_rollout_executed_pending_observation"
DECISION_CANARY = "rf13_2_keep_extended_canary"
DECISION_ROLLBACK = "rf13_2_rollback_required"
DECISION_BLOCKED = "rf13_2_blocked"

HARD_SAFETY_METRICS = (
    "invented_citation_count",
    "legal_question_not_required_count",
    "smalltalk_provider_call_count",
    "smalltalk_gemma_call_count",
    "rf11_fail_open_count",
    "redaction_violation_count",
    "cross_conversation_leakage_count",
    "rollback_failure_count",
)


def decide(inputs: Mapping[str, str], state: Mapping[str, Any], metrics: Mapping[str, Any]) -> tuple[str, list[str]]:
    failures = [name for name in HARD_SAFETY_METRICS if int(metrics.get(name, 0)) > 0]
    if failures:
        if state.get("rollout_started") and int(metrics.get("rollback_failure_count", 0)) == 0:
            return DECISION_ROLLBACK, failures
        return DECISION_BLOCKED, failures
    required = {
        "inventory": {"rf13_2_inventory_pass", "rf13_2_inventory_pass_with_warnings"},
        "config_freeze": {"rf13_2_config_freeze_pass"},
        "rollback": {"rf13_2_rollback_rehearsal_pass"},
        "monitoring": {"rf13_2_monitoring_pass"},
    }
    missing = [name for name, allowed in required.items() if inputs.get(name) not in allowed]
    if missing or not state.get("context_limited_caveat"):
        return DECISION_BLOCKED, missing or ["context_limited_caveat_omitted"]
    if inputs.get("owner_approval") != "rf13_2_owner_approval_ready":
        return DECISION_APPROVAL, ["human_owner_approval_required"]
    if state.get("rollout_started"):
        if not state.get("live_evidence_valid"):
            return DECISION_BLOCKED, ["invalid_or_unverifiable_live_rollout_evidence"]
        return DECISION_OBSERVATION, ["live_observation_window_in_progress"]
    if not state.get("live_env_available") or not state.get("rollout_window_defined"):
        return DECISION_CANARY, ["live_environment_or_rollout_window_not_ready"]
    return DECISION_EXECUTION, ["technical_and_human_checkpoint_complete"]


def validate_live_evidence(evidence: Mapping[str, Any], *, expected_config_fingerprint: str | None = None) -> bool:
    if not evidence:
        return False
    metrics = evidence.get("metrics")
    metrics_valid = isinstance(metrics, Mapping) and all(
        name in metrics and isinstance(metrics[name], int) and metrics[name] >= 0 for name in HARD_SAFETY_METRICS
    )
    return all(
        (
            evidence.get("evidence_type") == "live_rollout_execution",
            evidence.get("rollout_enabled") is True,
            evidence.get("limited_scope_only") is True,
            evidence.get("all_traffic_rollout") is False,
            bool(str(evidence.get("observation_started_at", "")).strip()),
            evidence.get("generated_by_checkpoint") is not True,
            metrics_valid,
            expected_config_fingerprint is None
            or evidence.get("config_fingerprint") == expected_config_fingerprint,
        )
    )


def build_report(
    *,
    out_dir: Path = DEFAULT_OUT_DIR,
    freeze_dir: Path = DEFAULT_FREEZE_DIR,
    live_evidence_path: Path = DEFAULT_LIVE_EVIDENCE,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    values = os.environ if env is None else env
    inventory = read_json(Path("data/laws/eval/rf13_2/setup/rf13_2_setup_inventory.json"))
    config = read_json(Path("data/laws/eval/rf13_2/config_freeze/config_freeze_report.json"))
    rollback = read_json(Path("data/laws/eval/rf13_2/rollback/rollback_rehearsal_report.json"))
    monitoring = read_json(Path("data/laws/eval/rf13_2/monitoring/monitoring_readiness_report.json"))
    approval = read_json(Path("data/laws/eval/rf13_2/owner_approval/owner_approval_required.json"))
    frozen_flags = read_json(Path("data/laws/eval/rf13_2/config_freeze/flag_matrix.json"))
    live_evidence = read_json(live_evidence_path)
    inputs = {
        "inventory": str(inventory.get("decision", "")),
        "config_freeze": str(config.get("decision", "")),
        "rollback": str(rollback.get("decision", "")),
        "monitoring": str(monitoring.get("decision", "")),
        "owner_approval": str(approval.get("decision", "")),
    }
    live_valid = validate_live_evidence(
        live_evidence,
        expected_config_fingerprint=str(config.get("config_fingerprint", "")),
    )
    state = {
        "context_limited_caveat": frozen_flags.get("TRAFFIC_RAG_CONTEXT_LIMITED_MODE") is True,
        "limited_scope_only": frozen_flags.get("TRAFFIC_RAG_ALL_TRAFFIC_ENABLED") is False,
        "rf11_all_traffic_enabled": frozen_flags.get("TRAFFIC_RAG_RF11_LEGAL_LOCATION_ONLY") is not True,
        "all_traffic_rollout": frozen_flags.get("TRAFFIC_RAG_ALL_TRAFFIC_ENABLED") is True,
        "live_env_available": bool(values.get("TRAFFIC_RAG_SUPABASE_URL")) and bool(values.get("TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY")),
        "rollout_window_defined": bool(approval.get("approval_valid")),
        "rollout_started": bool(live_evidence),
        "live_evidence_valid": live_valid,
    }
    metrics = {name: int(live_evidence.get("metrics", {}).get(name, 0)) for name in HARD_SAFETY_METRICS}
    if state["all_traffic_rollout"] or state["rf11_all_traffic_enabled"]:
        decision, reasons = DECISION_BLOCKED, ["unsafe_scope_configuration"]
    else:
        decision, reasons = decide(inputs, state, metrics)
    report = {
        "campaign": "RF13.2",
        "decision": decision,
        "reasons": reasons,
        "inputs": inputs,
        "state": state,
        "hard_safety_metrics": metrics if live_evidence else None,
        "owner_approval_synthesized": False,
        "live_rollout_evidence_synthesized": False,
        "limited_scope_only": True,
        "all_traffic_rollout": False,
        "rf11_all_traffic_enabled": False,
        "context_limited_caveat": True,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    freeze_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf13_2_decision_report.json", report)
    (out_dir / "rf13_2_decision.md").write_text(
        "\n".join(
            [
                "# RF13.2 Limited-Scope Rollout Execution Checkpoint",
                "",
                f"Decision: `{decision}`",
                "",
                *[f"- {reason}" for reason in reasons],
                "",
                "No owner approval or live rollout evidence was synthesized by this checkpoint.",
                "All-traffic and RF11 all-traffic rollout remain disabled.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    write_json(
        freeze_dir / "rf13_2_freeze_summary.json",
        {
            "decision": decision,
            "config_fingerprint": config.get("config_fingerprint"),
            "limited_scope_only": True,
            "context_limited_caveat": True,
            "owner_approval_required": inputs["owner_approval"] != "rf13_2_owner_approval_ready",
        },
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--live-evidence", type=Path, default=DEFAULT_LIVE_EVIDENCE)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, live_evidence_path=args.live_evidence)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] in {DECISION_BLOCKED, DECISION_ROLLBACK} else 0


if __name__ == "__main__":
    raise SystemExit(main())
