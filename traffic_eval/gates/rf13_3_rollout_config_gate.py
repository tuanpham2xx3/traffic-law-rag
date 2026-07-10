"""RF13.3 limited-scope rollout config preparation and apply-evidence gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf13_2_config_freeze_gate import ALLOWED_INTENTS, BLOCKED_INTENTS, execution_config, validate_config
from traffic_rag.runtime.rf13_flags import fingerprint_payload
from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_3/config_apply")
DEFAULT_APPLY_EVIDENCE = DEFAULT_OUT_DIR / "live_config_apply_evidence.json"
DECISION_READY = "rf13_3_rollout_config_ready"
DECISION_APPLIED = "rf13_3_rollout_config_applied"
DECISION_BLOCKED = "rf13_3_rollout_config_blocked"


def validate_apply_evidence(evidence: Mapping[str, Any], fingerprint: str) -> bool:
    return bool(evidence) and all(
        (
            evidence.get("evidence_type") == "live_config_apply",
            evidence.get("applied") is True,
            evidence.get("limited_scope_only") is True,
            evidence.get("all_traffic_rollout") is False,
            evidence.get("rf11_all_traffic") is False,
            evidence.get("context_limited_caveat") is True,
            evidence.get("config_fingerprint") == fingerprint,
            bool(str(evidence.get("applied_by", "")).strip()),
            bool(str(evidence.get("applied_at", "")).strip()),
            evidence.get("generated_by_checkpoint") is not True,
        )
    )


def decide(checks: Mapping[str, bool], *, evidence_present: bool, evidence_valid: bool) -> str:
    if not checks or not all(checks.values()) or (evidence_present and not evidence_valid):
        return DECISION_BLOCKED
    return DECISION_APPLIED if evidence_valid else DECISION_READY


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, apply_evidence_path: Path = DEFAULT_APPLY_EVIDENCE) -> dict[str, Any]:
    matrix = execution_config()
    matrix["TRAFFIC_RAG_ALL_ANSWER_GENERATION_ENABLED"] = False
    checks = validate_config(matrix)
    checks["all_answer_generation_disabled"] = matrix["TRAFFIC_RAG_ALL_ANSWER_GENERATION_ENABLED"] is False
    checks["scope_allowlist_exact"] = tuple(ALLOWED_INTENTS) == (
        "legal_location_lookup", "enumerate_violations", "point_lookup", "clause_lookup", "article_lookup", "explicit_validity_lookup"
    )
    fingerprint = fingerprint_payload(matrix)
    evidence = read_json(apply_evidence_path)
    evidence_valid = validate_apply_evidence(evidence, fingerprint)
    decision = decide(checks, evidence_present=bool(evidence), evidence_valid=evidence_valid)
    report = {
        "campaign": "RF13.3",
        "decision": decision,
        "application_status": "applied_with_operator_evidence" if evidence_valid else "prepared_not_applied",
        "checks": checks,
        "config_fingerprint": fingerprint,
        "eligible_intents": list(ALLOWED_INTENTS),
        "blocked_intents": [*BLOCKED_INTENTS, "all_answer_generation"],
        "apply_evidence_present": bool(evidence),
        "apply_evidence_valid": evidence_valid,
        "live_rollout_claimed": evidence_valid,
    }
    write_json(out_dir / "applied_flag_matrix.json", {"application_status": report["application_status"], "flags": matrix, "config_fingerprint": fingerprint})
    write_json(out_dir / "rollout_config_report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--apply-evidence", type=Path, default=DEFAULT_APPLY_EVIDENCE)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, apply_evidence_path=args.apply_evidence)
    print(json.dumps({"decision": report["decision"]}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
