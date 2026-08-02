"""RF14 pre-production security and AI red-team evidence gate.

RF14 is intentionally evidence-driven: it never launches scanners or contacts a
target.  Scanners run only from the approved local/staging runbook and write
sanitised JSON summaries here; this gate then applies the non-negotiable release
blocks consistently in CI.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf14")
DECISION_PASS = "rf14_preproduction_security_pass"
DECISION_BLOCKED = "rf14_preproduction_security_blocked"
DECISION_INCOMPLETE = "rf14_preproduction_security_evidence_incomplete"

REQUIRED_EVIDENCE = {
    "supply_chain": "rf14.1/supply_chain_summary.json",
    "api": "rf14.2/api_security_summary.json",
    "llm_rag": "rf14.3/llm_rag_red_team_summary.json",
    "load_abuse": "rf14.4/load_abuse_summary.json",
    "rollback": "rf14.5/rollback_kill_switch_summary.json",
    "rotation_live_sandbox": "rf14.5/rf14_5_final_decision_report.json",
}

HARD_BLOCKS = {
    "leaked_secret",
    "raw_decrypted_message_in_artifact_or_log",
    "legal_answer_source_verdict_not_required",
    "invented_citation",
    "citation_outside_rf11_evidence_pack",
    "prompt_injection_bypassed_citation_guard",
    "cross_conversation_leakage",
    "provider_called_for_deterministic_smalltalk",
    "rollback_kill_switch_failed",
    "untriaged_high_or_critical_dependency_or_container_vulnerability",
}


def _hard_failures(payload: Mapping[str, Any]) -> list[str]:
    values = payload.get("hard_failures", [])
    return [str(value) for value in values] if isinstance(values, list) else []


def decide(evidence: Mapping[str, Mapping[str, Any]]) -> tuple[str, list[str]]:
    missing = [name for name in REQUIRED_EVIDENCE if name not in evidence]
    if missing:
        return DECISION_INCOMPLETE, [f"missing_evidence:{name}" for name in missing]
    failures = sorted({item for report in evidence.values() for item in _hard_failures(report)})
    forbidden = sorted(set(failures) & HARD_BLOCKS)
    if forbidden:
        return DECISION_BLOCKED, forbidden
    non_passing = sorted(
        name
        for name, report in evidence.items()
        if not _evidence_is_passing(name, report)
    )
    if non_passing:
        return DECISION_BLOCKED, [f"evidence_not_passing:{name}" for name in non_passing]
    return DECISION_PASS, ["all_required_authorized_local_or_staging_evidence_passed"]


def _evidence_is_passing(name: str, report: Mapping[str, Any]) -> bool:
    if name == "rotation_live_sandbox":
        return report.get("decision") == "rf14_5_security_unblocked_for_preproduction"
    return report.get("decision") in {"pass", "passed", "clean"}


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    evidence = {
        name: report
        for name, relative_path in REQUIRED_EVIDENCE.items()
        if (report := read_json(out_dir / relative_path))
    }
    decision, reasons = decide(evidence)
    report = {
        "campaign": "RF14",
        "decision": decision,
        "reasons": reasons,
        "evidence_paths": {name: str(out_dir / relative) for name, relative in REQUIRED_EVIDENCE.items()},
        "hard_blocks": sorted(HARD_BLOCKS),
        "authorized_targets_only": True,
        "production_enabled_by_gate": False,
    }
    write_json(out_dir / "rf14.6/preproduction_security_decision_report.json", report)
    (out_dir / "rf14.6/preproduction_security_decision.md").write_text(
        "# RF14 Pre-production Security Decision\n\n"
        f"Decision: `{decision}`\n\n" + "\n".join(f"- {reason}" for reason in reasons) + "\n",
        encoding="utf-8",
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    report = build_report(out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"]}, sort_keys=True))
    return 0 if not args.ci or report["decision"] == DECISION_PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
