"""RF13.3 live observation logging and redaction gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_observation import build_live_row, live_schema, validate_live_rows, write_json, write_jsonl
from traffic_rag.runtime.rf13_redaction import scan_artifacts


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13/live_observation")
DECISION_READY = "rf13_live_logging_ready"
DECISION_BLOCKED = "rf13_live_logging_blocked"


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def decide(schema_valid: bool, redaction_passed: bool) -> str:
    return DECISION_READY if schema_valid and redaction_passed else DECISION_BLOCKED


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, object]:
    flags = RF13Flags(rf13_enabled=True, rf11_guard_enabled=True, shadow_mode=True)
    rows = [
        build_live_row(
            request_id=f"rf13-live-{index}",
            conversation_id_hash=_hash(f"conversation-{index}"),
            user_id_hash=_hash(f"user-{index}"),
            served_variant="rf12_2_stable_control",
            config_fingerprint=flags.fingerprint,
            latency_ms=900 + index,
        )
        for index in range(3)
    ]
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "live_schema.json", live_schema())
    write_jsonl(out_dir / "sample_logs.jsonl", rows)
    validation = validate_live_rows(rows, config_fingerprint=flags.fingerprint)
    write_json(out_dir / "schema_validation_report.json", validation)
    redaction = scan_artifacts([out_dir / "live_schema.json", out_dir / "sample_logs.jsonl", out_dir / "schema_validation_report.json"])
    write_json(out_dir / "redaction_report.json", redaction)
    decision = decide(bool(validation["valid"]), bool(redaction["passed"]))
    report = {"campaign": "RF13.3", "decision": decision, "schema_validation": validation, "redaction": redaction}
    write_json(out_dir / "live_observation_report.json", report)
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
