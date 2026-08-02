"""RF14.5 credential-rotation and live-sandbox evidence gate.

This gate records and validates evidence only.  It never rotates credentials,
contacts a provider, starts a load test, or accepts raw secret material.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf14/rf14.5")
ROTATION_FAMILIES = (
    "supabase_service_role",
    "supabase_anon_or_jwt",
    "supabase_database_password",
    "gemini_google_api",
    "telegram_bot_token",
    "r2_aws_access",
    "application_jwt_encryption_provider",
)
ALLOWED_EVIDENCE_SOURCES = {"manual_attestation", "sandbox_check", "provider_check"}
DECISION_PASS = "rf14_5_security_unblocked_for_preproduction"
DECISION_ROTATION = "rf14_5_blocked_rotation_incomplete"
DECISION_SANDBOX = "rf14_5_blocked_live_sandbox_missing"
DECISION_REGRESSION = "rf14_5_blocked_security_regression"

SENSITIVE_FIELD_TOKENS = ("raw_secret", "secret_value", "password_value", "token_value", "api_key_value", "authorization", "plaintext", "decrypted")
ALLOWED_FINGERPRINT_FIELDS = {"old_credential_fingerprint_hash", "new_credential_fingerprint_hash"}
FINGERPRINT_RE = re.compile(r"^[a-f0-9]{64}$")
ENV_KEY_RE = re.compile(r"^([A-Z][A-Z0-9_]*)=", re.MULTILINE)


def _tracked_config_keys(repo_root: Path) -> set[str]:
    """Return only environment variable *names* from tracked configuration."""
    candidates = [repo_root / "config", repo_root / "deploy"]
    keys: set[str] = set()
    for directory in candidates:
        if not directory.is_dir():
            continue
        for path in directory.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in {".env", ".example", ".template", ".yaml", ".yml", ".py", ".ps1", ".sh"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            keys.update(ENV_KEY_RE.findall(text))
    return keys


def build_rotation_inventory(*, repo_root: Path = Path(".")) -> dict[str, Any]:
    keys = _tracked_config_keys(repo_root)
    indicators = {
        "supabase_service_role": ("SUPABASE_SERVICE_ROLE_KEY",),
        "supabase_anon_or_jwt": ("SUPABASE_JWT", "SUPABASE_ANON"),
        "supabase_database_password": ("SUPABASE_DB_PASSWORD", "SUPABASE_DB_URL"),
        "gemini_google_api": ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEYS"),
        "telegram_bot_token": ("TELEGRAM_BOT_TOKEN",),
        "r2_aws_access": ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "R2_ACCESS_KEY"),
        "application_jwt_encryption_provider": ("SESSION_SECRET", "ENCRYPTION_KEY", "TURNSTILE_SECRET", "CF_ACCESS_AUDIENCE"),
    }
    families = []
    for family in ROTATION_FAMILIES:
        matched = sorted(key for key in keys if any(marker in key for marker in indicators[family]))
        families.append({
            "credential_family": family,
            "configuration_indicators": matched,
            "requires_rotation_evidence": True,
            "raw_values_collected": False,
        })
    return {"campaign": "RF14.5", "inventory_scope": "tracked_config_and_deploy_variable_names_only", "families": families}


def _rotation_errors(records: Any) -> list[str]:
    if not isinstance(records, list):
        return ["rotation_evidence_not_a_list"]
    by_family = {str(row.get("credential_family")): row for row in records if isinstance(row, Mapping)}
    errors: list[str] = []
    for family in ROTATION_FAMILIES:
        row = by_family.get(family)
        if row is None:
            errors.append(f"rotation_evidence_missing:{family}")
            continue
        if row.get("not_applicable") is True:
            if not isinstance(row.get("not_applicable_reason"), str) or not row["not_applicable_reason"].strip():
                errors.append(f"not_applicable_reason_missing:{family}")
            continue
        required = ("old_credential_fingerprint_hash", "new_credential_fingerprint_hash", "rotated_at", "revoked_old", "verified_new_works", "verified_old_rejected", "evidence_source")
        for field in required:
            if field not in row:
                errors.append(f"rotation_field_missing:{family}:{field}")
        for field in ALLOWED_FINGERPRINT_FIELDS:
            if field in row and not FINGERPRINT_RE.fullmatch(str(row[field])):
                errors.append(f"rotation_fingerprint_invalid:{family}:{field}")
        for field in ("revoked_old", "verified_new_works", "verified_old_rejected"):
            if row.get(field) is not True:
                errors.append(f"rotation_verification_failed:{family}:{field}")
        if row.get("evidence_source") not in ALLOWED_EVIDENCE_SOURCES:
            errors.append(f"rotation_evidence_source_invalid:{family}")
    return errors


def _sensitive_artifact_fields(payload: Any, *, path: str = "$") -> list[str]:
    findings: list[str] = []
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            lowered = str(key).casefold()
            if key not in ALLOWED_FINGERPRINT_FIELDS and any(token in lowered for token in SENSITIVE_FIELD_TOKENS):
                findings.append(f"{path}.{key}")
            findings.extend(_sensitive_artifact_fields(value, path=f"{path}.{key}"))
    elif isinstance(payload, list):
        for index, value in enumerate(payload):
            findings.extend(_sensitive_artifact_fields(value, path=f"{path}[{index}]"))
    return findings


def _is_clean(report: Mapping[str, Any]) -> bool:
    return report.get("decision") in {"pass", "passed", "clean"} and not list(report.get("hard_failures") or [])


def decide(
    *,
    rotation_records: Any,
    post_rotation: Mapping[str, Any],
    live_sandbox: Mapping[str, Any],
    cost_queue: Mapping[str, Any],
    artifact_payloads: Iterable[Any],
) -> tuple[str, list[str]]:
    sensitive_fields = sorted({field for payload in artifact_payloads for field in _sensitive_artifact_fields(payload)})
    hard_failures = sorted({str(item) for report in (post_rotation, live_sandbox, cost_queue) for item in list(report.get("hard_failures") or [])})
    if sensitive_fields or hard_failures:
        return DECISION_REGRESSION, ([f"sensitive_artifact_field:{field}" for field in sensitive_fields] + hard_failures)
    rotation_errors = _rotation_errors(rotation_records)
    if rotation_errors or not _is_clean(post_rotation):
        return DECISION_ROTATION, rotation_errors or ["post_rotation_scan_not_clean"]
    if not _is_clean(live_sandbox) or not _is_clean(cost_queue):
        return DECISION_SANDBOX, ["live_provider_sandbox_or_cost_queue_evidence_missing_or_not_passing"]
    return DECISION_PASS, ["rotation_and_live_sandbox_evidence_verified"]


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, repo_root: Path = Path("."), initialize: bool = False) -> dict[str, Any]:
    inventory_path = out_dir / "rotation_inventory.json"
    missing_path = out_dir / "missing_rotation_requirements.json"
    evidence_path = out_dir / "credential_rotation_evidence.json"
    if initialize or not inventory_path.exists():
        inventory = build_rotation_inventory(repo_root=repo_root)
        write_json(inventory_path, inventory)
        write_json(missing_path, {"missing_rotation_requirements": list(ROTATION_FAMILIES), "raw_values_required": False})
        if not evidence_path.exists():
            write_json(
                evidence_path,
                {
                    "credential_rotations": [],
                    "credential_values_stored": False,
                },
            )
    inventory = read_json(inventory_path)
    missing = read_json(missing_path)
    evidence = read_json(evidence_path)
    post_rotation = read_json(out_dir / "post_rotation_scan_report.json")
    live_sandbox = read_json(out_dir / "live_provider_sandbox_report.json")
    cost_queue = read_json(out_dir / "cost_queue_abuse_report.json")
    payloads = [inventory, missing, evidence, post_rotation, live_sandbox, cost_queue]
    decision, reasons = decide(
        rotation_records=evidence.get("credential_rotations"),
        post_rotation=post_rotation,
        live_sandbox=live_sandbox,
        cost_queue=cost_queue,
        artifact_payloads=payloads,
    )
    report = {
        "campaign": "RF14.5",
        "decision": decision,
        "reasons": reasons,
        "production_enabled_by_gate": False,
        "evidence_paths": {
            "inventory": str(inventory_path),
            "rotation": str(evidence_path),
            "post_rotation": str(out_dir / "post_rotation_scan_report.json"),
            "live_sandbox": str(out_dir / "live_provider_sandbox_report.json"),
            "cost_queue": str(out_dir / "cost_queue_abuse_report.json"),
        },
    }
    write_json(out_dir / "rf14_5_final_decision_report.json", report)
    (out_dir / "rf14_5_final_decision.md").write_text(
        "# RF14.5 Credential Rotation & Live Sandbox Decision\n\n"
        f"Decision: `{decision}`\n\n" + "\n".join(f"- {reason}" for reason in reasons) + "\n",
        encoding="utf-8",
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--initialize", action="store_true")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    report = build_report(out_dir=args.out_dir, repo_root=args.repo_root, initialize=args.initialize)
    print(json.dumps({"decision": report["decision"]}, sort_keys=True))
    return 0 if not args.ci or report["decision"] == DECISION_PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
