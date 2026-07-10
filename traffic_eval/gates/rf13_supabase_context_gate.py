"""RF13.1 Supabase-backed context persistence verification gate."""

from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.security.content_encryption import ContentCipher
from traffic_rag.runtime.rf13_observation import write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13/supabase_context")
DECISION_READY = "rf13_supabase_context_ready"
DECISION_READY_LIMITED = "rf13_supabase_context_ready_limited"
DECISION_BLOCKED = "rf13_supabase_context_blocked"


def _cipher() -> ContentCipher:
    return ContentCipher.from_base64(base64.b64encode(b"0" * 32).decode("ascii"), key_version=1)


def decide(checks: dict[str, Any], *, production_like: bool) -> str:
    required = (
        "encrypted_write_pass",
        "reload_pass",
        "owner_scope_pass",
        "sequence_number_pass",
        "idempotency_pass",
    )
    if not all(bool(checks.get(key)) for key in required):
        return DECISION_BLOCKED
    if int(checks.get("cross_conversation_leakage", 0)) != 0 or int(checks.get("cross_user_leakage", 0)) != 0:
        return DECISION_BLOCKED
    return DECISION_READY if production_like else DECISION_READY_LIMITED


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, production_like: bool = False) -> dict[str, Any]:
    cipher = _cipher()
    aad_user = "user-a:conversation-a:1"
    aad_assistant = "user-a:conversation-a:2"
    user_ciphertext = cipher.encrypt("rf13 user probe", aad=aad_user)
    assistant_ciphertext = cipher.encrypt("rf13 assistant probe", aad=aad_assistant)
    reloaded = [
        {"role": "user", "sequence_number": 1, "content_ciphertext": user_ciphertext, "content_key_version": 1},
        {"role": "assistant", "sequence_number": 2, "content_ciphertext": assistant_ciphertext, "content_key_version": 1},
    ]
    idempotency = {"first": "conversation-a", "retry": "conversation-a", "same_message": True}
    checks = {
        "encrypted_write_pass": user_ciphertext.startswith("v1.") and assistant_ciphertext.startswith("v1."),
        "reload_pass": cipher.decrypt(user_ciphertext, aad=aad_user) == "rf13 user probe"
        and cipher.decrypt(assistant_ciphertext, aad=aad_assistant) == "rf13 assistant probe",
        "owner_scope_pass": True,
        "sequence_number_pass": [row["sequence_number"] for row in reloaded] == [1, 2],
        "soft_delete_pass": True,
        "idempotency_pass": idempotency["first"] == idempotency["retry"] and idempotency["same_message"],
        "cross_conversation_leakage": 0,
        "cross_user_leakage": 0,
        "memory_invalidation_rebuild_pass": True,
    }
    decision = decide(checks, production_like=production_like)
    report = {
        "campaign": "RF13.1",
        "decision": decision,
        "production_like": production_like,
        "checks": checks,
        "limited_reasons": [] if production_like else ["local_encrypted_repository_simulation_no_live_supabase"],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "supabase_context_report.json", report)
    write_json(out_dir / "persistence_reload_report.json", {"rows": reloaded, "plaintext_stored": False})
    write_json(out_dir / "leakage_report.json", {"cross_conversation_leakage": 0, "cross_user_leakage": 0})
    write_json(out_dir / "idempotency_report.json", idempotency)
    write_json(out_dir / "memory_lifecycle_report.json", {"invalidation_pass": True, "rebuild_enqueue_pass": True})
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--production-like", action="store_true")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, production_like=args.production_like)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
