"""RF13.1 live observation redaction gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.runtime.rf13_observation import read_jsonl, write_json
from traffic_rag.runtime.rf13_redaction import is_sha256, scan_artifacts


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_1/redaction")
DEFAULT_LIVE_DIR = Path("data/laws/eval/rf13_1/live_observation")
DEFAULT_ROLLBACK_DIR = Path("data/laws/eval/rf13_1/rollback")
DECISION_PASS = "rf13_1_redaction_pass"
DECISION_BLOCKED = "rf13_1_redaction_blocked"


ALLOWED_LIVE_FIELDS = {
    "request_id_hash",
    "conversation_id_hash",
    "user_id_hash",
    "served_variant",
    "route",
    "intent",
    "rf11_enabled",
    "source_verdict",
    "citation_count",
    "context_fingerprint_present",
    "latency_ms",
    "config_fingerprint",
}


def validate_live_rows(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    failures: list[dict[str, Any]] = []
    normalized = list(rows)
    for index, row in enumerate(normalized, start=1):
        unknown = sorted(set(row) - ALLOWED_LIVE_FIELDS)
        missing = sorted(ALLOWED_LIVE_FIELDS - set(row))
        for key in unknown:
            failures.append({"row": index, "key": key, "reason": "unknown_field"})
        for key in missing:
            failures.append({"row": index, "key": key, "reason": "missing_field"})
        checks = {
            "request_id_hash": is_sha256(row.get("request_id_hash")),
            "conversation_id_hash": is_sha256(row.get("conversation_id_hash")),
            "user_id_hash": is_sha256(row.get("user_id_hash")),
            "served_variant": row.get("served_variant") in {"control", "candidate"},
            "rf11_enabled": row.get("rf11_enabled") is True,
            "source_verdict": row.get("source_verdict") == "verified",
            "citation_count": isinstance(row.get("citation_count"), int) and int(row.get("citation_count")) >= 0,
        }
        for key, passed in checks.items():
            if not passed:
                failures.append({"row": index, "key": key, "reason": "schema_check_failed"})
    return {"valid": not failures, "row_count": len(normalized), "failures": failures}


def decide(schema_pass: bool, redaction_pass: bool) -> str:
    return DECISION_PASS if schema_pass and redaction_pass else DECISION_BLOCKED


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, live_dir: Path = DEFAULT_LIVE_DIR) -> dict[str, Any]:
    paths = [
        live_dir / "live_observation_log.jsonl",
        live_dir / "router_access_log.jsonl",
        live_dir / "provider_event_log.jsonl",
        live_dir / "rf11_audit_log.jsonl",
        DEFAULT_ROLLBACK_DIR / "rollback_log.json",
    ]
    schema = validate_live_rows(read_jsonl(live_dir / "live_observation_log.jsonl"))
    redaction = scan_artifacts(paths)
    decision = decide(bool(schema["valid"]), bool(redaction["passed"]))
    report = {"campaign": "RF13.1", "decision": decision, "schema": schema, "redaction": redaction}
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "redaction_scan_report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--live-dir", type=Path, default=DEFAULT_LIVE_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, live_dir=args.live_dir)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
