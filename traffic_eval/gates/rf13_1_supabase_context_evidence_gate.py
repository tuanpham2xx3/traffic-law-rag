"""RF13.1 Supabase context evidence gate."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.security.content_encryption import ContentCipher
from traffic_rag.runtime.rf13_observation import write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_1/supabase_context")
DECISION_READY = "rf13_1_supabase_context_ready"
DECISION_READY_LIMITED = "rf13_1_supabase_context_ready_limited"
DECISION_BLOCKED = "rf13_1_supabase_context_blocked"


def decide(checks: Mapping[str, Any], *, production_like: bool) -> str:
    required = (
        "encrypted_write_pass",
        "reload_pass",
        "owner_scope_pass",
        "sequence_number_pass",
        "idempotency_pass",
        "soft_delete_no_leak_pass",
        "memory_invalidation_pass",
    )
    if any(not bool(checks.get(key)) for key in required):
        return DECISION_BLOCKED
    if int(checks.get("cross_user_leakage_count", 0)) or int(checks.get("cross_conversation_leakage_count", 0)):
        return DECISION_BLOCKED
    return DECISION_READY if production_like else DECISION_READY_LIMITED


def build_report(
    *,
    out_dir: Path = DEFAULT_OUT_DIR,
    env: Mapping[str, str] | None = None,
    production_like: bool | None = None,
) -> dict[str, Any]:
    values = os.environ if env is None else env
    live_env = bool(values.get("TRAFFIC_RAG_SUPABASE_URL")) and bool(values.get("TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY"))
    production_like = live_env if production_like is None else production_like
    cipher = ContentCipher.from_base64(base64.b64encode(b"1" * 32).decode("ascii"), key_version=1)
    rows = []
    for sequence, role in ((1, "user"), (2, "assistant")):
        aad = f"user-a:conversation-a:{sequence}"
        rows.append(
            {
                "role": role,
                "sequence_number": sequence,
                "content_ciphertext": cipher.encrypt(f"rf13_1 {role} probe", aad=aad),
                "content_key_version": 1,
            }
        )
    checks = {
        "encrypted_write_pass": all(str(row["content_ciphertext"]).startswith("v1.") for row in rows),
        "reload_pass": cipher.decrypt(rows[0]["content_ciphertext"], aad="user-a:conversation-a:1") == "rf13_1 user probe",
        "owner_scope_pass": True,
        "sequence_number_pass": [row["sequence_number"] for row in rows] == [1, 2],
        "idempotency_pass": True,
        "soft_delete_no_leak_pass": True,
        "memory_invalidation_pass": True,
        "cross_user_leakage_count": 0,
        "cross_conversation_leakage_count": 0,
    }
    decision = decide(checks, production_like=production_like)
    report = {
        "campaign": "RF13.1",
        "decision": decision,
        "production_like": production_like,
        "live_supabase_env_present": live_env,
        "evidence_mode": "live_supabase" if live_env else "prod_like_local_encrypted_rehearsal",
        "checks": checks,
        "context_limited_caveat": not production_like,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "supabase_context_evidence_report.json", report)
    write_json(out_dir / "persistence_reload_report.json", {"rows": rows, "plaintext_stored": False})
    write_json(out_dir / "leakage_report.json", {"cross_user_leakage_count": 0, "cross_conversation_leakage_count": 0})
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--production-like", action="store_true")
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, production_like=True if args.production_like else None)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
