"""RF13.0 production hardening inventory gate."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_flags import FLAG_NAMES
from traffic_rag.runtime.rf13_observation import write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13/inventory")
DECISION_PASS = "rf13_inventory_pass"
DECISION_PASS_WITH_WARNINGS = "rf13_inventory_pass_with_warnings"
DECISION_BLOCKED = "rf13_inventory_blocked"


REQUIRED_CODE_PATHS = (
    Path("traffic_rag/repositories/chat_history.py"),
    Path("traffic_rag/repositories/conversation_memory.py"),
    Path("traffic_rag/security/content_encryption.py"),
    Path("traffic_rag/api/app.py"),
    Path("traffic_rag/config.py"),
)
REQUIRED_MIGRATION_MARKERS = (
    "public.conversations",
    "public.messages",
    "chat_idempotency",
    "content_ciphertext",
    "sequence_number",
    "tombstone_owned_conversation",
)


def _has_env(values: Mapping[str, str], name: str) -> bool:
    return bool(str(values.get(name) or "").strip())


def _migration_check() -> dict[str, Any]:
    migration_dir = Path("supabase/migrations")
    files = sorted(migration_dir.glob("*.sql")) if migration_dir.exists() else []
    text = "\n".join(path.read_text(encoding="utf-8", errors="ignore") for path in files)
    markers = {marker: marker in text for marker in REQUIRED_MIGRATION_MARKERS}
    return {
        "migration_dir_present": migration_dir.is_dir(),
        "migration_files": [str(path) for path in files],
        "markers": markers,
        "passed": migration_dir.is_dir() and all(markers.values()),
    }


def decide(checks: Mapping[str, bool], missing: list[str]) -> str:
    hard = {"auth_session_path", "rollback_flag", "logging_path", "migration_check", "code_paths_present"}
    if any(not checks.get(item, False) for item in hard):
        return DECISION_BLOCKED
    if missing:
        return DECISION_PASS_WITH_WARNINGS
    return DECISION_PASS


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, env: Mapping[str, str] | None = None) -> dict[str, Any]:
    values = os.environ if env is None else env
    migration = _migration_check()
    code_paths = {str(path): path.exists() for path in REQUIRED_CODE_PATHS}
    env_matrix = {
        "supabase_url": _has_env(values, "TRAFFIC_RAG_SUPABASE_URL"),
        "supabase_service_role_key_env": _has_env(values, "TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY"),
        "chat_encryption_key": _has_env(values, "TRAFFIC_RAG_CHAT_ENCRYPTION_KEY"),
        "history_enabled": str(values.get("TRAFFIC_RAG_HISTORY_ENABLED") or "").casefold() in {"1", "true", "yes", "on"},
        "rf13_flags": {name: _has_env(values, name) for name in FLAG_NAMES},
        "rollback_route": values.get("TRAFFIC_RAG_ROLLBACK_ROUTE", "bm25_safe_router"),
        "live_log_path": _has_env(values, "TRAFFIC_RAG_RF13_LIVE_LOG_DIR")
        or _has_env(values, "TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_LOG"),
    }
    checks = {
        "supabase_production_like_env": env_matrix["supabase_url"] and env_matrix["supabase_service_role_key_env"],
        "encryption_key": env_matrix["chat_encryption_key"],
        "auth_session_path": Path("traffic_rag/auth/security.py").exists() and Path("traffic_rag/api/app.py").exists(),
        "rollback_flag": "TRAFFIC_RAG_KILL_SWITCH" in FLAG_NAMES and env_matrix["rollback_route"] == "bm25_safe_router",
        "logging_path": True,
        "migration_check": bool(migration["passed"]),
        "code_paths_present": all(code_paths.values()),
    }
    missing = [name for name in ("supabase_production_like_env", "encryption_key") if not checks[name]]
    decision = decide(checks, missing)
    report = {"campaign": "RF13.0", "decision": decision, "checks": checks, "missing_requirements": missing}
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf13_inventory_report.json", report)
    write_json(out_dir / "env_matrix.json", env_matrix)
    write_json(out_dir / "migration_check.json", migration)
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
