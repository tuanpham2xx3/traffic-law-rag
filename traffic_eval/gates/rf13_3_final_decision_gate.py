"""RF13.3 final rollout and release freeze decision gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_3/decision")
DEFAULT_FREEZE_DIR = Path("data/laws/eval/rf13_3/freeze")
DECISION_WAITING = "rf13_3_waiting_for_owner_approval"
DECISION_READY = "rf13_3_ready_for_rollout_execution"
DECISION_PENDING = "rf13_3_rollout_executed_pending_observation"
DECISION_PASS = "rf13_3_limited_scope_rollout_observed_pass"
DECISION_ROLLBACK = "rf13_3_rollback_required"
DECISION_BLOCKED = "rf13_3_blocked"


def decide(inputs: Mapping[str, str], *, rollout_started: bool, hard_failures: list[str]) -> tuple[str, list[str]]:
    if inputs.get("owner") == "rf13_3_waiting_for_owner_approval":
        return DECISION_WAITING, ["human_owner_approval_required"]
    if inputs.get("owner") != "rf13_3_owner_approval_pass":
        return DECISION_BLOCKED, ["owner_approval_invalid"]
    technical_block = (
        inputs.get("config") == "rf13_3_rollout_config_blocked"
        or inputs.get("rollback") != "rf13_3_rollback_verification_pass"
        or inputs.get("redaction") == "rf13_3_redaction_blocked"
        or inputs.get("observation") == "rf13_3_live_observation_failed"
    )
    if hard_failures or technical_block:
        return (DECISION_ROLLBACK if rollout_started else DECISION_BLOCKED), hard_failures or ["technical_safety_gate_failed"]
    if not rollout_started:
        return DECISION_READY, ["owner_approved_config_prepared_live_execution_not_started"]
    if inputs.get("observation") != "rf13_3_live_observation_pass":
        return DECISION_PENDING, ["minimum_24h_or_100_eligible_requests_not_met"]
    if inputs.get("redaction") != "rf13_3_redaction_pass":
        return DECISION_ROLLBACK, ["live_redaction_pass_required"]
    return DECISION_PASS, ["limited_scope_live_observation_clean"]


def _sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, freeze_dir: Path = DEFAULT_FREEZE_DIR) -> dict[str, Any]:
    owner = read_json(Path("data/laws/eval/rf13_3/owner_approval/owner_approval_status.json"))
    config = read_json(Path("data/laws/eval/rf13_3/config_apply/rollout_config_report.json"))
    observation = read_json(Path("data/laws/eval/rf13_3/live_observation/live_observation_report.json"))
    redaction = read_json(Path("data/laws/eval/rf13_3/redaction/redaction_scan_report.json"))
    rollback = read_json(Path("data/laws/eval/rf13_3/rollback/rollback_verification_report.json"))
    metrics_report = read_json(Path("data/laws/eval/rf13_3/metrics/rf13_3_live_metrics.json"))
    inputs = {"owner": str(owner.get("decision", "")), "config": str(config.get("decision", "")), "observation": str(observation.get("decision", "")), "redaction": str(redaction.get("decision", "")), "rollback": str(rollback.get("decision", ""))}
    metrics = metrics_report.get("metrics") if isinstance(metrics_report.get("metrics"), Mapping) else {}
    hard_failures = list(observation.get("hard_failures") or [])
    rollout_started = config.get("decision") == "rf13_3_rollout_config_applied" or observation.get("evidence_present") is True
    decision, reasons = decide(inputs, rollout_started=rollout_started, hard_failures=hard_failures)
    report = {
        "campaign": "RF13.3", "decision": decision, "reasons": reasons, "inputs": inputs,
        "rollout_started": rollout_started, "hard_failures": hard_failures, "live_metrics": dict(metrics) if metrics else None,
        "limited_scope_only": True, "all_traffic_rollout": False, "rf11_all_traffic": False,
        "context_limited_caveat": True, "production_enabled_by_codex": False,
    }
    write_json(out_dir / "rf13_3_decision_report.json", report)
    (out_dir / "rf13_3_decision.md").write_text(
        f"# RF13.3 Final Rollout Decision\n\nDecision: `{decision}`\n\n" + "\n".join(f"- {reason}" for reason in reasons) + "\n\nScope remains limited; all-traffic and RF11 all-traffic are disabled.\n",
        encoding="utf-8",
    )
    manifest_paths = [
        Path("data/laws/eval/rf13_3/owner_approval/owner_approval_status.json"),
        Path("data/laws/eval/rf13_3/config_apply/applied_flag_matrix.json"),
        Path("data/laws/eval/rf13_3/live_observation/live_observation_report.json"),
        Path("data/laws/eval/rf13_3/redaction/redaction_scan_report.json"),
        Path("data/laws/eval/rf13_3/rollback/rollback_verification_report.json"),
        out_dir / "rf13_3_decision_report.json",
    ]
    tag = "rf13.3-limited-scope-rollout-observed-pass" if decision == DECISION_PASS else "rf13.3-limited-scope-rollout-ready" if decision == DECISION_READY else None
    write_json(freeze_dir / "rf13_3_freeze_manifest.json", {
        "campaign": "RF13.3", "decision": decision, "release_checkpoint_tag": tag,
        "tag_creation_allowed": tag is not None, "context_limited_caveat": True,
        "scope": "limited_scope_only", "rollback_route": "bm25_safe_router",
        "artifacts": [{"path": str(path), "sha256": _sha256(path)} for path in manifest_paths],
    })
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"]}, sort_keys=True))
    return 1 if args.ci and report["decision"] in {DECISION_BLOCKED, DECISION_ROLLBACK} else 0


if __name__ == "__main__":
    raise SystemExit(main())
