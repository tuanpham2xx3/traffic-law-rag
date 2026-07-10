"""RF13.1 setup inventory gate."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_flags import FLAG_NAMES, RF13Flags
from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_1/setup")
DECISION_PASS = "rf13_1_inventory_pass"
DECISION_PASS_WITH_WARNINGS = "rf13_1_inventory_pass_with_warnings"
DECISION_BLOCKED = "rf13_1_inventory_blocked"


REQUIRED_HELPERS = (
    Path("traffic_rag/runtime/rf13_flags.py"),
    Path("traffic_rag/runtime/rf13_rollout.py"),
    Path("traffic_rag/runtime/rf13_observation.py"),
    Path("traffic_rag/runtime/rf13_redaction.py"),
    Path("traffic_rag/runtime/rf13_rollback.py"),
)


def decide(checks: Mapping[str, bool], missing: list[str]) -> str:
    hard = (
        "rf13_completed",
        "rf12_2_completed",
        "kill_switch_available",
        "rollback_route_available",
        "redaction_scan_available",
        "observation_schema_available",
        "canary_assignment_available",
    )
    if any(not checks.get(key, False) for key in hard):
        return DECISION_BLOCKED
    if missing:
        return DECISION_PASS_WITH_WARNINGS
    return DECISION_PASS


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, env: Mapping[str, str] | None = None) -> dict[str, Any]:
    values = os.environ if env is None else env
    rf13_decision = read_json(Path("data/laws/eval/rf13/decision/rf13_decision_report.json")).get("decision")
    rf12_2_decision = read_json(Path("data/laws/eval/rf12_2/decision/rf12_2_decision_report.json")).get("decision")
    flags = RF13Flags(canary_percent=25.0, rf11_guard_enabled=True, live_observation_enabled=True)
    helper_paths = {str(path): path.exists() for path in REQUIRED_HELPERS}
    supabase_env_present = bool(values.get("TRAFFIC_RAG_SUPABASE_URL")) and bool(values.get("TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY"))
    encryption_env_present = bool(values.get("TRAFFIC_RAG_CHAT_ENCRYPTION_KEY"))
    checks = {
        "rf13_completed": rf13_decision == "rf13_ready_for_extended_canary",
        "rf12_2_completed": rf12_2_decision == "rf12_2_all_flow_stability_pass_context_limited",
        "flags_exist": set(FLAG_NAMES).issuperset(
            {
                "TRAFFIC_RAG_RF13_ENABLED",
                "TRAFFIC_RAG_SHADOW_MODE",
                "TRAFFIC_RAG_CANARY_PERCENT",
                "TRAFFIC_RAG_KILL_SWITCH",
                "TRAFFIC_RAG_ROLLBACK_ROUTE",
                "TRAFFIC_RAG_LIVE_OBSERVATION_ENABLED",
                "TRAFFIC_RAG_REDACTION_SCAN_ENABLED",
            }
        ),
        "kill_switch_available": "TRAFFIC_RAG_KILL_SWITCH" in FLAG_NAMES,
        "rollback_route_available": flags.rollback_route == "bm25_safe_router",
        "redaction_scan_available": Path("traffic_rag/runtime/rf13_redaction.py").exists(),
        "observation_schema_available": Path("traffic_rag/runtime/rf13_observation.py").exists(),
        "canary_assignment_available": Path("traffic_rag/runtime/rf13_rollout.py").exists(),
        "rf11_legal_location_only": flags.rf11_guard_enabled and flags.rf11_legal_location_only,
        "helper_paths_present": all(helper_paths.values()),
    }
    missing = []
    if not supabase_env_present:
        missing.append("supabase_live_env_not_present")
    if not encryption_env_present:
        missing.append("chat_encryption_key_env_not_present")
    decision = decide(checks, missing)
    report = {
        "campaign": "RF13.1",
        "decision": decision,
        "checks": checks,
        "missing_requirements": missing,
        "helper_paths": helper_paths,
        "rf13_decision": rf13_decision,
        "rf12_2_decision": rf12_2_decision,
        "evidence_mode": "prod_like_local_rehearsal",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf13_1_setup_inventory.json", report)
    write_json(out_dir / "missing_requirements.json", {"missing_requirements": missing})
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
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
